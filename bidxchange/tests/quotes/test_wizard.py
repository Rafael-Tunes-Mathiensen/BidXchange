"""Criação guiada, preservação do progresso e isolamento organizacional."""

from datetime import timedelta
from time import time
from unittest.mock import patch
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core import signing
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.membership import ACTIVE_ORGANIZATION_SESSION_KEY
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.quotes import OTHER_UNIT_VALUE, QuoteForm, QuoteWizardForm
from bidxchange.models import AuditEvent, Category, Notification, Proposal, Quote
from bidxchange.views.quotes import QUOTE_WIZARD_SIGNING_SALT


class QuoteWizardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="wizard-owner@example.com", full_name="Responsável pelas compras"
        )
        cls.other_user = get_user_model().objects.create_user(
            email="wizard-other@example.com", full_name="Outra pessoa da equipe"
        )
        cls.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição do assistente",
            cnpj="11222333000181",
            email="wizard-institution@example.com",
            phone="+5511999999999",
            address="Rua das Compras, 1",
        )
        cls.other_institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra instituição do assistente",
            cnpj="45985433000106",
            email="wizard-other-institution@example.com",
            phone="+5511988888888",
            address="Rua das Compras, 2",
        )
        cls.membership = OrganizationMembership.objects.create(
            organization=cls.institution,
            user=cls.user,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=cls.other_institution,
            user=cls.user,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=cls.institution,
            user=cls.other_user,
            role=OrganizationMembership.Role.REQUESTER,
        )
        cls.category = Category.objects.create(name="Informática", slug="informatica")

    def setUp(self):
        self.client.force_login(self.user)
        self.select_organization(self.institution)
        self.url = reverse("institution:quote-create")
        now = timezone.localtime()
        self.data = {
            "title": "Notebooks para o laboratório",
            "category": str(self.category.pk),
            "description": "16 GB de memória, garantia e entrega incluídas.",
            "quantity": "10",
            "unit": "unidades",
            "urgency": Quote.Urgency.NORMAL,
            "closes_at": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "delivery_deadline": (now + timedelta(days=10)).strftime("%Y-%m-%d"),
            "action": "publish",
            "wizard_organization_id": str(self.institution.pk),
            "wizard_draft_id": str(uuid4()),
        }

    def select_organization(self, organization):
        session = self.client.session
        session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(organization.pk)
        session.save()

    def storage_key(self, *, user=None, organization=None):
        return (
            f"bidxchange:quote-wizard:v1:{(user or self.user).pk}:"
            f"{(organization or self.institution).pk}"
        )

    def completion_token(self, response):
        return parse_qs(urlsplit(response.url).query)["wizard_completed"][0]

    def test_get_opens_unbound_wizard_without_creating_a_quote(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bidxchange/institution/quotes/create.html")
        self.assertIsInstance(response.context["form"], QuoteWizardForm)
        self.assertFalse(response.context["wizard_is_bound"])
        self.assertEqual(response.context["wizard_draft_id"], "")
        self.assertEqual(response.context["wizard_storage_key"], self.storage_key())
        self.assertEqual(
            response.context["wizard_organization_id"], str(self.institution.pk)
        )
        self.assertFalse(Quote.objects.exists())

    def test_creation_groups_the_request_and_reviews_every_field_in_a_table(self):
        response = self.client.get(self.url)

        self.assertContains(response, "data-wizard-step ", count=3)
        self.assertContains(response, 'aria-label="Etapa 1: Pedido"')
        self.assertContains(response, 'aria-label="Etapa 2: Prazos"')
        self.assertContains(response, 'aria-label="Etapa 3: Revisão"')
        self.assertContains(response, '<table class="table quote-review-table">')
        for name in QuoteWizardForm.Meta.fields:
            self.assertContains(response, f'data-review-field="{name}"', count=1)
        self.assertNotContains(response, "quote-wizard-guide")
        self.assertNotContains(response, "Ilustrações por Storyset")
        self.assertContains(
            response, '<details class="quote-wizard-guidance">', count=2
        )

    def test_storage_context_is_isolated_by_user_and_organization(self):
        self.select_organization(self.other_institution)
        response = self.client.get(self.url)
        self.assertEqual(
            response.context["wizard_storage_key"],
            self.storage_key(organization=self.other_institution),
        )

        self.client.force_login(self.other_user)
        self.select_organization(self.institution)
        response = self.client.get(self.url)
        self.assertEqual(
            response.context["wizard_storage_key"],
            self.storage_key(user=self.other_user),
        )

    def test_requester_can_create_a_quote(self):
        self.client.force_login(self.other_user)
        self.select_organization(self.institution)

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 302)
        quote = Quote.objects.get()
        self.assertEqual(quote.created_by, self.other_user)
        self.assertEqual(quote.institution, self.institution)

    def test_non_requesting_roles_cannot_open_or_submit_the_wizard(self):
        for role in (
            OrganizationMembership.Role.APPROVER,
            OrganizationMembership.Role.MEMBER,
        ):
            with self.subTest(role=role):
                self.membership.role = role
                self.membership.save(update_fields=["role"])
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertFalse(Quote.objects.exists())

    def test_supplier_cannot_submit_an_institution_quote(self):
        self.institution.kind = Organization.Kind.SUPPLIER
        self.institution.save(update_fields=["kind"])

        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url, self.data).status_code, 403)
        self.assertFalse(Quote.objects.exists())

    def test_anonymous_user_is_redirected_to_login(self):
        self.client.logout()

        for response in (
            self.client.get(self.url),
            self.client.post(self.url, self.data),
        ):
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse("accounts:login"), response.url)
        self.assertFalse(Quote.objects.exists())

    def test_organization_switch_rejects_submission_and_preserves_original_context(
        self,
    ):
        self.select_organization(self.other_institution)

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A organização ativa mudou")
        self.assertTrue(response.context["wizard_is_bound"])
        self.assertEqual(response.context["form"]["title"].value(), self.data["title"])
        self.assertEqual(response.context["wizard_storage_key"], self.storage_key())
        self.assertEqual(
            response.context["wizard_organization_id"], str(self.institution.pk)
        )
        self.assertEqual(
            response.context["wizard_draft_id"], self.data["wizard_draft_id"]
        )
        self.assertFalse(Quote.objects.exists())
        self.assertNotIn("wizard_completed", response.get("Location", ""))

    def test_invalid_organization_context_is_rejected_without_a_storage_key(self):
        response = self.client.post(
            self.url, {**self.data, "wizard_organization_id": "invalid-organization"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertEqual(response.context["wizard_storage_key"], "")
        self.assertFalse(Quote.objects.exists())

    def test_invalid_progress_identifier_does_not_create_a_quote(self):
        response = self.client.post(
            self.url, {**self.data, "wizard_draft_id": "invalid-progress"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].non_field_errors())
        self.assertFalse(Quote.objects.exists())
        self.assertNotIn("wizard_completed", response.get("Location", ""))

    def test_invalid_submission_preserves_values_without_marking_completion(self):
        response = self.client.post(self.url, {**self.data, "quantity": "0"})

        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("quantity", form.errors)
        self.assertTrue(response.context["wizard_is_bound"])
        self.assertEqual(form["description"].value(), self.data["description"])
        self.assertEqual(form["closes_at"].value(), self.data["closes_at"])
        self.assertFalse(Quote.objects.exists())
        self.assertNotIn("wizard_completed", response.get("Location", ""))

    def test_publish_sets_completion_only_for_the_created_quote(self):
        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 302)
        quote = Quote.objects.get()
        self.assertEqual(quote.status, Quote.Status.OPEN)
        self.assertEqual(quote.institution, self.institution)
        self.assertEqual(quote.created_by, self.user)
        self.assertTrue(
            AuditEvent.objects.filter(
                action="quote.created", target_id=str(quote.pk)
            ).exists()
        )
        self.assertEqual(
            signing.loads(
                self.completion_token(response),
                salt=QUOTE_WIZARD_SIGNING_SALT,
                max_age=86400,
            ),
            {
                "user_id": str(self.user.pk),
                "organization_id": str(self.institution.pk),
                "quote_id": str(quote.pk),
                "draft_id": self.data["wizard_draft_id"],
            },
        )

        detail = self.client.get(response.url)
        self.assertEqual(
            detail.context["quote_wizard_completed_key"], self.storage_key()
        )
        self.assertEqual(
            detail.context["quote_wizard_completed_draft_id"],
            self.data["wizard_draft_id"],
        )
        self.assertEqual(
            self.client.get(response.url).context["quote_wizard_completed_draft_id"],
            self.data["wizard_draft_id"],
        )

    def test_two_submissions_keep_independent_completion_confirmations(self):
        first_response = self.client.post(self.url, self.data)
        second_draft_id = str(uuid4())
        second_response = self.client.post(
            self.url,
            {
                **self.data,
                "title": "Segunda cotação",
                "wizard_draft_id": second_draft_id,
            },
        )

        for response, draft_id in (
            (first_response, self.data["wizard_draft_id"]),
            (second_response, second_draft_id),
        ):
            with self.subTest(draft_id=draft_id):
                detail = self.client.get(response.url)
                self.assertEqual(
                    detail.context["quote_wizard_completed_draft_id"], draft_id
                )
                self.assertEqual(
                    detail.context["quote_wizard_completed_key"], self.storage_key()
                )

    def test_tampered_completion_is_ignored(self):
        created = self.client.post(self.url, self.data)
        token = self.completion_token(created)
        detail_url = urlsplit(created.url).path

        response = self.client.get(detail_url, {"wizard_completed": f"{token}x"})

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("quote_wizard_completed_key", response.context)

    def test_expired_completion_is_ignored(self):
        created = self.client.post(self.url, self.data)

        with patch("django.core.signing.time.time", return_value=time() + 86401):
            response = self.client.get(created.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("quote_wizard_completed_key", response.context)

    def test_another_user_cannot_use_the_completion_confirmation(self):
        created = self.client.post(self.url, self.data)
        self.client.force_login(self.other_user)
        self.select_organization(self.institution)

        response = self.client.get(created.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("quote_wizard_completed_key", response.context)

    def test_completion_for_another_quote_is_ignored(self):
        first_created = self.client.post(self.url, self.data)
        second_created = self.client.post(
            self.url, {**self.data, "title": "Outra cotação"}
        )

        response = self.client.get(
            urlsplit(second_created.url).path,
            {"wizard_completed": self.completion_token(first_created)},
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("quote_wizard_completed_key", response.context)

    def test_completion_bound_to_another_organization_is_ignored(self):
        created = self.client.post(self.url, self.data)
        payload = signing.loads(
            self.completion_token(created), salt=QUOTE_WIZARD_SIGNING_SALT
        )
        payload["organization_id"] = str(self.other_institution.pk)
        token = signing.dumps(payload, salt=QUOTE_WIZARD_SIGNING_SALT)

        response = self.client.get(
            f"{urlsplit(created.url).path}?{urlencode({'wizard_completed': token})}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("quote_wizard_completed_key", response.context)

    def test_complete_draft_is_saved_without_publishing(self):
        response = self.client.post(self.url, {**self.data, "action": "draft"})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Quote.objects.get().status, Quote.Status.DRAFT)
        self.assertTrue(self.completion_token(response))

    def test_incomplete_draft_does_not_create_an_invalid_quote(self):
        response = self.client.post(
            self.url,
            {
                "title": "Rascunho parcial",
                "action": "draft",
                "wizard_organization_id": str(self.institution.pk),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(Quote.objects.exists())

    def test_existing_complete_post_without_wizard_context_still_works(self):
        data = {
            key: value
            for key, value in self.data.items()
            if key not in {"wizard_organization_id", "wizard_draft_id"}
        }

        response = self.client.post(self.url, data)

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Quote.objects.get().institution, self.institution)
        self.assertEqual(urlsplit(response.url).query, "")

    def test_submission_without_javascript_does_not_mark_progress_for_removal(self):
        response = self.client.post(self.url, {**self.data, "wizard_draft_id": ""})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Quote.objects.get().status, Quote.Status.OPEN)
        self.assertEqual(urlsplit(response.url).query, "")

    def test_failed_creation_does_not_mark_local_progress_for_removal(self):
        with (
            patch("bidxchange.services.quotes.record_audit", side_effect=RuntimeError),
            patch("bidxchange.views.quotes.signing.dumps") as sign_completion,
            self.assertRaises(RuntimeError),
        ):
            self.client.post(self.url, self.data)

        self.assertFalse(Quote.objects.exists())
        sign_completion.assert_not_called()

    def test_editing_a_draft_keeps_the_existing_form(self):
        self.client.post(self.url, {**self.data, "action": "draft"})
        quote = Quote.objects.get()

        response = self.client.get(
            reverse("institution:quote-update", kwargs={"quote_id": quote.pk})
        )

        self.assertTemplateUsed(response, "bidxchange/institution/quotes/form.html")
        self.assertIs(type(response.context["form"]), QuoteForm)
        self.assertNotIn("wizard_storage_key", response.context)

    def test_published_quote_deadline_extension_preserves_proposals_and_notifies(self):
        self.client.post(self.url, self.data)
        quote = Quote.objects.get()
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor participante",
            cnpj="12345678000202",
            email="participant@example.com",
            address="Rua do Fornecedor, 2",
        )
        OrganizationMembership.objects.create(
            organization=supplier,
            user=self.other_user,
            role=OrganizationMembership.Role.OWNER,
        )
        proposal = Proposal.objects.create(
            quote=quote,
            supplier=supplier,
            submitted_by=self.other_user,
            amount="100.00",
            delivery_date=quote.delivery_deadline,
            payment_terms="À vista",
            issues_tax_document=True,
        )
        previous = quote.closes_at
        new_deadline = timezone.localtime(previous) + timedelta(days=1)
        detail = reverse("institution:quote-detail", kwargs={"quote_id": quote.pk})
        url = f"{detail}prorrogar/"
        data = {
            "closes_at": new_deadline.strftime("%Y-%m-%dT%H:%M"),
            "title": "Título enviado fora do formulário",
        }

        self.assertContains(self.client.get(detail), url)
        self.assertContains(self.client.get(url), 'name="closes_at"')
        self.assertRedirects(self.client.post(url, data), detail)
        quote.refresh_from_db()
        proposal.refresh_from_db()
        self.assertEqual(quote.closes_at, new_deadline)
        self.assertEqual(quote.title, self.data["title"])
        self.assertEqual(quote.status, Quote.Status.OPEN)
        self.assertEqual(proposal.status, Proposal.Status.ACTIVE)
        self.assertEqual(quote.proposals.count(), 1)
        event = AuditEvent.objects.get(action="quote.deadline_extended")
        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.target_id, str(quote.pk))
        self.assertEqual(
            event.metadata,
            {
                "previous_closes_at": previous.isoformat(),
                "closes_at": quote.closes_at.isoformat(),
            },
        )
        notice = Notification.objects.get(kind="quote.deadline_extended")
        self.assertEqual(notice.recipient, self.other_user)
        self.assertEqual(
            notice.target_url,
            reverse("supplier:quote-detail", kwargs={"quote_id": quote.pk}),
        )

        self.assertTrue(self.client.post(url, data).context["form"]["closes_at"].errors)
        self.assertEqual(AuditEvent.objects.filter(action=event.action).count(), 1)
        self.assertEqual(Notification.objects.filter(kind=notice.kind).count(), 1)

    def test_published_quote_deadline_extension_rejects_invalid_access_and_state(self):
        self.client.post(self.url, self.data)
        quote = Quote.objects.get()
        detail = reverse("institution:quote-detail", kwargs={"quote_id": quote.pk})
        url = f"{detail}prorrogar/"
        new_deadline = timezone.localtime(quote.closes_at) + timedelta(days=1)
        data = {"closes_at": new_deadline.strftime("%Y-%m-%dT%H:%M")}

        self.select_organization(self.other_institution)
        self.assertEqual(self.client.post(url, data).status_code, 404)
        self.select_organization(self.institution)
        self.membership.role = OrganizationMembership.Role.MEMBER
        self.membership.save(update_fields=["role"])
        self.assertEqual(self.client.post(url, data).status_code, 403)
        self.membership.role = OrganizationMembership.Role.REQUESTER
        self.membership.save(update_fields=["role"])
        self.assertEqual(self.client.get(url).status_code, 200)

        for invalid_deadline in (
            timezone.localtime(quote.closes_at) - timedelta(minutes=1),
            new_deadline + timedelta(days=14),
        ):
            with self.subTest(deadline=invalid_deadline):
                response = self.client.post(
                    url, {"closes_at": invalid_deadline.strftime("%Y-%m-%dT%H:%M")}
                )
                self.assertTrue(response.context["form"]["closes_at"].errors)
        quote.refresh_from_db()
        self.assertEqual(quote.closes_at, new_deadline - timedelta(days=1))

        now = timezone.now()
        Quote.objects.filter(pk=quote.pk).update(
            opens_at=now - timedelta(days=1), closes_at=now - timedelta(seconds=1)
        )
        self.assertNotContains(self.client.get(detail), url)
        self.assertEqual(self.client.post(url, data).status_code, 404)
        self.assertFalse(
            AuditEvent.objects.filter(action="quote.deadline_extended").exists()
        )

    def test_wizard_keeps_domain_validation_and_custom_units(self):
        for changes, expected_error in (
            ({"category": ""}, "category"),
            ({"quantity": "-1"}, "quantity"),
            ({"closes_at": "2020-01-01T10:00"}, "closes_at"),
            ({"delivery_deadline": "2020-01-01"}, "delivery_deadline"),
            ({"unit": OTHER_UNIT_VALUE, "unit_custom": ""}, "unit_custom"),
        ):
            with self.subTest(field=expected_error):
                form = QuoteWizardForm(data={**self.data, **changes})
                self.assertFalse(form.is_valid())
                self.assertIn(expected_error, form.errors)

        form = QuoteWizardForm(
            data={**self.data, "unit": OTHER_UNIT_VALUE, "unit_custom": "bobinas"}
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["unit"], "bobinas")

    def test_inactive_category_cannot_be_used_after_resuming_the_wizard(self):
        self.category.is_active = False
        self.category.save(update_fields=["is_active"])

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("category", response.context["form"].errors)
        self.assertFalse(Quote.objects.exists())
