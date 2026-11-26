import json
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.membership import ACTIVE_ORGANIZATION_SESSION_KEY
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.models import Category, Proposal, Quote


class ProposalViewRulesTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.institution_owner = user_model.objects.create_user(
            email="institution-owner-rules@example.com",
            full_name="Institution Owner",
        )
        self.supplier_owner = user_model.objects.create_user(
            email="supplier-owner-rules@example.com",
            full_name="Supplier Owner",
        )
        self.supplier_requester = user_model.objects.create_user(
            email="supplier-requester-rules@example.com",
            full_name="Supplier Requester",
        )
        self.supplier_member = user_model.objects.create_user(
            email="supplier-member-rules@example.com",
            full_name="Supplier Member",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Regras",
            cnpj="12345678000201",
            email="institution-rules@example.com",
            address="Rua da Instituição, 1",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Regras",
            cnpj="12345678000202",
            email="supplier-rules@example.com",
            address="Rua do Fornecedor, 2",
        )
        OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.institution_owner,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.supplier_owner,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.supplier_requester,
            role=OrganizationMembership.Role.REQUESTER,
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=self.supplier_member,
            role=OrganizationMembership.Role.MEMBER,
        )
        self.category = Category.objects.create(
            name="Categoria Regras",
            slug="categoria-regras",
        )
        now = timezone.now()
        self.quote = Quote.objects.create(
            institution=self.institution,
            category=self.category,
            created_by=self.institution_owner,
            title="Cotação com regras",
            description="Cotação para validar as regras de propostas.",
            quantity=10,
            unit="unidades",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=3),
            delivery_deadline=(now + timedelta(days=10)).date(),
            status=Quote.Status.OPEN,
        )
        self.proposal = Proposal.objects.create(
            quote=self.quote,
            supplier=self.supplier,
            submitted_by=self.supplier_owner,
            amount="1000.00",
            delivery_date=(now + timedelta(days=8)).date(),
            payment_terms="30 dias",
            issues_tax_document=True,
        )

    def proposal_payload(self):
        return {
            "amount": "950.00",
            "delivery_date": self.quote.delivery_deadline.isoformat(),
            "payment_terms": "À vista",
            "brand": "Marca Teste",
            "notes": "Entrega inclusa.",
            "issues_tax_document": "on",
        }

    def csrf_client(self, user):
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        client.get(reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk}))
        return client, client.cookies["csrftoken"].value

    def submit_url(self):
        return reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk})

    def test_quote_history_shows_replacement_and_recorded_decision(self):
        self.client.force_login(self.supplier_owner)
        self.assertEqual(
            self.client.post(self.submit_url(), self.proposal_payload()).status_code,
            302,
        )
        replacement = Proposal.objects.get(
            quote=self.quote, supplier=self.supplier, status=Proposal.Status.ACTIVE
        )
        self.client.force_login(self.institution_owner)
        self.assertEqual(
            self.client.post(
                reverse(
                    "institution:proposal-select",
                    kwargs={"proposal_id": replacement.pk},
                ),
                {"confirm_selection": "1"},
            ).status_code,
            302,
        )

        detail = reverse("institution:quote-detail", kwargs={"quote_id": self.quote.pk})
        history_url = f"{detail}historico/"
        self.assertContains(self.client.get(detail), history_url)
        history = self.client.get(history_url)
        self.assertContains(history, self.supplier.legal_name)
        self.assertContains(history, "Substituída")
        self.assertContains(history, "Selecionada")
        self.assertContains(history, "Decisão registrada")
        self.assertEqual(history.context["decision"].actor, self.institution_owner)
        self.assertContains(history, "Classificação registrada")
        for proposal in (self.proposal, replacement):
            self.assertContains(
                history,
                reverse(
                    "institution:proposal-detail", kwargs={"proposal_id": proposal.pk}
                ),
            )

    def test_supplier_quote_history_is_limited_to_its_own_versions(self):
        competing_supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Concorrente confidencial",
            cnpj="12034196000131",
            email="competitor@example.com",
            address="Rua do Fornecedor, 3",
        )
        OrganizationMembership.objects.create(
            organization=competing_supplier,
            user=self.supplier_owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(self.supplier_owner)
        detail = reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk})
        history_url = f"{detail}historico/"
        session = self.client.session
        session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(competing_supplier.pk)
        session.save()
        self.assertNotContains(self.client.get(detail), history_url)
        self.assertEqual(self.client.get(history_url).status_code, 404)

        contender = Proposal.objects.create(
            quote=self.quote,
            supplier=competing_supplier,
            submitted_by=self.supplier_owner,
            amount="321.00",
            delivery_date=self.quote.delivery_deadline,
            payment_terms="À vista",
            issues_tax_document=True,
        )
        session = self.client.session
        session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(self.supplier.pk)
        session.save()
        self.assertEqual(
            self.client.post(self.submit_url(), self.proposal_payload()).status_code,
            302,
        )
        self.institution.is_active = False
        self.institution.save(update_fields=["is_active"])
        history = self.client.get(history_url)
        self.assertContains(history, "Recebimento indisponível")
        self.assertNotContains(history, "Recebimento encerrado")
        self.institution.is_active = True
        self.institution.save(update_fields=["is_active"])
        self.client.force_login(self.institution_owner)
        self.assertEqual(
            self.client.post(
                reverse(
                    "institution:proposal-select", kwargs={"proposal_id": contender.pk}
                ),
                {"confirm_selection": "1"},
            ).status_code,
            302,
        )

        self.client.force_login(self.supplier_requester)
        history = self.client.get(history_url)
        self.assertContains(self.client.get(detail), history_url)
        self.assertContains(history, "Substituída")
        self.assertContains(history, "Não selecionada")
        self.assertNotContains(history, competing_supplier.legal_name)
        self.assertNotContains(history, str(contender.pk))
        self.assertNotContains(history, "321,00")
        self.assertNotContains(history, "Classificação registrada")

    def test_institution_quote_history_respects_active_organization(self):
        another_institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra instituição",
            cnpj="12034196000131",
            email="other-institution@example.com",
        )
        OrganizationMembership.objects.create(
            organization=another_institution,
            user=self.institution_owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(self.institution_owner)
        history_url = reverse(
            "institution:quote-history", kwargs={"quote_id": self.quote.pk}
        )
        session = self.client.session
        session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(another_institution.pk)
        session.save()
        self.assertEqual(self.client.get(history_url).status_code, 404)

        self.proposal.delete()
        session = self.client.session
        session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(self.institution.pk)
        session.save()
        history = self.client.get(history_url)
        self.assertContains(history, "Nenhuma proposta recebida.")
        self.assertContains(history, "Nenhuma proposta escolhida.")

    def test_localized_amount_is_saved_exactly_and_preserves_offer_history(self):
        self.client.force_login(self.supplier_owner)
        response = self.client.post(
            self.submit_url(), {**self.proposal_payload(), "amount": "R$ 1.234,56"}
        )
        self.assertEqual(response.status_code, 302)
        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.SUPERSEDED)
        replacement = Proposal.objects.get(
            quote=self.quote, supplier=self.supplier, status=Proposal.Status.ACTIVE
        )
        self.assertEqual(replacement.amount, Decimal("1234.56"))

    def test_supplier_receives_wizard_and_html_error_preserves_commercial_fields(self):
        self.client.force_login(self.supplier_owner)
        detail = self.client.get(
            reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk})
        )
        self.assertContains(detail, "data-proposal-wizard")
        self.assertContains(detail, 'value="R$ 1.000,00"')
        response = self.client.post(
            self.submit_url(),
            {**self.proposal_payload(), "amount": "R$ 0,00", "notes": "Não perder"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertContains(response, "Não perder", status_code=422)
        self.assertContains(response, 'value="R$ 0,00"', status_code=422)
        self.assertTrue(response.context["proposal_form"]["amount"].errors)

    def test_submission_context_keeps_quote_facts_accessible_without_duplication(self):
        self.client.force_login(self.supplier_owner)
        detail_url = reverse(
            "supplier:quote-detail", kwargs={"quote_id": self.quote.pk}
        )
        for updating in (True, False):
            with self.subTest(updating=updating):
                if not updating:
                    self.proposal.status = Proposal.Status.SUPERSEDED
                    self.proposal.save(update_fields=["status"])
                response = self.client.get(detail_url)
                self.assertContains(
                    response, 'class="proposal-context-details"', count=1
                )
                self.assertContains(response, self.quote.description, count=1)
                self.assertNotContains(response, 'class="summary-strip"')
                self.assertNotContains(response, 'class="proposal-desktop-scope"')
                heading = "Atualizar proposta" if updating else "Enviar proposta"
                self.assertContains(response, f"<h1>{heading}</h1>", html=True)
                scope = (
                    response.content.decode()
                    .split('<details class="proposal-context-details">', 1)[1]
                    .split("</details>", 1)[0]
                )
                for label, value in response.context["facts"]:
                    self.assertIn(f"<dt>{label}</dt>", scope)
                    self.assertIn(str(value), scope)
                self.assertIn(self.quote.get_urgency_display(), scope)
                self.assertIn(str(self.quote.institution), scope)
                self.assertContains(response, f'action="{self.submit_url()}"')
                self.assertContains(response, 'name="csrfmiddlewaretoken"')
                for name in ProposalForm.Meta.fields:
                    self.assertContains(response, f'name="{name}"', count=1)
                self.assertContains(response, "<noscript>")

    def assert_no_new_proposal(self):
        self.assertEqual(
            Proposal.objects.filter(quote=self.quote, supplier=self.supplier).count(),
            1,
        )

    def test_csrf_failures_return_recoverable_json_error(self):
        client, token = self.csrf_client(self.supplier_requester)
        payloads = {
            "ausente": self.proposal_payload(),
            "inválido": {**self.proposal_payload(), "csrfmiddlewaretoken": "x" * 64},
        }

        for scenario, payload in payloads.items():
            with self.subTest(scenario=scenario):
                response = client.post(
                    self.submit_url(),
                    payload,
                    headers={"accept": "application/json"},
                )

                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["error"]["code"], "csrf_failed")
                self.assertIn(
                    "Recarregue a página", response.json()["error"]["message"]
                )
                self.assertNotIn("CSRF", response.content.decode())
                self.assertNotIn(token, response.content.decode())
        self.assert_no_new_proposal()

    def test_csrf_failure_after_new_login_is_distinct_from_permission_denied(self):
        client, stale_token = self.csrf_client(self.supplier_requester)
        client.logout()
        client.force_login(self.supplier_requester)

        response = client.post(
            self.submit_url(),
            {**self.proposal_payload(), "csrfmiddlewaretoken": stale_token},
            headers={"accept": "application/json"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "csrf_failed")
        self.assert_no_new_proposal()

        member_client, member_token = self.csrf_client(self.supplier_member)
        denied = member_client.post(
            self.submit_url(),
            {**self.proposal_payload(), "csrfmiddlewaretoken": member_token},
            headers={"accept": "application/json"},
        )

        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["code"], "permission_denied")
        self.assert_no_new_proposal()

    def test_csrf_failure_html_explains_recovery_without_technical_reason(self):
        client, _token = self.csrf_client(self.supplier_requester)
        detail_url = reverse(
            "supplier:quote-detail", kwargs={"quote_id": self.quote.pk}
        )

        response = client.post(
            self.submit_url(),
            self.proposal_payload(),
            headers={"referer": f"http://testserver{detail_url}"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTemplateUsed(response, "accounts/errors/csrf.html")
        self.assertContains(response, "Formulário expirado", status_code=403)
        self.assertContains(
            response, f'href="http://testserver{detail_url}"', status_code=403
        )
        self.assertContains(
            response, f'href="{reverse("accounts:login")}"', status_code=403
        )
        self.assertNotContains(response, "CSRF", status_code=403)
        self.assertNotContains(response, "outro nível de acesso", status_code=403)
        self.assert_no_new_proposal()

    def test_csrf_failure_ignores_external_referer(self):
        client, _token = self.csrf_client(self.supplier_requester)

        response = client.post(
            self.submit_url(),
            self.proposal_payload(),
            headers={"referer": "https://malicioso.example/formulario"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertNotContains(response, "malicioso.example", status_code=403)
        self.assertContains(
            response, f'href="{reverse("core:workspace-entry")}"', status_code=403
        )

    def test_delivery_date_cannot_exceed_quote_deadline(self):
        form = ProposalForm(
            {
                **self.proposal_payload(),
                "delivery_date": (
                    self.quote.delivery_deadline + timedelta(days=1)
                ).isoformat(),
            },
            quote=self.quote,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("prazo limite da cotação", form.errors["delivery_date"][0])

    def test_detail_only_offers_safe_comparison_to_institution(self):
        supplier_detail_url = reverse(
            "supplier:proposal-detail", kwargs={"proposal_id": self.proposal.pk}
        )
        institution_detail_url = reverse(
            "institution:proposal-detail", kwargs={"proposal_id": self.proposal.pk}
        )
        compare_url = reverse(
            "institution:proposal-compare", kwargs={"quote_id": self.quote.pk}
        )
        select_url = reverse(
            "institution:proposal-select", kwargs={"proposal_id": self.proposal.pk}
        )

        self.client.force_login(self.supplier_owner)
        supplier_response = self.client.get(supplier_detail_url)
        self.assertEqual(supplier_response.status_code, 200)
        self.assertNotContains(supplier_response, compare_url)

        self.client.force_login(self.institution_owner)
        institution_response = self.client.get(institution_detail_url)
        self.assertContains(institution_response, "Revisar e selecionar")
        self.assertContains(institution_response, compare_url)
        self.assertNotContains(institution_response, select_url)

    def test_compare_disables_selection_when_quote_is_not_open(self):
        self.quote.status = Quote.Status.CLOSED_WITHOUT_WINNER
        self.quote.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.institution_owner)

        response = self.client.get(
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["can_select"])
        self.assertEqual(
            response.context["page_description"],
            "Cotação com regras · 1 proposta atual.",
        )

    def test_compare_disables_selection_without_active_proposal(self):
        self.proposal.status = Proposal.Status.REJECTED
        self.proposal.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.institution_owner)

        response = self.client.get(
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk})
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["can_select"])

    def test_selection_rejects_invalid_decision_context(self):
        self.client.force_login(self.institution_owner)

        response = self.client.post(
            reverse(
                "institution:proposal-select",
                kwargs={"proposal_id": self.proposal.pk},
            ),
            {
                "confirm_selection": "1",
                "decision_context": "{invalid-json",
            },
        )

        self.assertRedirects(
            response,
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk}),
        )
        self.quote.refresh_from_db()
        self.proposal.refresh_from_db()
        self.assertIsNone(self.quote.winning_proposal)
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)

    def test_selection_rejects_invalid_objective_limit(self):
        self.client.force_login(self.institution_owner)

        response = self.client.post(
            reverse(
                "institution:proposal-select",
                kwargs={"proposal_id": self.proposal.pk},
            ),
            {
                "confirm_selection": "1",
                "decision_context": json.dumps(
                    {
                        "version": 2,
                        "weights": {"invoice": 3, "price": 2, "delivery": 1},
                        "constraints": {
                            "invoice_required": True,
                            "max_amount": -1,
                            "delivery_by": None,
                        },
                    }
                ),
            },
        )

        self.assertRedirects(
            response,
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk}),
        )
        self.quote.refresh_from_db()
        self.proposal.refresh_from_db()
        self.assertIsNone(self.quote.winning_proposal)
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)

    def test_member_cannot_submit_or_see_submission_form(self):
        self.client.force_login(self.supplier_member)

        detail_response = self.client.get(
            reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk})
        )
        submit_response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            self.proposal_payload(),
        )

        self.assertFalse(detail_response.context["can_submit_proposal"])
        self.assertEqual(submit_response.status_code, 403)
        self.assertNotContains(
            submit_response,
            self.quote.title,
            status_code=403,
        )
        self.assertNotContains(
            submit_response,
            self.quote.description,
            status_code=403,
        )
        self.assertEqual(
            Proposal.objects.filter(quote=self.quote, supplier=self.supplier).count(),
            1,
        )

    def test_invalid_submission_does_not_disclose_draft_quote(self):
        self.proposal.delete()
        self.quote.status = Quote.Status.DRAFT
        self.quote.save(update_fields=["status", "updated_at"])
        self.client.force_login(self.supplier_owner)
        detail_url = reverse(
            "supplier:quote-detail",
            kwargs={"quote_id": self.quote.pk},
        )
        url = reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk})

        detail_response = self.client.get(detail_url)

        self.assertEqual(detail_response.status_code, 404)
        self.assertNotContains(detail_response, self.quote.title, status_code=404)
        self.assertNotContains(detail_response, self.quote.description, status_code=404)
        for headers in ({}, {"accept": "application/json"}):
            with self.subTest(headers=headers):
                response = self.client.post(url, {}, headers=headers)

                self.assertEqual(response.status_code, 404)
                self.assertNotContains(response, self.quote.title, status_code=404)
                self.assertNotContains(
                    response, self.quote.description, status_code=404
                )

    def test_invalid_submission_does_not_disclose_expired_quote(self):
        self.quote.closes_at = timezone.now() - timedelta(minutes=1)
        self.quote.save(update_fields=["closes_at", "updated_at"])
        self.client.force_login(self.supplier_owner)

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            {"brand": "Valor inválido que não pode revelar a cotação"},
        )

        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, self.quote.title, status_code=404)
        self.assertNotContains(response, self.quote.description, status_code=404)

    def test_async_invalid_submission_does_not_disclose_inactive_institution(self):
        self.proposal.delete()
        self.institution.is_active = False
        self.institution.save(update_fields=["is_active", "updated_at"])
        self.client.force_login(self.supplier_owner)

        detail_response = self.client.get(
            reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk})
        )
        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            {"brand": "Valor inválido que não pode revelar a cotação"},
            headers={"accept": "application/json"},
        )

        self.assertEqual(detail_response.status_code, 404)
        self.assertNotContains(detail_response, self.quote.title, status_code=404)
        self.assertNotContains(detail_response, self.quote.description, status_code=404)
        self.assertEqual(response.status_code, 404)
        self.assertNotContains(response, self.quote.title, status_code=404)
        self.assertNotContains(response, self.quote.description, status_code=404)

    def test_requester_can_submit_proposal(self):
        self.client.force_login(self.supplier_requester)

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            self.proposal_payload(),
        )

        replacement = Proposal.objects.get(
            quote=self.quote,
            supplier=self.supplier,
            status=Proposal.Status.ACTIVE,
        )
        self.assertRedirects(
            response,
            reverse("supplier:proposal-detail", kwargs={"proposal_id": replacement.pk}),
        )
        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.SUPERSEDED)

    def test_invalid_submission_preserves_values_and_shows_field_error(self):
        self.client.force_login(self.supplier_owner)
        payload = {
            **self.proposal_payload(),
            "brand": "Marca que não pode ser perdida",
            "delivery_date": (
                self.quote.delivery_deadline + timedelta(days=1)
            ).isoformat(),
        }

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            payload,
        )

        self.assertEqual(response.status_code, 422)
        self.assertContains(
            response,
            "Marca que não pode ser perdida",
            status_code=422,
        )
        self.assertContains(response, "prazo limite da cotação", status_code=422)

    def test_async_invalid_submission_returns_errors_by_field(self):
        self.client.force_login(self.supplier_owner)
        payload = {
            **self.proposal_payload(),
            "delivery_date": (
                self.quote.delivery_deadline + timedelta(days=1)
            ).isoformat(),
        }

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            payload,
            headers={"accept": "application/json"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertFalse(response.json()["ok"])
        self.assertIn("delivery_date", response.json()["errors"])

    def test_async_valid_submission_returns_redirect_without_html_refresh(self):
        self.client.force_login(self.supplier_requester)

        response = self.client.post(
            reverse("supplier:proposal-submit", kwargs={"quote_id": self.quote.pk}),
            self.proposal_payload(),
            headers={"accept": "application/json"},
        )

        replacement = Proposal.objects.get(
            quote=self.quote,
            supplier=self.supplier,
            status=Proposal.Status.ACTIVE,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["redirect_url"],
            reverse(
                "supplier:proposal-detail",
                kwargs={"proposal_id": replacement.pk},
            ),
        )
