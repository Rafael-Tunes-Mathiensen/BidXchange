from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Category, InternalPoll, PollParticipant, Quote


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
