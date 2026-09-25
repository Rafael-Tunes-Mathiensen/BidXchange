"""Paginação e isolamento das listas do espaço de trabalho."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Category, Notification, Proposal, Quote


class WorkspacePaginationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(email="pagina@example.com")
        cls.other = get_user_model().objects.create_user(
            email="outra-pagina@example.com"
        )
        cls.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Paginação",
            cnpj="12345678000151",
            email="instituicao-pagina@example.com",
            address="Rua das Listas, 1",
        )
        cls.other_institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra Instituição Paginação",
            cnpj="12345678000152",
            email="outra-instituicao-pagina@example.com",
            address="Rua das Listas, 2",
        )
        cls.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Paginação",
            cnpj="12345678000153",
            email="fornecedor-pagina@example.com",
            address="Rua das Listas, 3",
        )
        OrganizationMembership.objects.create(
            organization=cls.institution,
            user=cls.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        OrganizationMembership.objects.create(
            organization=cls.other_institution,
            user=cls.other,
            role=OrganizationMembership.Role.OWNER,
        )
        cls.category = Category.objects.create(name="Paginação", slug="paginacao")

    def setUp(self):
        self.client.force_login(self.owner)

    def make_quote(self, number, *, institution=None, status=Quote.Status.OPEN):
        now = timezone.now()
        return Quote.objects.create(
            institution=institution or self.institution,
            category=self.category,
            created_by=self.owner,
            title=f"Cotação {number:03d}",
            description="Cotação para validar a lista.",
            quantity=1,
            unit="unidade",
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=status,
        )

    def make_proposal(self, quote, number):
        return Proposal.objects.create(
            quote=quote,
            supplier=self.supplier,
            submitted_by=self.owner,
            amount=1000 + number,
            delivery_date=quote.delivery_deadline,
            payment_terms="30 dias",
            issues_tax_document=True,
        )

    def make_notification(self, number, *, recipient=None, organization=None):
        return Notification.objects.create(
            recipient=recipient,
            organization=organization,
            title=f"Aviso {number:03d}",
            description="Atualização da lista.",
            kind="quote.updated",
        )

    def test_empty_lists_and_invalid_page_parameters(self):
        for name, key in (
            ("quote-list", "rows"),
            ("proposal-list", "rows"),
            ("notifications", "notifications"),
        ):
            url = reverse(f"institution:{name}")
            for page in (None, "abc", "-1", "999"):
                with self.subTest(name=name, page=page):
                    response = self.client.get(url, {"page": page} if page else {})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(len(response.context[key]), 0)
                    self.assertEqual(response.context["page_obj"].number, 1)

    def test_25_and_26_quotes_are_split_before_rows_are_built(self):
        url = reverse("institution:quote-list")
        for number in range(25):
            self.make_quote(number)
        first = self.client.get(url)
        self.assertEqual(len(first.context["rows"]), 25)
        self.assertEqual(first.context["page_obj"].paginator.num_pages, 1)

        self.make_quote(25)
        self.make_quote(99, institution=self.other_institution)
        first = self.client.get(url, {"source": "test"})
        second = self.client.get(url, {"source": "test", "page": "2"})
        self.assertEqual(len(first.context["rows"]), 25)
        self.assertEqual(len(second.context["rows"]), 1)
        self.assertEqual(first.context["page_obj"].paginator.count, 26)
        self.assertContains(first, "?source=test&amp;page=2")
        self.assertNotContains(first, "Cotação 099")
        self.assertNotContains(second, "Cotação 099")
        self.assertEqual(
            self.client.get(url, {"page": "invalid"}).context["page_obj"].number, 1
        )
        self.assertEqual(
            self.client.get(url, {"page": "999"}).context["page_obj"].number, 2
        )

    def test_many_proposals_keep_permissions_and_stable_pages(self):
        url = reverse("institution:proposal-list")
        for number in range(53):
            self.make_proposal(self.make_quote(number), number)
        self.make_proposal(self.make_quote(99, institution=self.other_institution), 99)
        pages = [self.client.get(url, {"page": page}) for page in (1, 2, 3)]
        self.assertEqual(
            [len(response.context["rows"]) for response in pages], [25, 25, 3]
        )
        self.assertEqual(pages[0].context["page_obj"].paginator.count, 53)
        self.assertEqual(
            len({row["url"] for response in pages for row in response.context["rows"]}),
            53,
        )
        self.assertNotContains(pages[2], "Cotação 099")

    def test_many_notifications_include_only_personal_and_active_organization(self):
        url = reverse("institution:notifications")
        for number in range(26):
            notification = self.make_notification(number, organization=self.institution)
            if number == 0:
                notification.read_at = timezone.now()
                notification.save(update_fields=["read_at"])
        self.make_notification(90, recipient=self.owner)
        self.make_notification(99, organization=self.other_institution)
        self.make_notification(98, recipient=self.other)
        first = self.client.get(url)
        second = self.client.get(url, {"page": "2"})
        self.assertEqual(len(first.context["notifications"]), 25)
        self.assertEqual(len(second.context["notifications"]), 2)
        self.assertEqual(first.context["page_obj"].paginator.count, 27)
        self.assertEqual(first.context["page_unread_count"], 25)
        self.assertEqual(second.context["page_unread_count"], 1)
        self.assertEqual(second.context["unread_count"], 26)
        self.assertContains(second, "Nesta página")
        self.assertContains(second, 'aria-label="Filtrar notificações nesta página"')
        self.assertContains(
            second, 'Todas <span class="badge status-badge--neutral">2</span>'
        )
        self.assertContains(
            second, 'Não lidas <span class="badge status-badge--neutral">1</span>'
        )
        self.assertNotContains(first, "Aviso 099")
        self.assertNotContains(second, "Aviso 099")
        self.assertNotContains(first, "Aviso 098")
        self.assertNotContains(second, "Aviso 098")
