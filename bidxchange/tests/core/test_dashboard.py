from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Category, Quote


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

    def test_dashboard_namespace_is_preserved_inside_core(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("dashboard:index"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bidxchange/core/dashboard.html")
        self.assertContains(response, "Cotação prioritária")
        self.assertContains(response, "/static/css/core.css")
        self.assertTrue(response.context["can_create_quote"])
        self.assertEqual(response.context["metrics"][0]["value"], "1")
