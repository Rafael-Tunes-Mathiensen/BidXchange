from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    Category,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
)
from bidxchange.services.quotes import create_poll


class PollOptionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="poll-owner@example.com",
            full_name="Responsável pela votação",
            password="Senha-Segura-2026!",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição da votação",
            cnpj="11222333000181",
            email="institution-poll@example.com",
            phone="+5511999999999",
            address="Rua da Instituição, 1",
        )
        self.membership = OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.category = Category.objects.create(
            name="Categoria da votação",
            slug="categoria-da-votacao",
        )
        now = timezone.now()
        self.quote = Quote.objects.create(
            institution=self.institution,
            category=self.category,
            created_by=self.user,
            title="Cotação para votação",
            description="Duas propostas de fornecedores homônimos.",
            quantity=Decimal("1.000"),
            unit="unidade",
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.OPEN,
        )
        self.first_supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Homônimo Ltda.",
            cnpj="22334455000192",
            email="homonym-one@example.com",
            phone="+5511988880001",
            address="Rua do Fornecedor, 1",
        )
        self.second_supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Homônimo Ltda.",
            cnpj="33445566000103",
            email="homonym-two@example.com",
            phone="+5511988880002",
            address="Rua do Fornecedor, 2",
        )
        self.first_proposal = self.create_proposal(self.first_supplier, "100.00")
        self.second_proposal = self.create_proposal(self.second_supplier, "120.00")

    def create_proposal(self, supplier, amount):
        return Proposal.objects.create(
            quote=self.quote,
            supplier=supplier,
            submitted_by=self.user,
            amount=amount,
            delivery_date=self.quote.delivery_deadline,
            payment_terms="30 dias",
            issues_tax_document=True,
        )

    def create_poll(self):
        return create_poll(
            validated_data={
                "title": "Escolha do fornecedor",
                "description": "Votação com propostas distintas.",
                "closes_at": timezone.now() + timedelta(days=1),
            },
            quote=self.quote,
            participants=[self.membership],
            actor=self.user,
        )

    def test_new_poll_suggests_the_selected_quote_title(self):
        self.client.force_login(self.user)
        other_quote = Quote.objects.get(pk=self.quote.pk)
        other_quote.pk = None
        other_quote.title = "Outra cotação: notebooks e acessórios"
        other_quote.save()
        Proposal.objects.create(
            quote=other_quote,
            supplier=self.first_supplier,
            submitted_by=self.user,
            amount="100.00",
            delivery_date=other_quote.delivery_deadline,
            payment_terms="30 dias",
            issues_tax_document=True,
        )

        for quote in (self.quote, other_quote):
            with self.subTest(quote=quote.title):
                response = self.client.get(
                    reverse("institution:poll-create", kwargs={"quote_id": quote.pk})
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.context["poll_form"]["title"].value(), quote.title
                )
                self.assertContains(response, f'value="{quote.title}"')
        self.assertFalse(InternalPoll.objects.exists())

    def test_poll_saves_edited_title_without_changing_quote(self):
        self.client.force_login(self.user)
        original_title = self.quote.title
        response = self.client.post(
            reverse("institution:poll-create", kwargs={"quote_id": self.quote.pk}),
            {
                "title": "Análise técnica das propostas",
                "description": "Decisão da equipe.",
                "closes_at": (timezone.localtime() + timedelta(days=1)).strftime(
                    "%Y-%m-%dT%H:%M"
                ),
                "participants": [str(self.membership.pk)],
            },
        )

        poll = InternalPoll.objects.get(quote=self.quote)
        self.assertRedirects(
            response,
            reverse("institution:poll-detail", kwargs={"poll_id": poll.pk}),
        )
        self.assertEqual(poll.title, "Análise técnica das propostas")
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.title, original_title)

    def test_invalid_poll_preserves_submitted_title_including_blank(self):
        self.client.force_login(self.user)
        for title in ("Título editado pelo usuário", ""):
            with self.subTest(title=title):
                response = self.client.post(
                    reverse(
                        "institution:poll-create", kwargs={"quote_id": self.quote.pk}
                    ),
                    {
                        "title": title,
                        "closes_at": "2020-01-01T10:00",
                        "participants": [str(self.membership.pk)],
                    },
                )

                self.assertEqual(response.status_code, 200)
                form = response.context["poll_form"]
                self.assertEqual(form["title"].value(), title)
                self.assertIn("closes_at", form.errors)
                if not title:
                    self.assertIn("title", form.errors)
        self.assertFalse(InternalPoll.objects.exists())

    def test_homonymous_suppliers_create_distinct_poll_options(self):
        poll = self.create_poll()

        options = list(poll.options.order_by("proposal_id"))

        self.assertEqual(len(options), 2)
        self.assertEqual(
            {option.proposal_id for option in options},
            {self.first_proposal.pk, self.second_proposal.pk},
        )
        self.assertEqual(
            {option.label for option in options},
            {
                "Fornecedor Homônimo Ltda. · CNPJ 22334455000192",
                "Fornecedor Homônimo Ltda. · CNPJ 33445566000103",
            },
        )

    def test_linked_proposal_cannot_be_added_twice(self):
        poll = self.create_poll()

        with self.assertRaises(IntegrityError), transaction.atomic():
            PollOption.objects.create(
                poll=poll,
                proposal=self.first_proposal,
                label="Outra apresentação da mesma proposta",
            )

    def test_free_options_remain_unique_by_label(self):
        poll = self.create_poll()
        PollOption.objects.create(poll=poll, label="Análise complementar")

        with self.assertRaises(IntegrityError), transaction.atomic():
            PollOption.objects.create(poll=poll, label="Análise complementar")


class PollOptionConstraintMigrationTests(TransactionTestCase):
    migrate_from = [("bidxchange", "0005_alter_pollparticipant_membership")]

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        self.latest_migrations = executor.loader.graph.leaf_nodes()
        executor.migrate(self.migrate_from)
        # Campos adicionados depois de 0005 ainda não existem no banco.
        self.historical_apps = executor.loader.project_state(self.migrate_from).apps

    def tearDown(self):
        MigrationExecutor(connection).migrate(self.latest_migrations)
        super().tearDown()

    def test_existing_linked_options_and_votes_are_preserved(self):
        user = get_user_model().objects.create_user(
            email="poll-migration-owner@example.com",
            full_name="Responsável pela migration",
            password="Senha-Segura-2026!",
        )
        institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição da migration",
            cnpj="44556677000114",
            email="institution-migration@example.com",
            phone="+5511977770001",
            address="Rua da Instituição, 2",
        )
        membership = OrganizationMembership.objects.create(
            organization=institution,
            user=user,
            role=OrganizationMembership.Role.OWNER,
        )
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor legado",
            cnpj="55667788000125",
            email="supplier-migration@example.com",
            phone="+5511977770002",
            address="Rua do Fornecedor, 3",
        )
        category = self.historical_apps.get_model(
            "bidxchange", "Category"
        ).objects.create(
            name="Categoria da migration",
            slug="categoria-da-migration",
        )
        now = timezone.now()
        HistoricalQuote = self.historical_apps.get_model("bidxchange", "Quote")
        quote = HistoricalQuote.objects.create(
            institution_id=institution.pk,
            category_id=category.pk,
            created_by_id=user.pk,
            title="Cotação legada",
            description="Dados já existentes antes da migration.",
            quantity=Decimal("1.000"),
            unit="unidade",
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.OPEN,
        )
        proposal = Proposal.objects.create(
            quote_id=quote.pk,
            supplier=supplier,
            submitted_by=user,
            amount="100.00",
            delivery_date=quote.delivery_deadline,
            payment_terms="30 dias",
            issues_tax_document=True,
        )
        poll = InternalPoll.objects.create(
            quote_id=quote.pk,
            created_by=user,
            title="Votação legada",
            description="Preservação de votos.",
            closes_at=now + timedelta(days=1),
            status=InternalPoll.Status.OPEN,
        )
        participant = PollParticipant.objects.create(poll=poll, membership=membership)
        original_option = PollOption.objects.create(
            poll=poll,
            proposal=proposal,
            label="Fornecedor legado",
        )
        duplicate_option = PollOption.objects.create(
            poll=poll,
            proposal=proposal,
            label="Fornecedor legado alternativo",
        )
        vote = PollVote.objects.create(participant=participant, option=duplicate_option)

        MigrationExecutor(connection).migrate(self.latest_migrations)

        original_option.refresh_from_db()
        vote.refresh_from_db()
        self.assertEqual(
            PollOption.objects.filter(poll=poll, proposal=proposal).count(),
            1,
        )
        self.assertEqual(vote.option_id, original_option.pk)
        self.assertEqual(
            original_option.label,
            "Fornecedor legado · CNPJ 55667788000125",
        )
