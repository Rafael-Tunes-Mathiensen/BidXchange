"""Testes que cobrem requisitos funcionais sem teste dedicado.

Cada classe indica o requisito verificado, para rastreabilidade com o
documento de casos de teste do projeto.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bidxchange.forms.proposals import ProposalForm
from bidxchange.models import (
    AuditEvent,
    FavoriteSupplier,
    Proposal,
    Quote,
    SupplierReview,
)
from bidxchange.selectors import proposals as proposal_selector
from bidxchange.selectors import quotes as quote_selector
from bidxchange.tests.requirements_fixtures import PASSWORD, RequirementScenarioMixin


class InstitutionQuoteListTests(RequirementScenarioMixin, TestCase):
    """RF05: a instituição consulta somente as próprias cotações."""

    def setUp(self):
        self.build_scenario()
        self.own_open = self.make_quote(self.institution, "Cotação própria aberta")
        self.own_draft = self.make_quote(
            self.institution, "Rascunho próprio", status=Quote.Status.DRAFT
        )
        self.foreign = self.make_quote(self.other_institution, "Cotação de terceiros")

    def test_list_contains_only_quotes_of_the_active_institution(self):
        membership = self.institution.memberships.get(user=self.owner)

        quotes = set(quote_selector.list_quotes_for_membership(membership))

        self.assertEqual(quotes, {self.own_open, self.own_draft})

    def test_quote_list_page_shows_own_quotes_and_hides_foreign_ones(self):
        self.client.force_login(self.owner)

        response = self.client.get(reverse("institution:quote-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cotação própria aberta")
        self.assertNotContains(response, "Cotação de terceiros")


class SupplierOpportunityListTests(RequirementScenarioMixin, TestCase):
    """RF06: o fornecedor vê cotações abertas, no prazo e de instituições ativas."""

    def setUp(self):
        self.build_scenario()
        self.open_quote = self.make_quote(self.institution, "Oportunidade aberta")
        self.make_quote(self.institution, "Rascunho oculto", status=Quote.Status.DRAFT)
        self.make_quote(
            self.institution,
            "Encerrada oculta",
            status=Quote.Status.CLOSED_WITHOUT_WINNER,
        )
        self.make_quote(self.institution, "Prazo vencido oculto", closes_in=-0.1)
        inactive = self.make_org(
            self.institution.Kind.INSTITUTION,
            "Instituição Inativa",
            "60701190000104",
            is_active=False,
        )
        self.make_quote(inactive, "Instituição inativa oculta")

    def test_supplier_list_has_only_open_quotes_within_the_period(self):
        membership = self.supplier.memberships.get(user=self.supplier_user)

        quotes = list(quote_selector.list_quotes_for_membership(membership))

        self.assertEqual(quotes, [self.open_quote])

    def test_supplier_page_lists_the_open_opportunity(self):
        self.client.force_login(self.supplier_user)

        response = self.client.get(reverse("supplier:quote-list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Oportunidade aberta")
        for hidden in (
            "Rascunho oculto",
            "Encerrada oculta",
            "Prazo vencido oculto",
            "Instituição inativa oculta",
        ):
            self.assertNotContains(response, hidden)


class SupplierOwnProposalListTests(RequirementScenarioMixin, TestCase):
    """RF09: o fornecedor consulta as próprias propostas, sem versões substituídas."""

    def setUp(self):
        self.build_scenario()
        quote = self.make_quote(self.institution, "Cotação de propostas")
        self.old = self.make_proposal(
            quote,
            self.supplier,
            self.supplier_user,
            "150.00",
            Proposal.Status.SUPERSEDED,
        )
        self.current = self.make_proposal(
            quote, self.supplier, self.supplier_user, "120.00"
        )
        self.foreign = self.make_proposal(
            quote, self.other_supplier, self.other_supplier_user, "110.00"
        )

    def test_list_contains_only_current_proposals_of_the_supplier(self):
        membership = self.supplier.memberships.get(user=self.supplier_user)

        proposals = list(proposal_selector.list_proposals_for_membership(membership))

        self.assertEqual(proposals, [self.current])

    def test_supplier_cannot_open_another_supplier_proposal(self):
        self.client.force_login(self.supplier_user)

        response = self.client.get(
            reverse("supplier:proposal-detail", kwargs={"proposal_id": self.foreign.pk})
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, self.foreign.quote.title, status_code=404)
        self.assertNotContains(
            response, self.foreign.supplier.legal_name, status_code=404
        )


class CloseQuoteWithoutWinnerTests(RequirementScenarioMixin, TestCase):
    """RF11: encerrar cotação aberta sem escolher proposta."""

    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(self.institution, "Cotação para encerrar")

    def close(self, user, quote=None):
        self.client.force_login(user)
        return self.client.post(
            reverse(
                "institution:quote-close", kwargs={"quote_id": (quote or self.quote).pk}
            )
        )

    def test_requester_closes_open_quote_without_winner_and_audits(self):
        response = self.close(self.requester)

        self.quote.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITHOUT_WINNER)
        self.assertIsNone(self.quote.winning_proposal_id)
        self.assertIsNotNone(self.quote.closed_at)
        self.assertTrue(
            AuditEvent.objects.filter(
                action="quote.closed", target_id=str(self.quote.pk)
            ).exists()
        )

    def test_closed_quote_no_longer_accepts_proposals(self):
        payload = {
            "amount": "100,00",
            "delivery_date": self.quote.delivery_deadline.isoformat(),
            "payment_terms": "30 dias",
            "brand": "Marca",
            "notes": "",
            "issues_tax_document": "on",
        }
        form = ProposalForm(payload, quote=self.quote)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(
            proposal_selector.get_quote_for_submission(self.quote.pk), self.quote
        )
        self.assertEqual(self.close(self.requester).status_code, 302)
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITHOUT_WINNER)
        self.client.force_login(self.supplier_user)

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            payload,
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, self.quote.title, status_code=404)
        self.assertFalse(Proposal.objects.filter(quote=self.quote).exists())
        self.assertFalse(
            AuditEvent.objects.filter(action="proposal.submitted").exists()
        )

    def test_draft_close_is_recorded_as_cancelled(self):
        draft = self.make_quote(self.institution, "Rascunho", status=Quote.Status.DRAFT)

        self.close(self.owner, draft)

        draft.refresh_from_db()
        self.assertEqual(draft.status, Quote.Status.CANCELLED)

    def test_roles_without_management_permission_cannot_close(self):
        for user in (self.approver, self.plain_member, self.supplier_user):
            with self.subTest(user=user.email):
                response = self.close(user)
                self.assertEqual(response.status_code, 403)
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.OPEN)

    def test_other_institution_cannot_close_the_quote(self):
        other_owner = self.make_user("other-owner-rf@example.com")
        self.member(self.other_institution, other_owner, "OWNER")

        response = self.close(other_owner)

        self.assertEqual(response.status_code, 403)
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.OPEN)


class SupplierReviewTests(RequirementScenarioMixin, TestCase):
    """RF16: avaliar o fornecedor escolhido com nota de 1 a 5."""

    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(self.institution, "Cotação concluída")
        self.winner = self.make_proposal(
            self.quote,
            self.supplier,
            self.supplier_user,
            status=Proposal.Status.SELECTED,
        )
        self.quote.status = Quote.Status.CLOSED_WITH_WINNER
        self.quote.winning_proposal = self.winner
        self.quote.closed_at = timezone.now()
        self.quote.save()
        self.url = reverse(
            "institution:rating-create", kwargs={"quote_id": self.quote.pk}
        )

    def test_approver_registers_and_updates_a_single_review(self):
        self.client.force_login(self.approver)

        first = self.client.post(
            self.url, {"rating": "4", "comment": "Entregou no prazo."}
        )
        self.assertEqual(first.status_code, 302)
        original = SupplierReview.objects.get(quote=self.quote)
        self.assertEqual(original.rating, 4)
        self.assertEqual(original.comment, "Entregou no prazo.")
        second = self.client.post(
            self.url, {"rating": "5", "comment": "Ótimo atendimento."}
        )

        self.assertEqual(second.status_code, 302)
        review = SupplierReview.objects.get(quote=self.quote)
        self.assertEqual(SupplierReview.objects.filter(quote=self.quote).count(), 1)
        self.assertEqual(review.pk, original.pk)
        self.assertEqual(review.supplier, self.supplier)
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.comment, "Ótimo atendimento.")

    def test_rating_outside_one_to_five_is_rejected(self):
        self.client.force_login(self.owner)

        for rating in ("0", "6"):
            with self.subTest(rating=rating):
                response = self.client.post(self.url, {"rating": rating, "comment": ""})
                self.assertEqual(response.status_code, 200)
        self.assertFalse(SupplierReview.objects.exists())

    def test_member_without_decision_role_cannot_review(self):
        self.client.force_login(self.plain_member)

        response = self.client.post(self.url, {"rating": "5", "comment": ""})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(SupplierReview.objects.exists())

    def test_quote_without_winner_cannot_be_reviewed(self):
        open_quote = self.make_quote(self.institution, "Cotação aberta")
        self.client.force_login(self.owner)

        response = self.client.post(
            reverse("institution:rating-create", kwargs={"quote_id": open_quote.pk}),
            {"rating": "5", "comment": ""},
        )

        self.assertEqual(response.status_code, 404)
        self.assertFalse(SupplierReview.objects.exists())


class AdministrativeIndicatorsTests(RequirementScenarioMixin, TestCase):
    """RF21: a equipe BidXchange consulta indicadores calculados no momento."""

    def setUp(self):
        self.build_scenario()
        self.make_quote(self.institution, "Aberta 1")
        self.make_quote(self.institution, "Aberta 2")
        self.make_quote(self.institution, "Rascunho", status=Quote.Status.DRAFT)
        self.staff = get_user_model().objects.create_user(
            email="staff-rf@example.com",
            full_name="Equipe",
            password=PASSWORD,
            is_staff=True,
        )

    def test_reports_show_current_indicator_values(self):
        self.client.force_login(self.staff)

        response = self.client.get(reverse("core:admin-reports"))

        rows = {row["cells"][0]: row["cells"][1] for row in response.context["rows"]}
        self.assertEqual(rows["Cotações abertas"], "2")
        self.assertEqual(rows["Organizações ativas"], "4")
        self.assertIn("Eventos de auditoria", rows)


class PasswordChangeTests(RequirementScenarioMixin, TestCase):
    """RF27: o usuário autenticado altera a senha informando a atual."""

    def setUp(self):
        self.build_scenario()
        self.url = reverse("institution:password-change")
        self.new_password = "Another-Strong-Password-2026!"

    def test_password_change_requires_current_password(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            {
                "old_password": "wrong-password",
                "new_password1": self.new_password,
                "new_password2": self.new_password,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password(PASSWORD))

    def test_new_password_replaces_the_old_one(self):
        self.client.force_login(self.owner)

        response = self.client.post(
            self.url,
            {
                "old_password": PASSWORD,
                "new_password1": self.new_password,
                "new_password2": self.new_password,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password(self.new_password))
        self.assertFalse(self.owner.check_password(PASSWORD))


class FavoriteSupplierAddTests(RequirementScenarioMixin, TestCase):
    """RF20: a instituição adiciona um fornecedor ativo aos favoritos."""

    def setUp(self):
        self.build_scenario()
        self.url = reverse(
            "institution:favorite-toggle", kwargs={"supplier_id": self.supplier.pk}
        )

    def test_member_adds_active_supplier_to_own_favorites(self):
        self.client.force_login(self.plain_member)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            FavoriteSupplier.objects.filter(
                institution=self.institution, supplier=self.supplier
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(action="supplier.favorite_added").exists()
        )

    def test_supplier_account_cannot_use_favorites(self):
        self.client.force_login(self.other_supplier_user)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertFalse(FavoriteSupplier.objects.exists())


class PasswordStorageTests(RequirementScenarioMixin, TestCase):
    """RNF03: senhas são guardadas como hash PBKDF2 com SHA-256 e sal."""

    def test_password_is_stored_as_salted_pbkdf2_sha256_hash(self):
        user = self.make_user("hash-rf@example.com")
        other = self.make_user("hash-two-rf@example.com")

        algorithm, iterations, salt, digest = user.password.split("$")
        self.assertEqual(algorithm, "pbkdf2_sha256")
        self.assertGreater(int(iterations), 0)
        self.assertTrue(salt and digest)
        self.assertNotIn(PASSWORD, user.password)
        self.assertNotEqual(user.password, other.password)
        self.assertTrue(user.check_password(PASSWORD))
