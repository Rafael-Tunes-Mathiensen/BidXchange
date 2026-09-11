from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Category, Quote
from bidxchange.presentation import format_proposal_count


class ProposalCountFormattingTests(SimpleTestCase):
    def test_formats_singular_and_plural_without_parenthetical_suffixes(self):
        self.assertEqual(format_proposal_count(0), "0 propostas")
        self.assertEqual(format_proposal_count(1), "1 proposta")
        self.assertEqual(format_proposal_count(2), "2 propostas")


class DashboardViewTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="painel@example.com",
            full_name="Responsável Painel",
            password="Senha-Segura-Painel-2026!",
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Painel Ltda",
            cnpj="77888999000155",
            email="painel@example.com",
            address="Rua do Painel, 30",
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        category = Category.objects.create(name="Painel", slug="painel")
        now = timezone.now()
        Quote.objects.create(
            institution=self.organization,
            category=category,
            created_by=self.user,
            title="Cotação prioritária",
            description="Itens para o painel.",
            quantity=10,
            unit="unidades",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=1),
            delivery_deadline=(now + timedelta(days=2)).date(),
            status=Quote.Status.OPEN,
        )

    def test_institution_has_its_own_dashboard_and_template(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:dashboard"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bidxchange/institution/dashboard.html")
        self.assertContains(response, "Cotação prioritária")
        self.assertContains(response, "/static/bidxchange/css/core.css")
        self.assertTrue(response.context["can_create_quote"])
        self.assertEqual(response.context["metrics"][0]["value"], "1")
        self.assertIn("0 propostas", response.context["priorities"][0]["meta"])
        self.assertEqual(response.context["recent_quotes"][0]["offers"], "0 propostas")


class WorkspaceSeparationTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.institution_user = user_model.objects.create_user(
            email="instituicao-rotas@example.com",
            full_name="Instituição Rotas",
            password="Senha-Instituicao-Rotas-2026!",
        )
        self.supplier_user = user_model.objects.create_user(
            email="fornecedor-rotas@example.com",
            full_name="Fornecedor Rotas",
            password="Senha-Fornecedor-Rotas-2026!",
        )
        institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Rotas Ltda",
            cnpj="12345678000801",
            email="instituicao-rotas-org@example.com",
            address="Rua da Instituição, 80",
        )
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Rotas Ltda",
            cnpj="12345678000802",
            email="fornecedor-rotas-org@example.com",
            address="Rua do Fornecedor, 81",
        )
        OrganizationMembership.objects.create(
            organization=institution,
            user=self.institution_user,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=supplier,
            user=self.supplier_user,
            role=OrganizationMembership.Role.OWNER,
        )

    def test_each_profile_uses_its_own_url_and_template_tree(self):
        self.assertTrue(reverse("institution:dashboard").startswith("/instituicao/"))
        self.assertTrue(reverse("supplier:dashboard").startswith("/fornecedor/"))

        self.client.force_login(self.institution_user)
        institution_response = self.client.get(reverse("institution:dashboard"))
        self.assertTemplateUsed(
            institution_response,
            "bidxchange/institution/dashboard.html",
        )
        self.assertContains(institution_response, "Propostas recebidas")

        self.client.force_login(self.supplier_user)
        supplier_response = self.client.get(reverse("supplier:dashboard"))
        self.assertTemplateUsed(
            supplier_response,
            "bidxchange/supplier/dashboard.html",
        )
        self.assertContains(supplier_response, "Oportunidades")
        self.assertNotContains(supplier_response, "Fornecedores</p>")

    def test_profile_cannot_open_the_other_workspace(self):
        self.client.force_login(self.institution_user)
        self.assertEqual(
            self.client.get(reverse("supplier:dashboard")).status_code,
            403,
        )

        self.client.force_login(self.supplier_user)
        self.assertEqual(
            self.client.get(reverse("institution:dashboard")).status_code,
            403,
        )

    def test_workspace_entry_redirects_to_the_active_profile(self):
        self.client.force_login(self.institution_user)
        self.assertRedirects(
            self.client.get(reverse("core:workspace-entry")),
            reverse("institution:dashboard"),
        )

        self.client.force_login(self.supplier_user)
        self.assertRedirects(
            self.client.get(reverse("core:workspace-entry")),
            reverse("supplier:dashboard"),
        )

    def test_legacy_post_login_urls_redirect_to_profile_specific_pages(self):
        self.client.force_login(self.institution_user)
        self.assertRedirects(
            self.client.get("/painel/"),
            reverse("institution:dashboard"),
        )
        self.assertRedirects(
            self.client.get("/cotacoes/"),
            reverse("institution:quote-list"),
        )

        self.client.force_login(self.supplier_user)
        self.assertRedirects(
            self.client.get("/painel/"),
            reverse("supplier:dashboard"),
        )
        self.assertRedirects(
            self.client.get("/cotacoes/"),
            reverse("supplier:quote-list"),
        )

    def test_login_redirects_to_the_workspace_matching_the_organization(self):
        institution_login = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.institution_user.email,
                "password": "Senha-Instituicao-Rotas-2026!",
            },
        )
        self.assertRedirects(institution_login, reverse("institution:dashboard"))

        self.client.logout()
        supplier_login = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.supplier_user.email,
                "password": "Senha-Fornecedor-Rotas-2026!",
            },
        )
        self.assertRedirects(supplier_login, reverse("supplier:dashboard"))
