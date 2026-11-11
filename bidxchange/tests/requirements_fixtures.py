"""Dados compartilhados pelos testes de cobertura de requisitos."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import Category, Proposal, Quote

PASSWORD = "Strong-Local-Password-2026!"


class RequirementScenarioMixin:
    """Monta instituição, fornecedores e cotações em estados variados."""

    def make_user(self, email):
        return get_user_model().objects.create_user(
            email=email, full_name=email.split("@")[0], password=PASSWORD
        )

    def make_org(self, kind, name, cnpj, *, is_active=True):
        return Organization.objects.create(
            kind=kind,
            legal_name=name,
            cnpj=cnpj,
            email=f"{cnpj}@example.com",
            address="Rua Teste, 1",
            is_active=is_active,
        )

    def member(self, organization, user, role):
        return OrganizationMembership.objects.create(
            organization=organization, user=user, role=role
        )

    def make_quote(self, institution, title, *, status=Quote.Status.OPEN, closes_in=3):
        now = timezone.now()
        return Quote.objects.create(
            institution=institution,
            category=self.category,
            created_by=self.owner,
            title=title,
            description="Itens para teste de requisito.",
            quantity=Decimal("10"),
            unit="unidades",
            urgency=Quote.Urgency.NORMAL,
            opens_at=now - timedelta(days=1),
            closes_at=now + timedelta(days=closes_in),
            delivery_deadline=(now + timedelta(days=closes_in + 7)).date(),
            status=status,
        )

    def make_proposal(self, quote, supplier, user, amount="100.00", status=None):
        return Proposal.objects.create(
            quote=quote,
            supplier=supplier,
            submitted_by=user,
            amount=Decimal(amount),
            delivery_date=quote.delivery_deadline,
            payment_terms="30 dias",
            brand="Marca",
            notes="",
            issues_tax_document=True,
            status=status or Proposal.Status.ACTIVE,
        )

    def build_scenario(self):
        self.category = Category.objects.create(
            name="Categoria RF", slug="categoria-rf"
        )
        self.owner = self.make_user("owner-rf@example.com")
        self.requester = self.make_user("requester-rf@example.com")
        self.approver = self.make_user("approver-rf@example.com")
        self.plain_member = self.make_user("member-rf@example.com")
        self.supplier_user = self.make_user("supplier-rf@example.com")
        self.other_supplier_user = self.make_user("supplier-two-rf@example.com")

        self.institution = self.make_org(
            Organization.Kind.INSTITUTION, "Instituição RF", "11222333000181"
        )
        self.other_institution = self.make_org(
            Organization.Kind.INSTITUTION, "Outra Instituição RF", "12034196000131"
        )
        self.supplier = self.make_org(
            Organization.Kind.SUPPLIER, "Fornecedor RF", "45985433000106"
        )
        self.other_supplier = self.make_org(
            Organization.Kind.SUPPLIER, "Segundo Fornecedor RF", "19131243000197"
        )
        Role = OrganizationMembership.Role
        self.member(self.institution, self.owner, Role.OWNER)
        self.member(self.institution, self.requester, Role.REQUESTER)
        self.member(self.institution, self.approver, Role.APPROVER)
        self.member(self.institution, self.plain_member, Role.MEMBER)
        self.member(self.supplier, self.supplier_user, Role.OWNER)
        self.member(self.other_supplier, self.other_supplier_user, Role.OWNER)
