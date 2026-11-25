"""Invariantes relacionais e constraints executadas pelo banco de dados."""

from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from bidxchange.models import (
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
    SupplierReview,
)
from bidxchange.tests.requirements_fixtures import RequirementScenarioMixin


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DomainIntegrityTests(RequirementScenarioMixin, TestCase):
    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(self.institution, "Cotação de integridade")
        self.proposal = self.make_proposal(
            self.quote, self.supplier, self.supplier_user
        )

    def assert_invalid_field(self, instance, field, message):
        with self.assertRaises(ValidationError) as caught:
            instance.full_clean()
        self.assertEqual(caught.exception.message_dict[field], [message])

    def make_poll(self, quote=None):
        return InternalPoll.objects.create(
            quote=quote or self.quote,
            created_by=self.owner,
            title="Votação de integridade",
            description="Escolha interna da equipe.",
            closes_at=self.quote.closes_at,
            status=InternalPoll.Status.OPEN,
        )

    def test_valid_relationships_pass_full_clean(self):
        self.quote.winning_proposal = self.proposal
        self.quote.full_clean()
        self.proposal.full_clean()
        poll = self.make_poll()
        participant = PollParticipant.objects.create(
            poll=poll, membership=self.institution.memberships.get(user=self.owner)
        )
        option = PollOption.objects.create(
            poll=poll, proposal=self.proposal, label="Proposta da cotação"
        )
        participant.full_clean()
        option.full_clean()
        PollVote(participant=participant, option=option).full_clean()

    def test_quote_rejects_supplier_as_institution(self):
        self.quote.institution = self.supplier

        self.assert_invalid_field(
            self.quote, "institution", "A organização deve ser uma instituição."
        )

    def test_quote_rejects_winner_from_another_quote(self):
        other_quote = self.make_quote(self.other_institution, "Cotação de terceiros")
        self.quote.winning_proposal = self.make_proposal(
            other_quote, self.supplier, self.supplier_user
        )

        self.assert_invalid_field(
            self.quote, "winning_proposal", "A proposta deve pertencer à cotação."
        )

    def test_proposal_rejects_institution_as_supplier(self):
        self.proposal.supplier = self.institution

        self.assert_invalid_field(
            self.proposal, "supplier", "A organização deve ser fornecedora."
        )

    def test_supersedes_must_belong_to_the_same_quote(self):
        other_quote = self.make_quote(self.institution, "Outra cotação")
        self.proposal.supersedes = self.make_proposal(
            other_quote,
            self.supplier,
            self.supplier_user,
            status=Proposal.Status.SUPERSEDED,
        )

        self.assert_invalid_field(
            self.proposal,
            "supersedes",
            "A proposta anterior deve ser da mesma cotação.",
        )

    def test_supersedes_must_belong_to_the_same_supplier(self):
        self.proposal.supersedes = self.make_proposal(
            self.quote,
            self.other_supplier,
            self.other_supplier_user,
            status=Proposal.Status.SUPERSEDED,
        )

        self.assert_invalid_field(
            self.proposal,
            "supersedes",
            "A proposta anterior deve ser do mesmo fornecedor.",
        )

    def test_poll_participant_must_belong_to_the_quote_institution(self):
        foreign_membership = self.member(self.other_institution, self.owner, "OWNER")
        participant = PollParticipant(
            poll=self.make_poll(), membership=foreign_membership
        )

        self.assert_invalid_field(
            participant,
            "membership",
            "O membro deve pertencer à instituição da cotação.",
        )

    def test_vote_option_must_belong_to_the_participant_poll(self):
        participant = PollParticipant.objects.create(
            poll=self.make_poll(),
            membership=self.institution.memberships.get(user=self.owner),
        )
        foreign_option = PollOption.objects.create(
            poll=self.make_poll(), label="Opção de outra votação"
        )

        self.assert_invalid_field(
            PollVote(participant=participant, option=foreign_option),
            "option",
            "A opção deve pertencer à votação do participante.",
        )

    def test_poll_option_proposal_must_belong_to_the_poll_quote(self):
        other_quote = self.make_quote(self.institution, "Cotação sem votação")
        foreign_proposal = self.make_proposal(
            other_quote, self.supplier, self.supplier_user
        )

        self.assert_invalid_field(
            PollOption(
                poll=self.make_poll(),
                proposal=foreign_proposal,
                label="Proposta alheia",
            ),
            "proposal",
            "A proposta deve pertencer à cotação da votação.",
        )

    def test_database_rejects_nonpositive_quote_quantity_without_full_clean(self):
        for quantity in (Decimal("0"), Decimal("-0.001")):
            with self.subTest(quantity=quantity):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Quote.objects.filter(pk=self.quote.pk).update(quantity=quantity)

                self.quote.refresh_from_db()
                self.assertEqual(self.quote.quantity, Decimal("10"))

        Quote.objects.filter(pk=self.quote.pk).update(quantity=Decimal("0.001"))
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.quantity, Decimal("0.001"))

    def test_database_requires_close_after_open_without_full_clean(self):
        original_closes_at = self.quote.closes_at
        for closes_at in (
            self.quote.opens_at,
            self.quote.opens_at - timedelta(seconds=1),
        ):
            with self.subTest(closes_at=closes_at):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Quote.objects.filter(pk=self.quote.pk).update(closes_at=closes_at)

                self.quote.refresh_from_db()
                self.assertEqual(self.quote.closes_at, original_closes_at)

    def test_database_rejects_nonpositive_proposal_amount_without_full_clean(self):
        for amount in (Decimal("0.00"), Decimal("-0.01")):
            with self.subTest(amount=amount):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    Proposal.objects.filter(pk=self.proposal.pk).update(amount=amount)

                self.proposal.refresh_from_db()
                self.assertEqual(self.proposal.amount, Decimal("100.00"))

        Proposal.objects.filter(pk=self.proposal.pk).update(amount=Decimal("0.01"))
        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.amount, Decimal("0.01"))

    def test_database_enforces_rating_range_without_full_clean(self):
        review = SupplierReview.objects.create(
            quote=self.quote, supplier=self.supplier, evaluator=self.owner, rating=3
        )
        for rating in (0, 6):
            with self.subTest(rating=rating):
                with self.assertRaises(IntegrityError), transaction.atomic():
                    SupplierReview.objects.filter(pk=review.pk).update(rating=rating)

                review.refresh_from_db()
                self.assertEqual(review.rating, 3)

        for rating in (1, 5):
            with self.subTest(valid_rating=rating):
                SupplierReview.objects.filter(pk=review.pk).update(rating=rating)
                review.refresh_from_db()
                self.assertEqual(review.rating, rating)
