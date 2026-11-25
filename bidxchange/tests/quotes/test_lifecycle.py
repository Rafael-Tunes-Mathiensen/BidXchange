"""Persistência e autorização nas transições de cotações e propostas."""

from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bidxchange.models import AuditEvent, Conversation, Notification, Proposal, Quote
from bidxchange.tests.requirements_fixtures import RequirementScenarioMixin


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class QuoteDraftLifecycleTests(RequirementScenarioMixin, TestCase):
    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(
            self.institution, "Rascunho original", status=Quote.Status.DRAFT
        )
        self.url = reverse(
            "institution:quote-update", kwargs={"quote_id": self.quote.pk}
        )
        self.data = {
            "title": "Rascunho revisado",
            "category": str(self.category.pk),
            "description": "Descrição revisada.",
            "quantity": "12.500",
            "unit": "caixas",
            "urgency": Quote.Urgency.URGENT,
            "closes_at": timezone.localtime(self.quote.closes_at).strftime(
                "%Y-%m-%dT%H:%M"
            ),
            "delivery_deadline": self.quote.delivery_deadline.isoformat(),
            "action": "draft",
        }

    def assert_unchanged(self, original):
        self.assertEqual(
            Quote.objects.filter(pk=self.quote.pk).values().get(), original
        )
        self.assertFalse(AuditEvent.objects.filter(action="quote.updated").exists())

    def test_owner_and_requester_can_save_draft_changes(self):
        for user in (self.owner, self.requester):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                data = {**self.data, "title": f"Revisão por {user.email}"}
                response = self.client.post(self.url, data)

                self.assertRedirects(
                    response,
                    reverse(
                        "institution:quote-detail", kwargs={"quote_id": self.quote.pk}
                    ),
                    fetch_redirect_response=False,
                )
                self.quote.refresh_from_db()
                self.assertEqual(self.quote.status, Quote.Status.DRAFT)
                self.assertEqual(self.quote.title, data["title"])
                self.assertEqual(self.quote.description, self.data["description"])
                self.assertEqual(self.quote.quantity, Decimal("12.500"))
                self.assertEqual(self.quote.unit, "caixas")
                self.assertEqual(self.quote.urgency, Quote.Urgency.URGENT)
                self.assertEqual(self.quote.created_by, self.owner)
                event = AuditEvent.objects.filter(
                    action="quote.updated", target_id=str(self.quote.pk)
                ).latest("created_at")
                self.assertEqual(event.actor, user)
                self.assertEqual(event.metadata["status"], Quote.Status.DRAFT)

    def test_owner_and_requester_can_publish_a_draft(self):
        for user in (self.owner, self.requester):
            with self.subTest(user=user.email):
                draft = self.make_quote(
                    self.institution, "Publicar rascunho", status=Quote.Status.DRAFT
                )
                self.client.force_login(user)
                before = timezone.now()
                response = self.client.post(
                    reverse("institution:quote-update", kwargs={"quote_id": draft.pk}),
                    {**self.data, "action": "publish"},
                )

                self.assertEqual(response.status_code, 302)
                draft.refresh_from_db()
                self.assertEqual(draft.status, Quote.Status.OPEN)
                self.assertEqual(draft.title, self.data["title"])
                self.assertGreaterEqual(draft.opens_at, before)
                self.assertTrue(draft.is_accepting_proposals)
                self.assertEqual(draft.institution, self.institution)
                self.assertEqual(draft.created_by, self.owner)
                event = AuditEvent.objects.get(
                    action="quote.updated", target_id=str(draft.pk)
                )
                self.assertEqual(event.actor, user)
                self.assertEqual(event.metadata["status"], Quote.Status.OPEN)

    def test_member_and_approver_cannot_edit_or_publish(self):
        original = Quote.objects.filter(pk=self.quote.pk).values().get()
        for user in (self.plain_member, self.approver):
            for action in ("draft", "publish"):
                with self.subTest(user=user.email, action=action):
                    self.client.force_login(user)
                    response = self.client.post(
                        self.url, {**self.data, "action": action}
                    )

                    self.assertEqual(response.status_code, 403)
                    self.assert_unchanged(original)

    def test_other_institution_cannot_edit_or_publish(self):
        foreign_owner = self.make_user("foreign-draft-owner@example.com")
        self.member(self.other_institution, foreign_owner, "OWNER")
        self.client.force_login(foreign_owner)
        original = Quote.objects.filter(pk=self.quote.pk).values().get()

        for action in ("draft", "publish"):
            with self.subTest(action=action):
                response = self.client.post(self.url, {**self.data, "action": action})

                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, self.quote.title, status_code=404)
                self.assert_unchanged(original)

    def test_supplier_cannot_edit_or_publish(self):
        self.client.force_login(self.supplier_user)
        original = Quote.objects.filter(pk=self.quote.pk).values().get()

        for action in ("draft", "publish"):
            with self.subTest(action=action):
                response = self.client.post(self.url, {**self.data, "action": action})

                self.assertEqual(response.status_code, 403)
                self.assert_unchanged(original)

    def test_published_quote_is_not_editable(self):
        self.quote.status = Quote.Status.OPEN
        self.quote.save(update_fields=["status"])
        original = Quote.objects.filter(pk=self.quote.pk).values().get()
        self.client.force_login(self.owner)

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 404)
        self.assert_unchanged(original)

    def test_forged_ownership_and_status_are_ignored(self):
        self.client.force_login(self.requester)

        response = self.client.post(
            self.url,
            {
                **self.data,
                "institution": str(self.other_institution.pk),
                "created_by": str(self.supplier_user.pk),
                "status": Quote.Status.CLOSED_WITH_WINNER,
                "opens_at": "2000-01-01T00:00",
            },
        )

        self.assertEqual(response.status_code, 302)
        original_opens_at = self.quote.opens_at
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.title, self.data["title"])
        self.assertEqual(self.quote.institution, self.institution)
        self.assertEqual(self.quote.created_by, self.owner)
        self.assertEqual(self.quote.status, Quote.Status.DRAFT)
        self.assertEqual(self.quote.opens_at, original_opens_at)

    def test_invalid_edit_does_not_persist_any_changes(self):
        self.client.force_login(self.owner)
        original = Quote.objects.filter(pk=self.quote.pk).values().get()

        for changes, field in (
            ({"quantity": "0"}, "__all__"),
            ({"quantity": "inválida"}, "quantity"),
            ({"closes_at": "2000-01-01T00:00"}, "closes_at"),
            ({"delivery_deadline": "2000-01-01"}, "delivery_deadline"),
        ):
            for action in ("draft", "publish"):
                with self.subTest(field=field, action=action):
                    response = self.client.post(
                        self.url, {**self.data, **changes, "action": action}
                    )

                    self.assertEqual(response.status_code, 200)
                    self.assertIn(field, response.context["form"].errors)
                    self.assert_unchanged(original)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ProposalDecisionLifecycleTests(RequirementScenarioMixin, TestCase):
    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(self.institution, "Cotação em decisão")
        self.proposal = self.make_proposal(
            self.quote, self.supplier, self.supplier_user
        )
        self.competitor = self.make_proposal(
            self.quote, self.other_supplier, self.other_supplier_user, "120.00"
        )
        self.url = reverse(
            "institution:proposal-select", kwargs={"proposal_id": self.proposal.pk}
        )

    def assert_no_decision(self):
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.OPEN)
        self.assertIsNone(self.quote.winning_proposal_id)
        self.assertIsNone(self.quote.closed_at)
        self.assertEqual(
            set(self.quote.proposals.values_list("status", flat=True)),
            {Proposal.Status.ACTIVE},
        )
        self.assertFalse(Conversation.objects.exists())
        self.assertFalse(AuditEvent.objects.filter(action="proposal.selected").exists())
        self.assertFalse(Notification.objects.filter(kind="proposal.selected").exists())

    def test_requester_and_member_cannot_select_a_winner(self):
        for user in (self.requester, self.plain_member):
            with self.subTest(user=user.email):
                self.client.force_login(user)

                response = self.client.post(self.url, {"confirm_selection": "1"})

                self.assertEqual(response.status_code, 403)
                self.assert_no_decision()

    def test_other_institution_cannot_select_a_winner(self):
        foreign_owner = self.make_user("foreign-decision-owner@example.com")
        self.member(self.other_institution, foreign_owner, "OWNER")
        self.client.force_login(foreign_owner)

        response = self.client.post(self.url, {"confirm_selection": "1"})

        self.assertEqual(response.status_code, 404)
        self.assert_no_decision()

    def test_selection_rejects_current_competitors_and_preserves_history(self):
        historical = self.make_proposal(
            self.quote,
            self.other_supplier,
            self.other_supplier_user,
            "150.00",
            Proposal.Status.SUPERSEDED,
        )
        self.client.force_login(self.approver)

        response = self.client.post(self.url, {"confirm_selection": "1"})

        self.proposal.refresh_from_db()
        self.competitor.refresh_from_db()
        historical.refresh_from_db()
        self.quote.refresh_from_db()
        conversation = Conversation.objects.get(proposal=self.proposal)
        self.assertRedirects(
            response,
            reverse(
                "institution:chat-thread", kwargs={"conversation_id": conversation.pk}
            ),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.proposal.status, Proposal.Status.SELECTED)
        self.assertEqual(self.competitor.status, Proposal.Status.REJECTED)
        self.assertEqual(historical.status, Proposal.Status.SUPERSEDED)
        self.assertEqual(self.quote.winning_proposal, self.proposal)
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITH_WINNER)
        self.assertIsNotNone(self.quote.closed_at)
        self.assertEqual(Conversation.objects.count(), 1)
        event = AuditEvent.objects.get(action="proposal.selected")
        ranking = event.metadata["decision_snapshot"]["ranking"]
        self.assertEqual(
            {entry["proposal_id"] for entry in ranking},
            {str(self.proposal.pk), str(self.competitor.pk)},
        )

    def test_repeated_submissions_keep_the_complete_supersedes_chain(self):
        self.client.force_login(self.supplier_user)
        previous = self.proposal

        for amount in ("90.00", "80.00"):
            with self.subTest(amount=amount):
                response = self.client.post(
                    reverse(
                        "supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}
                    ),
                    {
                        "amount": amount,
                        "delivery_date": self.quote.delivery_deadline.isoformat(),
                        "payment_terms": "30 dias",
                        "brand": "Marca",
                        "issues_tax_document": "on",
                    },
                )

                current = Proposal.objects.get(
                    quote=self.quote,
                    supplier=self.supplier,
                    status=Proposal.Status.ACTIVE,
                )
                self.assertRedirects(
                    response,
                    reverse(
                        "supplier:proposal-detail", kwargs={"proposal_id": current.pk}
                    ),
                    fetch_redirect_response=False,
                )
                previous.refresh_from_db()
                self.assertEqual(previous.status, Proposal.Status.SUPERSEDED)
                self.assertEqual(current.supersedes, previous)
                self.assertEqual(current.amount, Decimal(amount))
                previous = current

        self.assertEqual(previous.supersedes.supersedes, self.proposal)
        self.assertEqual(
            Proposal.objects.filter(quote=self.quote, supplier=self.supplier).count(), 3
        )
        self.competitor.refresh_from_db()
        self.assertEqual(self.competitor.status, Proposal.Status.ACTIVE)
