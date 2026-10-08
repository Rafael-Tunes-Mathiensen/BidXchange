import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import AuditEvent, Category, Proposal, Quote


def criteria(*, invoice_required=True, max_amount=None, weights=None):
    return {
        "version": 2,
        "weights": weights or {"invoice": 3, "price": 2, "delivery": 1},
        "constraints": {
            "invoice_required": invoice_required,
            "max_amount": max_amount,
            "delivery_by": None,
        },
    }


class QuoteDecisionCriteriaTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.owner = user_model.objects.create_user(
            email="criteria-owner@example.com", full_name="Criteria Owner"
        )
        self.member = user_model.objects.create_user(
            email="criteria-member@example.com", full_name="Criteria Member"
        )
        self.supplier_user = user_model.objects.create_user(
            email="criteria-supplier@example.com", full_name="Criteria Supplier"
        )
        self.other_supplier_user = user_model.objects.create_user(
            email="criteria-other@example.com", full_name="Criteria Other"
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Critérios",
            cnpj="12345678000301",
            email="institution-criteria@example.com",
            address="Rua da Instituição, 1",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Com Nota",
            cnpj="12345678000302",
            email="supplier-invoice@example.com",
            address="Rua do Fornecedor, 2",
        )
        self.other_supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Sem Nota",
            cnpj="12345678000303",
            email="supplier-no-invoice@example.com",
            address="Rua do Fornecedor, 3",
        )
        for organization, user, role in (
            (self.institution, self.owner, OrganizationMembership.Role.OWNER),
            (self.institution, self.member, OrganizationMembership.Role.MEMBER),
            (self.supplier, self.supplier_user, OrganizationMembership.Role.OWNER),
            (
                self.other_supplier,
                self.other_supplier_user,
                OrganizationMembership.Role.OWNER,
            ),
        ):
            OrganizationMembership.objects.create(
                organization=organization, user=user, role=role
            )
        category = Category.objects.create(
            name="Categoria Critérios", slug="categoria-criterios"
        )
        now = timezone.now()
        self.quote = Quote.objects.create(
            institution=self.institution,
            category=category,
            created_by=self.owner,
            title="Cotação com critérios",
            description="Cotação para validar critérios persistidos.",
            quantity=5,
            unit="kits",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=3),
            delivery_deadline=(now + timedelta(days=10)).date(),
            status=Quote.Status.OPEN,
        )
        delivery_date = (now + timedelta(days=6)).date()
        self.invoice_proposal = Proposal.objects.create(
            quote=self.quote,
            supplier=self.supplier,
            submitted_by=self.supplier_user,
            amount="100.00",
            delivery_date=delivery_date,
            payment_terms="30 dias",
            issues_tax_document=True,
        )
        self.cheaper_proposal = Proposal.objects.create(
            quote=self.quote,
            supplier=self.other_supplier,
            submitted_by=self.other_supplier_user,
            amount="99.00",
            delivery_date=delivery_date,
            payment_terms="30 dias",
            issues_tax_document=False,
        )

    def criteria_url(self):
        return reverse(
            "institution:proposal-criteria", kwargs={"quote_id": self.quote.pk}
        )

    def save_criteria(self, payload, user=None):
        self.client.force_login(user or self.owner)
        return self.client.post(
            self.criteria_url(),
            data=json.dumps(payload),
            content_type="application/json",
        )

    def best_amounts(self):
        """Melhor valor exibido nas telas da instituição e do fornecedor."""

        self.client.force_login(self.owner)
        institution_detail = self.client.get(
            reverse("institution:quote-detail", kwargs={"quote_id": self.quote.pk})
        )
        institution_list = self.client.get(reverse("institution:quote-list"))
        self.client.force_login(self.supplier_user)
        supplier_detail = self.client.get(
            reverse("supplier:quote-detail", kwargs={"quote_id": self.quote.pk})
        )
        supplier_list = self.client.get(reverse("supplier:quote-list"))
        return {
            "institution_detail": institution_detail.context["facts"][-1][1],
            "institution_list": institution_list.context["rows"][0]["cells"][-1],
            "supplier_detail": supplier_detail.context["facts"][-1][1],
            "supplier_list": supplier_list.context["rows"][0]["cells"][-1],
        }

    def test_default_criteria_require_invoice_on_every_screen(self):
        self.assertEqual(
            set(self.best_amounts().values()),
            {"R$ 100,00"},
        )

    def test_saved_criteria_drive_best_proposal_on_every_screen(self):
        response = self.save_criteria(
            criteria(
                invoice_required=False,
                weights={
                    "invoice": 0,
                    "price": 3,
                    "delivery": 0,
                },
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ok"])
        self.assertEqual(set(self.best_amounts().values()), {"R$ 99,00"})

    def test_max_amount_excludes_offers_before_price_ordering(self):
        self.save_criteria(criteria(invoice_required=False, max_amount="99.50"))
        self.invoice_proposal.amount = "99.80"
        self.invoice_proposal.save(update_fields=["amount", "updated_at"])

        self.assertEqual(set(self.best_amounts().values()), {"R$ 99,00"})

    def test_save_normalizes_and_audits_criteria(self):
        response = self.save_criteria(criteria(invoice_required=False, max_amount=150))

        self.assertEqual(response.status_code, 200)
        self.quote.refresh_from_db()
        self.assertEqual(
            self.quote.decision_preferences["constraints"]["max_amount"], "150.00"
        )
        self.assertFalse(
            self.quote.decision_preferences["constraints"]["invoice_required"]
        )
        event = AuditEvent.objects.get(action="quote.decision_criteria_updated")
        self.assertEqual(event.metadata["criteria"], self.quote.decision_preferences)

    def test_compare_loads_saved_criteria_from_server(self):
        self.save_criteria(criteria(invoice_required=False))

        response = self.client.get(
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk})
        )

        self.assertTrue(response.context["can_edit_criteria"])
        self.assertFalse(
            response.context["decision_preferences"]["constraints"]["invoice_required"]
        )
        self.assertContains(response, 'id="proposal-decision-preferences"')
        self.assertContains(response, "data-can-edit-criteria")

    def test_member_sees_criteria_read_only_and_cannot_save(self):
        self.client.force_login(self.member)
        page = self.client.get(
            reverse("institution:proposal-compare", kwargs={"quote_id": self.quote.pk})
        )
        response = self.save_criteria(criteria(invoice_required=False), self.member)

        self.assertFalse(page.context["can_edit_criteria"])
        self.assertNotContains(page, "data-reset-ranking")
        self.assertEqual(response.status_code, 403)
        self.quote.refresh_from_db()
        self.assertIsNone(self.quote.decision_preferences)

    def test_supplier_cannot_save_criteria(self):
        response = self.save_criteria(
            criteria(invoice_required=False), self.supplier_user
        )

        self.assertIn(response.status_code, {403, 404})
        self.quote.refresh_from_db()
        self.assertIsNone(self.quote.decision_preferences)

    def test_rejects_invalid_criteria_and_closed_quotes(self):
        self.client.force_login(self.owner)
        invalid_json = self.client.post(
            self.criteria_url(), data="{invalid", content_type="application/json"
        )
        invalid_limit = self.save_criteria(criteria(max_amount=-1))
        self.quote.status = Quote.Status.CLOSED_WITHOUT_WINNER
        self.quote.save(update_fields=["status", "updated_at"])
        closed = self.save_criteria(criteria(invoice_required=False))

        self.assertEqual(invalid_json.status_code, 400)
        self.assertEqual(invalid_limit.status_code, 400)
        self.assertEqual(closed.status_code, 400)
        self.quote.refresh_from_db()
        self.assertIsNone(self.quote.decision_preferences)

    def test_criteria_save_requires_csrf_token(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)

        response = client.post(
            self.criteria_url(),
            data=json.dumps(criteria(invoice_required=False)),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 403)
        self.quote.refresh_from_db()
        self.assertIsNone(self.quote.decision_preferences)

    def test_selection_without_context_uses_saved_criteria(self):
        saved = criteria(invoice_required=False)
        self.save_criteria(saved)

        self.client.post(
            reverse(
                "institution:proposal-select",
                kwargs={"proposal_id": self.cheaper_proposal.pk},
            ),
            {"confirm_selection": "1"},
        )

        event = AuditEvent.objects.get(action="proposal.selected")
        snapshot = event.metadata["decision_snapshot"]
        self.assertEqual(snapshot["scope"], "quote_criteria")
        self.assertFalse(snapshot["criteria"]["constraints"]["invoice_required"])
        # Com os critérios padrão a proposta sem nota ficaria sem posição.
        self.assertIsNotNone(snapshot["selected_position"])

    def test_selection_context_is_persisted_as_quote_criteria(self):
        self.client.force_login(self.owner)
        self.client.post(
            reverse(
                "institution:proposal-select",
                kwargs={"proposal_id": self.invoice_proposal.pk},
            ),
            {
                "confirm_selection": "1",
                "decision_context": json.dumps(criteria(max_amount=500)),
            },
        )

        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITH_WINNER)
        self.assertEqual(
            self.quote.decision_preferences["constraints"]["max_amount"], "500.00"
        )
