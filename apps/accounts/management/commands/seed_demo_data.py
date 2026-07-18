"""Carregue um conjunto idempotente de dados demonstrativos."""

from __future__ import annotations

import os
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Organization, OrganizationMembership
from apps.chat.models import Conversation, Message
from apps.core.models import Notification
from apps.proposals.models import Proposal, SupplierReview
from apps.quotes.models import (
    Category,
    FavoriteSupplier,
    Quote,
    SupplierCategory,
)

DEFAULT_DEMO_PASSWORD = "BidXchange-Demo-2026!"


class Command(BaseCommand):
    help = "Cria dados demonstrativos realistas sem duplicar registros existentes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            help=(
                "Senha das novas contas demonstrativas. Por seguranca, prefira a "
                "variavel BIDXCHANGE_DEMO_PASSWORD."
            ),
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = (
            options["password"]
            or os.getenv("BIDXCHANGE_DEMO_PASSWORD")
            or DEFAULT_DEMO_PASSWORD
        )
        self.created = 0
        self.reused = 0

        institution = self._organization(
            cnpj="42735082000109",
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituto Educacional Horizonte Ltda.",
            trade_name="Colégio Horizonte",
            email="compras@colegio-horizonte.demo",
            phone="(11) 4002-8922",
            address="Avenida das Acácias, 850 - São Paulo/SP",
            is_verified=True,
        )
        tech_supplier = self._organization(
            cnpj="19586427000160",
            kind=Organization.Kind.SUPPLIER,
            legal_name="Nexa Tecnologia Corporativa Ltda.",
            trade_name="Nexa Tecnologia",
            email="vendas@nexa-tecnologia.demo",
            phone="(11) 3090-4455",
            address="Rua da Inovação, 240 - Barueri/SP",
            is_verified=True,
        )
        furniture_supplier = self._organization(
            cnpj="63894175000122",
            kind=Organization.Kind.SUPPLIER,
            legal_name="Ambiente Escolar Móveis Ltda.",
            trade_name="Ambiente Escolar",
            email="comercial@ambiente-escolar.demo",
            phone="(19) 3512-7800",
            address="Rodovia dos Bandeirantes, km 72 - Campinas/SP",
            is_verified=True,
        )

        institution_owner = self._user(
            "ana.souza@colegio-horizonte.demo",
            "Ana Souza",
            get_user_model().AccountType.INSTITUTION,
            password,
        )
        institution_approver = self._user(
            "marcos.lima@colegio-horizonte.demo",
            "Marcos Lima",
            get_user_model().AccountType.INSTITUTION,
            password,
        )
        tech_owner = self._user(
            "carla.mendes@nexa-tecnologia.demo",
            "Carla Mendes",
            get_user_model().AccountType.SUPPLIER,
            password,
        )
        furniture_owner = self._user(
            "lucas.rocha@ambiente-escolar.demo",
            "Lucas Rocha",
            get_user_model().AccountType.SUPPLIER,
            password,
        )

        self._membership(
            institution, institution_owner, OrganizationMembership.Role.OWNER
        )
        self._membership(
            institution, institution_approver, OrganizationMembership.Role.APPROVER
        )
        self._membership(tech_supplier, tech_owner, OrganizationMembership.Role.OWNER)
        self._membership(
            furniture_supplier, furniture_owner, OrganizationMembership.Role.OWNER
        )

        technology = self._category("Tecnologia", "tecnologia")
        furniture = self._category("Mobiliário escolar", "mobiliario-escolar")
        self._supplier_category(tech_supplier, technology)
        self._supplier_category(furniture_supplier, furniture)

        now = timezone.now()
        open_quote = self._quote(
            institution=institution,
            category=technology,
            created_by=institution_owner,
            title="Notebooks para laboratório de informática [DEMO]",
            description=(
                "Aquisição de notebooks para aulas de programação, com 16 GB de "
                "memória, SSD de 512 GB e garantia mínima de 24 meses."
            ),
            quantity=Decimal("30"),
            unit="unidades",
            urgency=Quote.Urgency.NORMAL,
            opens_at=now - timedelta(days=2),
            closes_at=now + timedelta(days=8),
            delivery_deadline=(now + timedelta(days=30)).date(),
            status=Quote.Status.OPEN,
        )
        self._proposal(
            quote=open_quote,
            supplier=tech_supplier,
            submitted_by=tech_owner,
            amount=Decimal("118500.00"),
            delivery_date=(now + timedelta(days=22)).date(),
            payment_terms="30 dias após a entrega",
            brand="Dell",
            notes="Inclui configuração inicial e garantia on-site.",
            issues_tax_document=True,
            status=Proposal.Status.ACTIVE,
        )

        closed_quote = self._quote(
            institution=institution,
            category=furniture,
            created_by=institution_owner,
            title="Cadeiras ergonômicas para salas administrativas [DEMO]",
            description=(
                "Fornecimento de cadeiras ergonômicas com regulagem de altura, "
                "apoio lombar e cinco anos de garantia."
            ),
            quantity=Decimal("24"),
            unit="unidades",
            urgency=Quote.Urgency.NORMAL,
            opens_at=now - timedelta(days=25),
            closes_at=now - timedelta(days=15),
            delivery_deadline=(now + timedelta(days=7)).date(),
            status=Quote.Status.CLOSED_WITH_WINNER,
            closed_at=now - timedelta(days=14),
        )
        selected_proposal = self._proposal(
            quote=closed_quote,
            supplier=furniture_supplier,
            submitted_by=furniture_owner,
            amount=Decimal("28740.00"),
            delivery_date=(now + timedelta(days=7)).date(),
            payment_terms="40% na aprovação e 60% na entrega",
            brand="FlexForm",
            notes="Montagem e frete inclusos.",
            issues_tax_document=True,
            status=Proposal.Status.SELECTED,
        )
        if closed_quote.winning_proposal_id != selected_proposal.pk:
            closed_quote.winning_proposal = selected_proposal
            closed_quote.save(update_fields=["winning_proposal", "updated_at"])

        self._favorite(institution, furniture_supplier, institution_owner)
        self._review(
            closed_quote,
            furniture_supplier,
            institution_owner,
            5,
            "Entrega bem organizada e ótimo atendimento comercial.",
        )
        conversation = self._conversation(selected_proposal, institution_owner)
        self._message(
            conversation,
            institution_owner,
            "Olá! A proposta foi aprovada. Podemos confirmar a data da entrega?",
        )
        self._message(
            conversation,
            furniture_owner,
            "Olá, Ana! Sim, a entrega está confirmada para a próxima semana.",
        )
        self._notification(
            institution_owner,
            institution,
            "Proposta recebida",
            "A cotação de notebooks recebeu uma proposta da Nexa Tecnologia.",
            "PROPOSAL_RECEIVED",
        )
        self._notification(
            institution_approver,
            institution,
            "Compra concluída",
            "A aquisição das cadeiras administrativas foi concluída.",
            "QUOTE_CLOSED",
        )

        self.stdout.write(
            self.style.SUCCESS(
                "Dados de demonstração prontos: "
                f"{self.created} registro(s) criado(s), "
                f"{self.reused} já existente(s)."
            )
        )
        self.stdout.write("Contas disponíveis:")
        for email in (
            institution_owner.email,
            institution_approver.email,
            tech_owner.email,
            furniture_owner.email,
        ):
            self.stdout.write(f"  - {email}")
        self.stdout.write(
            "Senha das novas contas: definida por BIDXCHANGE_DEMO_PASSWORD "
            "ou pelo padrão local documentado."
        )

    def _track(self, result):
        instance, created = result
        if created:
            self.created += 1
        else:
            self.reused += 1
        return instance

    def _user(self, email, full_name, account_type, password):
        user, created = get_user_model().objects.get_or_create(
            email=email,
            defaults={"full_name": full_name, "account_type": account_type},
        )
        self._track((user, created))
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        return user

    def _organization(self, cnpj, **defaults):
        return self._track(
            Organization.objects.get_or_create(cnpj=cnpj, defaults=defaults)
        )

    def _membership(self, organization, user, role):
        return self._track(
            OrganizationMembership.objects.get_or_create(
                organization=organization,
                user=user,
                defaults={"role": role},
            )
        )

    def _category(self, name, slug):
        return self._track(
            Category.objects.get_or_create(slug=slug, defaults={"name": name})
        )

    def _supplier_category(self, supplier, category):
        return self._track(
            SupplierCategory.objects.get_or_create(supplier=supplier, category=category)
        )

    def _quote(self, institution, title, **defaults):
        return self._track(
            Quote.objects.get_or_create(
                institution=institution,
                title=title,
                defaults=defaults,
            )
        )

    def _proposal(self, quote, supplier, **defaults):
        return self._track(
            Proposal.objects.get_or_create(
                quote=quote,
                supplier=supplier,
                defaults=defaults,
            )
        )

    def _favorite(self, institution, supplier, created_by):
        return self._track(
            FavoriteSupplier.objects.get_or_create(
                institution=institution,
                supplier=supplier,
                defaults={"created_by": created_by},
            )
        )

    def _review(self, quote, supplier, evaluator, rating, comment):
        return self._track(
            SupplierReview.objects.get_or_create(
                quote=quote,
                defaults={
                    "supplier": supplier,
                    "evaluator": evaluator,
                    "rating": rating,
                    "comment": comment,
                },
            )
        )

    def _conversation(self, proposal, opened_by):
        return self._track(
            Conversation.objects.get_or_create(
                proposal=proposal, defaults={"opened_by": opened_by}
            )
        )

    def _message(self, conversation, sender, content):
        return self._track(
            Message.objects.get_or_create(
                conversation=conversation,
                sender=sender,
                content=content,
            )
        )

    def _notification(self, recipient, organization, title, description, kind):
        return self._track(
            Notification.objects.get_or_create(
                recipient=recipient,
                organization=organization,
                title=title,
                kind=kind,
                defaults={"description": description},
            )
        )
