from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.accounts.models import Organization
from apps.proposals.models import Proposal
from apps.quotes.models import Category, Quote


class ProposalConstraintsTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="supplier-user@example.com", full_name="Supplier User"
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituicao Teste",
            cnpj="12345678000191",
            email="institution@example.com",
            address="Rua da Instituicao, 1",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Teste",
            cnpj="12345678000192",
            email="supplier@example.com",
            address="Rua do Fornecedor, 2",
        )
        self.category = Category.objects.create(name="Material", slug="material")
        now = timezone.now()
        self.quote = Quote.objects.create(
            institution=self.institution,
            category=self.category,
            created_by=self.user,
            title="Material escolar",
            description="Itens para laboratorio",
            quantity=10,
            unit="unidade",
            opens_at=now,
            closes_at=now + timedelta(days=7),
            delivery_deadline=(now + timedelta(days=15)).date(),
            status=Quote.Status.OPEN,
        )

    def proposal_data(self):
        return {
            "quote": self.quote,
            "supplier": self.supplier,
            "submitted_by": self.user,
            "amount": "100.00",
            "delivery_date": self.quote.delivery_deadline,
            "payment_terms": "A vista",
            "issues_tax_document": True,
        }

    def test_only_one_active_proposal_per_supplier_and_quote(self):
        Proposal.objects.create(**self.proposal_data())

        with self.assertRaises(IntegrityError), transaction.atomic():
            Proposal.objects.create(**self.proposal_data())
