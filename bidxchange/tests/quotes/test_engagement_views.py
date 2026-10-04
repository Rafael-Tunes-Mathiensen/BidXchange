from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    AuditEvent,
    Category,
    FavoriteSupplier,
    InternalPoll,
    PollParticipant,
    Quote,
)


class VotesViewTests(TestCase):
    def setUp(self):
        now = timezone.now()
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="institution-votes@example.com",
            full_name="Institution Votes",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Votos",
            cnpj="12345678000301",
            email="institution-votes-org@example.com",
            address="Rua da Instituição, 3",
        )
        membership = OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        category = Category.objects.create(
            name="Categoria Votos",
            slug="categoria-votos",
        )
        quote = Quote.objects.create(
            institution=self.institution,
            category=category,
            created_by=self.user,
            title="Cotação para votação",
            description="Descrição da cotação para votação.",
            quantity=1,
            unit="unidade",
            opens_at=now - timedelta(hours=1),
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.OPEN,
        )
        self.poll = InternalPoll.objects.create(
            quote=quote,
            created_by=self.user,
            title="Escolha final",
            description="Votação interna para decidir o fornecedor.",
            closes_at=now + timedelta(hours=4),
            status=InternalPoll.Status.OPEN,
        )
        PollParticipant.objects.create(poll=self.poll, membership=membership)

    def test_votes_view_renders_poll_rows_with_expected_cells(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:votes"))

        self.assertEqual(response.status_code, 200)
        expected_cells = (
            self.poll.quote.title,
            self.poll.title,
            "1",
            timezone.localtime(self.poll.closes_at).strftime("%d/%m/%Y %H:%M"),
        )
        self.assertEqual(response.context["rows"][0]["cells"], expected_cells)


class FavoriteRemoveViewTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="institution-favorites@example.com",
            full_name="Institution Favorites",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Favoritos",
            cnpj="12345678000401",
            email="institution-favorites-org@example.com",
            address="Rua da Instituição, 4",
        )
        OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Favorito",
            cnpj="12345678000402",
            email="supplier-favorite@example.com",
            address="Rua do Fornecedor, 4",
        )
        self.favorite = FavoriteSupplier.objects.create(
            institution=self.institution,
            supplier=self.supplier,
            created_by=self.user,
        )
        self.url = reverse(
            "institution:favorite-remove", kwargs={"supplier_id": self.supplier.pk}
        )

    def test_favorites_list_offers_remove_action_for_each_row(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("institution:favorites"))

        self.assertEqual(response.context["rows"][0]["action"]["url"], self.url)
        self.assertContains(response, f'action="{self.url}"')
        self.assertContains(response, "Remover Fornecedor Favorito dos favoritos")

    def test_remove_deletes_favorite_and_records_audit(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, reverse("institution:favorites"))
        self.assertFalse(FavoriteSupplier.objects.exists())
        self.assertContains(response, "Fornecedor removido dos favoritos.")
        self.assertTrue(
            AuditEvent.objects.filter(
                action="supplier.favorite_removed",
                target_id=str(self.supplier.pk),
            ).exists()
        )

    def test_remove_is_idempotent_and_never_recreates_favorite(self):
        self.client.force_login(self.user)
        self.client.post(self.url)

        response = self.client.post(self.url, follow=True)

        self.assertFalse(FavoriteSupplier.objects.exists())
        self.assertContains(response, "já não estava nos favoritos")
        self.assertEqual(
            AuditEvent.objects.filter(action="supplier.favorite_removed").count(), 1
        )

    def test_remove_works_for_suppliers_that_became_inactive(self):
        Organization.objects.filter(pk=self.supplier.pk).update(is_active=False)
        self.client.force_login(self.user)

        self.client.post(self.url)

        self.assertFalse(FavoriteSupplier.objects.exists())

    def test_remove_does_not_touch_other_institutions_favorites(self):
        other = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Outra Instituição",
            cnpj="12345678000403",
            email="other-institution@example.com",
            address="Rua Outra, 5",
        )
        other_user = get_user_model().objects.create_user(
            email="other-institution-user@example.com", full_name="Outro Usuário"
        )
        OrganizationMembership.objects.create(
            organization=other,
            user=other_user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(other_user)

        self.client.post(self.url)

        self.assertTrue(FavoriteSupplier.objects.filter(pk=self.favorite.pk).exists())

    def test_remove_rejects_get_anonymous_and_supplier_accounts(self):
        self.assertEqual(self.client.post(self.url).status_code, 302)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.url).status_code, 405)
        supplier_user = get_user_model().objects.create_user(
            email="supplier-user@example.com", full_name="Fornecedor Usuário"
        )
        OrganizationMembership.objects.create(
            organization=self.supplier,
            user=supplier_user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(supplier_user)

        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.assertTrue(FavoriteSupplier.objects.filter(pk=self.favorite.pk).exists())

    def test_remove_ignores_external_next_url(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {"next": "https://evil.example/"})

        self.assertRedirects(
            response, reverse("institution:favorites"), fetch_redirect_response=False
        )
