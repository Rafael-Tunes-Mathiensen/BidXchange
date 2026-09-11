from datetime import timedelta

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase, override_settings
from django.urls import path, reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    Category,
    FavoriteSupplier,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
    SupplierCategory,
    SupplierReview,
)

urlpatterns = [path("admin/", admin.site.urls)]


@override_settings(ROOT_URLCONF=__name__)
class AdminChangelistQueryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = get_user_model().objects.create_superuser(
            email="admin@example.com", full_name="Administrador"
        )
        cls.records = {
            model: []
            for model in (
                Proposal,
                SupplierReview,
                SupplierCategory,
                FavoriteSupplier,
                PollParticipant,
                PollVote,
            )
        }
        now = timezone.now()
        category = Category.objects.create(name="Material", slug="material")
        for index in range(2):
            institution = Organization.objects.create(
                kind=Organization.Kind.INSTITUTION,
                legal_name=f"Instituição {index}",
                cnpj=f"{index + 1:014d}",
                email=f"institution{index}@example.com",
            )
            supplier = Organization.objects.create(
                kind=Organization.Kind.SUPPLIER,
                legal_name=f"Fornecedor {index}",
                cnpj=f"{index + 3:014d}",
                email=f"supplier{index}@example.com",
            )
            quote = Quote.objects.create(
                institution=institution,
                category=category,
                created_by=cls.admin_user,
                title=f"Cotação {index}",
                description="Materiais escolares",
                quantity=10,
                unit="unidade",
                opens_at=now,
                closes_at=now + timedelta(days=7),
                delivery_deadline=(now + timedelta(days=15)).date(),
            )
            proposal = Proposal.objects.create(
                quote=quote,
                supplier=supplier,
                submitted_by=cls.admin_user,
                amount="100.00",
                delivery_date=quote.delivery_deadline,
                payment_terms="À vista",
                issues_tax_document=True,
            )
            review = SupplierReview.objects.create(
                quote=quote, supplier=supplier, evaluator=cls.admin_user, rating=5
            )
            supplier_category = SupplierCategory.objects.create(
                supplier=supplier, category=category
            )
            favorite = FavoriteSupplier.objects.create(
                institution=institution,
                supplier=supplier,
                created_by=cls.admin_user,
            )
            membership = OrganizationMembership.objects.create(
                organization=institution, user=cls.admin_user
            )
            poll = InternalPoll.objects.create(
                quote=quote,
                created_by=cls.admin_user,
                title=f"Votação {index}",
                description="Escolha do fornecedor",
                closes_at=now + timedelta(days=3),
            )
            option = PollOption.objects.create(
                poll=poll, label=f"Opção {index}", proposal=proposal
            )
            participant = PollParticipant.objects.create(
                poll=poll, membership=membership
            )
            vote = PollVote.objects.create(participant=participant, option=option)
            for record in (
                proposal,
                review,
                supplier_category,
                favorite,
                participant,
                vote,
            ):
                cls.records[type(record)].append(record)

    def test_changelists_render_related_labels_without_queries_per_row(self):
        for model, records in self.records.items():
            with self.subTest(model=model.__name__):
                request = RequestFactory().get(
                    reverse(f"admin:bidxchange_{model._meta.model_name}_changelist")
                )
                request.user = self.admin_user

                # Duas contagens do admin e uma consulta para todas as linhas,
                # incluindo os rótulos aninhados e as caixas de seleção das ações.
                with self.assertNumQueries(3):
                    response = admin.site.get_model_admin(model).changelist_view(
                        request
                    )
                    response.render()

                self.assertEqual(response.context_data["cl"].result_count, 2)
                for record in records:
                    self.assertContains(response, str(record))
