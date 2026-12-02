"""Crie um cenário de demonstração ligado a uma instituição existente."""

import os
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.test.utils import override_settings
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    AuditEvent,
    Category,
    Message,
    Notification,
    Proposal,
    Quote,
    SupplierCategory,
)
from bidxchange.services.proposals import (
    save_supplier_review,
    select_winning_proposal,
)


@dataclass(frozen=True)
class DemoSupplier:
    owner_name: str
    legal_name: str
    trade_name: str
    cnpj_base: str
    phone: str
    street: str
    number: str
    district: str
    city: str
    state: str
    postal_code: str
    category_slugs: tuple[str, ...]


DEMO_SUPPLIERS = (
    DemoSupplier(
        owner_name="Carlos Mendes",
        legal_name="TecnoSul Informática Ltda.",
        trade_name="TecnoSul Informática",
        cnpj_base="000000010001",
        phone="+551132104455",
        street="Rua Vergueiro",
        number="1500",
        district="Paraíso",
        city="São Paulo",
        state="SP",
        postal_code="04101000",
        category_slugs=("tecnologia",),
    ),
    DemoSupplier(
        owner_name="Juliana Prado",
        legal_name="Horizonte Papelaria e Escritório Ltda.",
        trade_name="Papelaria Horizonte",
        cnpj_base="000000020001",
        phone="+551938765210",
        street="Avenida Francisco Glicério",
        number="820",
        district="Centro",
        city="Campinas",
        state="SP",
        postal_code="13012000",
        category_slugs=("papelaria-escritorio", "material-escolar"),
    ),
    DemoSupplier(
        owner_name="Marcos Oliveira",
        legal_name="Prime Distribuidora de Suprimentos Ltda.",
        trade_name="Prime Distribuidora",
        cnpj_base="000000030001",
        phone="+551140028922",
        street="Rua Doutor Fláquer",
        number="310",
        district="Centro",
        city="São Bernardo do Campo",
        state="SP",
        postal_code="09710000",
        category_slugs=("tecnologia", "papelaria-escritorio"),
    ),
)

CLOSED_QUOTE_TITLE = "Notebooks para o laboratório de informática"
OPEN_QUOTE_TITLE = "Kits de material de escritório para o 1º semestre de 2027"
DRAFT_QUOTE_TITLE = "Uniformes escolares para o ano letivo de 2027"


def cnpj_with_check_digits(base: str) -> str:
    """Complete os 12 dígitos-base com os dois verificadores do CNPJ."""

    digits = [int(char) for char in base]
    for weights in (
        (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
        (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
    ):
        remainder = sum(d * w for d, w in zip(digits, weights, strict=True)) % 11
        digits.append(0 if remainder < 2 else 11 - remainder)
    return "".join(str(digit) for digit in digits)


def backdate(instance, moment):
    """Ajuste o registro temporal sem acionar ``auto_now``."""

    type(instance).objects.filter(pk=instance.pk).update(
        created_at=moment, updated_at=moment
    )


class Command(BaseCommand):
    help = (
        "Cria fornecedores fictícios e cotações de demonstração (concluída com "
        "chat e avaliação, aberta com propostas e rascunho) para uma instituição "
        "existente. Pode ser executado novamente sem duplicar dados."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--institution-email",
            required=True,
            help="E-mail de um usuário ativo vinculado a uma instituição.",
        )
        parser.add_argument(
            "--supplier-email-pattern",
            default=os.environ.get("DEMO_SEED_SUPPLIER_EMAIL_PATTERN", ""),
            help=(
                "Padrão com {n} para os e-mails dos fornecedores fictícios. "
                "Padrão: DEMO_SEED_SUPPLIER_EMAIL_PATTERN."
            ),
        )
        parser.add_argument(
            "--supplier-password",
            default=os.environ.get("DEMO_SEED_SUPPLIER_PASSWORD", ""),
            help="Senha das contas fictícias. Padrão: DEMO_SEED_SUPPLIER_PASSWORD.",
        )
        parser.add_argument(
            "--winner-supplier-email",
            default=os.environ.get("DEMO_SEED_WINNER_SUPPLIER_EMAIL", ""),
            help=(
                "E-mail de um usuário de fornecedor existente que vence a cotação "
                "concluída e concorre na aberta; sem ele, vence um fornecedor "
                "fictício. Padrão: DEMO_SEED_WINNER_SUPPLIER_EMAIL."
            ),
        )

    def handle(self, *args, **options):
        pattern = options["supplier_email_pattern"].strip().lower()
        if "{n}" not in pattern or "@" not in pattern:
            raise CommandError("O padrão de e-mail precisa conter {n} e um domínio.")
        password = options["supplier_password"]
        if len(password) < 8:
            raise CommandError("A senha dos fornecedores precisa ter 8 caracteres.")

        institution_account = self.find_account(
            options["institution_email"], Organization.Kind.INSTITUTION
        )
        winner_email = options["winner_supplier_email"].strip()
        winner_account = (
            self.find_account(winner_email, Organization.Kind.SUPPLIER)
            if winner_email
            else None
        )
        if institution_account is None or (winner_email and winner_account is None):
            # Sem os vínculos esperados nada é gravado; o build segue e o log
            # descreve as contas para corrigir as variáveis.
            self.stderr.write("Dados de demonstração não criados.")
            return
        institution_user, institution = institution_account
        categories = {
            category.slug: category
            for category in Category.objects.filter(is_active=True)
        }
        required = {"tecnologia", "papelaria-escritorio", "uniformes"}
        required |= {slug for s in DEMO_SUPPLIERS for slug in s.category_slugs}
        missing = sorted(required - categories.keys())
        if missing:
            raise CommandError(f"Categorias ausentes: {', '.join(missing)}.")

        # O cenário é histórico: não há sessões abertas para avisar em tempo real.
        with override_settings(ENABLE_REALTIME=False), transaction.atomic():
            suppliers = [
                self.ensure_supplier(
                    data,
                    email=pattern.format(n=index),
                    password=password,
                    categories=categories,
                )
                for index, data in enumerate(DEMO_SUPPLIERS, start=1)
            ]
            context = {
                "institution": institution,
                "user": institution_user,
                "categories": categories,
                "suppliers": suppliers,
                "winner": (
                    {"user": winner_account[0], "organization": winner_account[1]}
                    if winner_account
                    else None
                ),
                "now": timezone.now(),
            }
            self.ensure_closed_quote(**context)
            self.ensure_open_quote(**context)
            self.ensure_draft_quote(**context)

        self.stdout.write(self.style.SUCCESS("Dados de demonstração prontos."))

    def find_account(self, email, kind):
        """Retorne usuário e organização ativos do tipo pedido, ou descreva a conta."""

        email = email.strip().lower()
        label = Organization.Kind(kind).label.lower()
        user = get_user_model().objects.filter(email__iexact=email).first()
        if user is None:
            self.stderr.write(f"{email}: conta inexistente.")
            return None
        memberships = list(
            OrganizationMembership.objects.select_related("organization")
            .filter(user=user)
            .order_by("created_at")
        )
        for membership in memberships:
            organization = membership.organization
            if (
                user.is_active
                and membership.is_active
                and organization.is_active
                and organization.kind == kind
            ):
                return user, organization
        self.stderr.write(
            f"{email}: nenhum vínculo ativo do tipo {label} "
            f"(conta ativa: {user.is_active}, "
            f"administrador do sistema: {user.is_staff})."
        )
        if not memberships:
            self.stderr.write(f"{email}: nenhum vínculo com organização.")
        for membership in memberships:
            organization = membership.organization
            self.stderr.write(
                f"{email}: vínculo com {organization} "
                f"({organization.get_kind_display()}, organização ativa: "
                f"{organization.is_active}, vínculo ativo: {membership.is_active}, "
                f"papel: {membership.get_role_display()})."
            )
        return None

    def ensure_supplier(self, data, *, email, password, categories):
        user_model = get_user_model()
        user = user_model.objects.filter(email__iexact=email).first()
        if user is None:
            user = user_model(email=email, full_name=data.owner_name)
            user.set_password(password)
            user.is_active = True
            user.email_verified_at = timezone.now()
            user.save()
            self.stdout.write(f"Conta criada: {email}")
        membership = (
            OrganizationMembership.objects.select_related("organization")
            .filter(user=user, organization__kind=Organization.Kind.SUPPLIER)
            .first()
        )
        if membership is not None:
            return {"user": user, "organization": membership.organization}

        organization = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name=data.legal_name,
            trade_name=data.trade_name,
            cnpj=cnpj_with_check_digits(data.cnpj_base),
            email=email,
            phone=data.phone,
            address=(
                f"{data.street}, {data.number} - {data.district}, "
                f"{data.city}/{data.state}"
            ),
            postal_code=data.postal_code,
            street=data.street,
            number=data.number,
            district=data.district,
            city=data.city,
            state=data.state,
            is_verified=True,
        )
        for slug in data.category_slugs:
            SupplierCategory.objects.create(
                supplier=organization, category=categories[slug]
            )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.stdout.write(f"Fornecedor criado: {data.trade_name}")
        return {"user": user, "organization": organization}

    def quote_exists(self, institution, title):
        if Quote.objects.filter(institution=institution, title=title).exists():
            self.stdout.write(f"Cotação já existente, mantida: {title}")
            return True
        return False

    def create_quote(self, *, opens_at, **fields):
        quote = Quote.objects.create(opens_at=opens_at, **fields)
        backdate(quote, opens_at)
        return quote

    def create_proposal(self, *, quote, supplier, submitted_at, **fields):
        proposal = Proposal.objects.create(
            quote=quote,
            supplier=supplier["organization"],
            submitted_by=supplier["user"],
            **fields,
        )
        backdate(proposal, submitted_at)
        return proposal

    def ensure_closed_quote(
        self, *, institution, user, categories, suppliers, winner, now
    ):
        if self.quote_exists(institution, CLOSED_QUOTE_TITLE):
            return
        tecnosul, _, prime = suppliers
        opens_at = now - timedelta(days=24)
        closes_at = now - timedelta(days=12)
        selected_at = now - timedelta(days=11)
        quote = self.create_quote(
            institution=institution,
            category=categories["tecnologia"],
            created_by=user,
            title=CLOSED_QUOTE_TITLE,
            description=(
                "Aquisição de notebooks para renovar o laboratório de informática. "
                "Requisitos mínimos: processador Intel Core i5 de 12ª geração ou "
                "equivalente, 16 GB de RAM, SSD de 512 GB, tela de 15,6 polegadas, "
                "Windows 11 Pro e garantia de 12 meses on-site."
            ),
            quantity=Decimal("15"),
            unit="unidades",
            urgency=Quote.Urgency.NORMAL,
            opens_at=opens_at,
            closes_at=closes_at,
            delivery_deadline=(now + timedelta(days=5)).date(),
            status=Quote.Status.OPEN,
        )
        winning_supplier = winner or tecnosul
        if winner:
            self.create_proposal(
                quote=quote,
                supplier=tecnosul,
                submitted_at=opens_at + timedelta(days=1, hours=5),
                amount=Decimal("53990.00"),
                delivery_date=(now + timedelta(days=3)).date(),
                payment_terms="30 dias após a entrega",
                brand="Dell Latitude 3540",
                notes="Garantia on-site de 12 meses. Instalação não inclusa.",
                issues_tax_document=True,
            )
        winning_proposal = self.create_proposal(
            quote=quote,
            supplier=winning_supplier,
            submitted_at=opens_at + timedelta(days=2, hours=3),
            amount=Decimal("52350.00"),
            delivery_date=(now + timedelta(days=2)).date(),
            payment_terms="30 dias após a entrega, via boleto",
            brand="Dell Latitude 3540",
            notes=(
                "Equipamentos novos, com nota fiscal e garantia on-site de 12 "
                "meses. Entrega e instalação no laboratório inclusas."
            ),
            issues_tax_document=True,
        )
        self.create_proposal(
            quote=quote,
            supplier=prime,
            submitted_at=opens_at + timedelta(days=5, hours=6),
            amount=Decimal("54900.00"),
            delivery_date=(now + timedelta(days=4)).date(),
            payment_terms="28 dias após a entrega",
            brand="Lenovo ThinkPad E15",
            notes="Garantia de 12 meses em balcão. Frete incluso.",
            issues_tax_document=True,
        )
        # O serviço real registra a decisão, rejeita as demais propostas, abre o
        # chat e notifica o fornecedor; depois as datas recuam para o passado.
        _, conversation = select_winning_proposal(
            proposal_id=winning_proposal.pk, institution=institution, actor=user
        )
        Quote.objects.filter(pk=quote.pk).update(
            closed_at=selected_at, updated_at=selected_at
        )
        Proposal.objects.filter(quote=quote).update(updated_at=selected_at)
        backdate(conversation, selected_at)
        AuditEvent.objects.filter(
            action="proposal.selected", target_id=str(winning_proposal.pk)
        ).update(created_at=selected_at)
        Notification.objects.filter(kind="proposal.selected").filter(
            organization=winning_supplier["organization"]
        ).update(created_at=selected_at)
        supplier_user = winning_supplier["user"]
        dialogue = (
            (
                user,
                0,
                f"Olá, {supplier_user.get_short_name()}! Escolhemos a proposta da "
                f"{winning_supplier['organization']}. "
                "Podemos confirmar a entrega para o laboratório?",
            ),
            (
                supplier_user,
                1,
                "Olá! Obrigado pela escolha. Confirmamos, sim. "
                "Qual o melhor dia e horário para a entrega e a instalação?",
            ),
            (
                user,
                3,
                "Pode ser na próxima terça, a partir das 8h. "
                "Os equipamentos devem vir com Windows 11 Pro já ativado.",
            ),
            (
                supplier_user,
                4,
                "Combinado: terça às 8h, com Windows 11 Pro "
                "ativado e etiquetas de patrimônio aplicadas.",
            ),
            (
                supplier_user,
                150,
                "Entrega concluída e nota fiscal enviada ao "
                "e-mail da instituição. Qualquer necessidade, estamos à disposição.",
            ),
            (user, 152, "Recebemos tudo certinho. Obrigado pelo atendimento!"),
        )
        for sender, hours, content in dialogue:
            moment = selected_at + timedelta(hours=hours)
            message = Message.objects.create(
                conversation=conversation,
                sender=sender,
                content=content,
                read_at=moment + timedelta(minutes=20),
            )
            backdate(message, moment)
        quote.refresh_from_db()
        review = save_supplier_review(
            validated_data={
                "rating": 5,
                "comment": (
                    "Entrega no prazo, equipamentos conforme a especificação e "
                    "instalação muito bem feita. Recomendo."
                ),
            },
            quote=quote,
            actor=user,
        )
        reviewed_at = now - timedelta(days=1)
        backdate(review, reviewed_at)
        AuditEvent.objects.filter(
            action="supplier.reviewed", target_id=str(review.supplier_id)
        ).update(created_at=reviewed_at)
        self.stdout.write(f"Cotação concluída criada: {CLOSED_QUOTE_TITLE}")

    def ensure_open_quote(
        self, *, institution, user, categories, suppliers, winner, now
    ):
        if self.quote_exists(institution, OPEN_QUOTE_TITLE):
            return
        _, horizonte, prime = suppliers
        opens_at = now - timedelta(days=3)
        quote = self.create_quote(
            institution=institution,
            category=categories["papelaria-escritorio"],
            created_by=user,
            title=OPEN_QUOTE_TITLE,
            description=(
                "Kits para a secretaria e a coordenação, cada um com: 10 resmas "
                "de papel A4 75 g, 2 caixas de canetas esferográficas, 1 "
                "grampeador, 5 pastas suspensas e 1 caixa de clipes."
            ),
            quantity=Decimal("40"),
            unit="kits",
            urgency=Quote.Urgency.NORMAL,
            opens_at=opens_at,
            closes_at=now + timedelta(days=12),
            delivery_deadline=(now + timedelta(days=45)).date(),
            status=Quote.Status.OPEN,
        )
        self.create_proposal(
            quote=quote,
            supplier=horizonte,
            submitted_at=opens_at + timedelta(days=1, hours=2),
            amount=Decimal("8940.00"),
            delivery_date=(now + timedelta(days=30)).date(),
            payment_terms="30 dias após a entrega",
            brand="Chamex, BIC e Acrimet",
            notes="Entrega em uma única remessa. Frete grátis.",
            issues_tax_document=True,
        )
        if winner:
            self.create_proposal(
                quote=quote,
                supplier=winner,
                submitted_at=opens_at + timedelta(days=2, hours=1),
                amount=Decimal("9120.00"),
                delivery_date=(now + timedelta(days=25)).date(),
                payment_terms="28 dias após a entrega",
                brand="Chamex, Pilot e Dello",
                notes="Itens em estoque, entrega em até 25 dias.",
                issues_tax_document=True,
            )
        self.create_proposal(
            quote=quote,
            supplier=prime,
            submitted_at=opens_at + timedelta(days=2, hours=5),
            amount=Decimal("9480.00"),
            delivery_date=(now + timedelta(days=20)).date(),
            payment_terms="À vista com 3% de desconto ou 30 dias",
            brand="Report, Faber-Castell e Maped",
            notes="Prazo de entrega menor, com possibilidade de entrega parcial.",
            issues_tax_document=True,
        )
        self.stdout.write(f"Cotação aberta criada: {OPEN_QUOTE_TITLE}")

    def ensure_draft_quote(
        self, *, institution, user, categories, suppliers, winner, now
    ):
        if self.quote_exists(institution, DRAFT_QUOTE_TITLE):
            return
        self.create_quote(
            institution=institution,
            category=categories["uniformes"],
            created_by=user,
            title=DRAFT_QUOTE_TITLE,
            description=(
                "Camisetas em malha PV com o brasão da escola, tamanhos do "
                "PP ao GG. Grade de tamanhos a confirmar com a coordenação."
            ),
            quantity=Decimal("300"),
            unit="unidades",
            urgency=Quote.Urgency.NORMAL,
            opens_at=now,
            closes_at=now + timedelta(days=30),
            delivery_deadline=(now + timedelta(days=60)).date(),
            status=Quote.Status.DRAFT,
        )
        self.stdout.write(f"Rascunho criado: {DRAFT_QUOTE_TITLE}")
