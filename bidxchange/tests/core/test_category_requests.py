from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from accounts.models import EmailOutbox, Organization, OrganizationMembership
from bidxchange.models import Category, SupportRequest


class CategoryRequestTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.supplier_user = user_model.objects.create_user(
            email="fornecedor@example.com",
            full_name="Fornecedor",
            password="Senha-forte-123",
        )
        self.staff_user = user_model.objects.create_user(
            email="dev@example.com",
            full_name="Equipe BidXchange",
            password="Senha-forte-123",
            is_staff=True,
        )
        self.institution_user = user_model.objects.create_user(
            email="compras@example.com",
            full_name="Compras",
            password="Senha-forte-123",
        )
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Teste",
            cnpj="12345678000950",
            email="fornecedor-org@example.com",
            address="Rua A, 1",
        )
        institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Teste",
            cnpj="12345678000951",
            email="instituicao-org@example.com",
            address="Rua B, 2",
        )
        for organization, user, role in (
            (supplier, self.supplier_user, OrganizationMembership.Role.OWNER),
            (supplier, self.staff_user, OrganizationMembership.Role.MEMBER),
            (institution, self.institution_user, OrganizationMembership.Role.OWNER),
        ):
            OrganizationMembership.objects.create(
                organization=organization, user=user, role=role
            )

    def request_category(self, name="Papelaria", products="Caneta\nCaderno"):
        self.client.force_login(self.supplier_user)
        response = self.client.post(
            reverse("supplier:support"),
            {
                "kind": SupportRequest.Kind.CATEGORY,
                "requested_category_name": name,
                "requested_category_products": products,
                "response_email": "fornecedor@example.com",
            },
        )
        self.client.logout()
        return response

    def review(self, support_request, **data):
        self.client.force_login(self.staff_user)
        prefix = str(support_request.pk)
        payload = {"support_request": prefix}
        payload.update({f"{prefix}-{key}": value for key, value in data.items()})
        return self.client.post(reverse("supplier:support-admin"), payload)

    def test_supplier_requests_new_category(self):
        response = self.request_category()

        self.assertEqual(response.status_code, 302)
        support_request = SupportRequest.objects.get()
        self.assertEqual(support_request.kind, SupportRequest.Kind.CATEGORY)
        self.assertEqual(support_request.subject, "Adicionar Categoria: Papelaria")
        self.assertEqual(support_request.requested_category_products, "Caneta\nCaderno")

    def test_supplier_cannot_request_existing_category(self):
        Category.objects.create(name="Papelaria", slug="papelaria")

        response = self.request_category(name="papelaria")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Essa categoria já existe.")
        self.assertFalse(SupportRequest.objects.exists())

    def test_institution_support_has_no_category_option(self):
        self.client.force_login(self.institution_user)

        response = self.client.get(reverse("institution:support"))

        self.assertNotContains(response, "Adicionar Categoria")

    def test_support_admin_requires_staff(self):
        self.client.force_login(self.supplier_user)

        response = self.client.get(reverse("supplier:support-admin"))

        self.assertEqual(response.status_code, 403)

    def test_staff_sees_all_requests(self):
        self.request_category()
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("supplier:support-admin"))

        self.assertContains(response, "Adicionar Categoria: Papelaria")
        self.assertContains(response, "Aprovar e criar categoria")

    def test_approve_creates_category_and_emails_supplier(self):
        self.request_category()
        support_request = SupportRequest.objects.get()

        response = self.review(
            support_request,
            decision="approve",
            name="Papelaria",
            products="Caneta\nCaderno",
        )

        self.assertEqual(response.status_code, 302)
        support_request.refresh_from_db()
        category = Category.objects.get(name="Papelaria")
        self.assertEqual(support_request.created_category, category)
        self.assertEqual(
            support_request.category_decision,
            SupportRequest.CategoryDecision.APPROVED,
        )
        email = EmailOutbox.objects.get(recipient="fornecedor@example.com")
        self.assertIn("aprovada", email.subject)
        self.assertIn("Papelaria", email.text_body)

    def test_edited_approval_is_reported_to_supplier(self):
        self.request_category(name="papelaria escolar")
        support_request = SupportRequest.objects.get()

        self.review(
            support_request,
            decision="approve",
            name="Papelaria",
            products="Caneta\nCaderno",
        )

        support_request.refresh_from_db()
        self.assertEqual(
            support_request.category_decision,
            SupportRequest.CategoryDecision.APPROVED_WITH_CHANGES,
        )
        self.assertEqual(Category.objects.get(name="Papelaria").slug, "papelaria")
        email = EmailOutbox.objects.get(recipient="fornecedor@example.com")
        self.assertIn("aprovado com ajustes", email.text_body)

    def test_reject_requires_reason_and_emails_supplier(self):
        self.request_category()
        support_request = SupportRequest.objects.get()

        response = self.review(support_request, decision="reject", reason="")
        self.assertEqual(response.status_code, 400)

        self.review(support_request, decision="reject", reason="Já coberta.")

        support_request.refresh_from_db()
        self.assertEqual(
            support_request.category_decision,
            SupportRequest.CategoryDecision.REJECTED,
        )
        self.assertFalse(Category.objects.filter(name="Papelaria").exists())
        email = EmailOutbox.objects.get(recipient="fornecedor@example.com")
        self.assertIn("recusado", email.text_body)
        self.assertIn("Já coberta.", email.text_body)

    def test_request_cannot_be_reviewed_twice(self):
        self.request_category()
        support_request = SupportRequest.objects.get()
        self.review(support_request, decision="reject", reason="Não.")

        response = self.review(support_request, decision="approve", name="Papelaria")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Category.objects.filter(name="Papelaria").exists())
        self.assertEqual(EmailOutbox.objects.count(), 1)
