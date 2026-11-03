from unittest import mock

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from accounts.models import EmailOutbox, Organization, OrganizationMembership
from bidxchange.models import Category, SupportRequest


class SupportTestBase(TestCase):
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
            (institution, self.institution_user, OrganizationMembership.Role.OWNER),
        ):
            OrganizationMembership.objects.create(
                organization=organization, user=user, role=role
            )


class CategoryRequestTests(SupportTestBase):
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
        return self.client.post(reverse("core:admin-support"), payload)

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

        response = self.client.get(reverse("core:admin-support"))

        self.assertEqual(response.status_code, 403)

    def test_staff_sees_all_requests(self):
        self.request_category()
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("core:admin-support"))

        self.assertContains(response, "Adicionar Categoria: Papelaria")
        self.assertContains(response, "Aprovar e criar categoria")

    def test_approve_race_on_unique_name_returns_form_error(self):
        self.request_category()
        support_request = SupportRequest.objects.get()

        with mock.patch.object(
            Category.objects, "create", side_effect=IntegrityError("unique")
        ):
            response = self.review(
                support_request,
                decision="approve",
                name="Papelaria",
                products="Caneta",
            )

        self.assertEqual(response.status_code, 400)
        support_request.refresh_from_db()
        self.assertEqual(support_request.category_decision, "")
        self.assertFalse(
            EmailOutbox.objects.filter(recipient="fornecedor@example.com").exists()
        )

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
        self.assertIn("Pedido de categoria aprovado |", email.subject)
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

    def test_admin_area_has_no_organization_features(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("core:admin-support"))

        self.assertContains(response, "Chamados")
        self.assertContains(response, reverse("core:admin-reports"))
        for label in ("Nova cotação", "Oportunidades", "Propostas", ">Suporte<"):
            self.assertNotContains(response, label)
        self.assertRedirects(
            self.client.get(reverse("core:workspace-support")),
            reverse("core:admin-support"),
        )

    def test_same_products_with_windows_newlines_is_not_an_edit(self):
        self.request_category()
        support_request = SupportRequest.objects.get()

        self.review(
            support_request,
            decision="approve",
            name="Papelaria",
            products="Caneta\r\nCaderno\r\n",
        )

        support_request.refresh_from_db()
        self.assertEqual(
            support_request.category_decision,
            SupportRequest.CategoryDecision.APPROVED,
        )
        self.assertEqual(
            Category.objects.get(name="Papelaria").description, "Caneta\nCaderno"
        )


class SupportAnswerTests(SupportTestBase):
    def open_general_request(self):
        return SupportRequest.objects.create(
            requester=self.supplier_user,
            subject="Dúvida sobre propostas",
            description="Como edito uma proposta?",
            response_email="fornecedor@example.com",
        )

    def answer(self, support_request, **data):
        self.client.force_login(self.staff_user)
        prefix = str(support_request.pk)
        payload = {"support_request": prefix, "form": "answer"}
        payload.update({f"{prefix}-{key}": value for key, value in data.items()})
        return self.client.post(reverse("core:admin-support"), payload)

    def test_staff_sees_answer_form_for_open_request(self):
        self.open_general_request()
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("core:admin-support"))

        self.assertContains(response, "Responder e encerrar")

    def test_answer_is_saved_shown_and_emailed(self):
        support_request = self.open_general_request()

        response = self.answer(
            support_request, decision="answer", response="Abra a proposta."
        )

        self.assertEqual(response.status_code, 302)
        support_request.refresh_from_db()
        self.assertEqual(support_request.status, SupportRequest.Status.ANSWERED)
        self.assertEqual(support_request.response, "Abra a proposta.")
        self.assertEqual(support_request.assigned_to, self.staff_user)
        email = EmailOutbox.objects.get(recipient="fornecedor@example.com")
        self.assertIn("Abra a proposta.", email.text_body)
        self.client.force_login(self.supplier_user)
        history = self.client.get(reverse("supplier:support"))
        self.assertContains(history, "Abra a proposta.")

    def test_close_hides_form_and_blocks_new_answers(self):
        support_request = self.open_general_request()
        self.answer(support_request, decision="close", response="Resolvido.")

        support_request.refresh_from_db()
        self.assertEqual(support_request.status, SupportRequest.Status.CLOSED)
        page = self.client.get(reverse("core:admin-support"))
        self.assertNotContains(page, "Responder e encerrar")
        retry = self.answer(support_request, decision="answer", response="De novo.")
        self.assertEqual(retry.status_code, 400)
        self.assertEqual(EmailOutbox.objects.count(), 1)

    def test_empty_answer_is_rejected(self):
        support_request = self.open_general_request()

        response = self.answer(support_request, decision="answer", response="  ")

        self.assertEqual(response.status_code, 400)
        self.assertFalse(EmailOutbox.objects.exists())

    def test_supplier_cannot_answer(self):
        support_request = self.open_general_request()
        self.client.force_login(self.supplier_user)
        prefix = str(support_request.pk)

        response = self.client.post(
            reverse("core:admin-support"),
            {
                "support_request": prefix,
                "form": "answer",
                f"{prefix}-decision": "answer",
                f"{prefix}-response": "Oi",
            },
        )

        self.assertEqual(response.status_code, 403)
