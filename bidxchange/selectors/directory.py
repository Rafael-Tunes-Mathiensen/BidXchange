"""Consulta administrativa de usuários e organizações com histórico unificado."""

import re

from django.db.models import Count, Q

from accounts.models import (
    Organization,
    OrganizationMembership,
    SupplierInvitation,
    TeamInvitation,
    User,
)
from bidxchange.models import AuditEvent, Proposal, Quote

HISTORY_LIMIT = 50

USER_STATUS_ACTIVE = "ativo"
USER_STATUS_PENDING = "pendente"
USER_STATUS_SUSPENDED = "suspenso"
USER_STATUS_CHOICES = (
    (USER_STATUS_ACTIVE, "Ativa"),
    (USER_STATUS_PENDING, "Aguardando confirmação"),
    (USER_STATUS_SUSPENDED, "Suspensa"),
)
USER_STATUS_TONES = {
    USER_STATUS_ACTIVE: "success",
    USER_STATUS_PENDING: "warning",
    USER_STATUS_SUSPENDED: "danger",
}

AUDIT_ACTION_LABELS = {
    "account.created": "Conta criada",
    "account.email_verified": "E-mail da conta confirmado",
    "account.activated": "Conta ativada",
    "account.deactivated": "Conta desativada",
    "organization.email_verified": "E-mail da organização confirmado",
    "organization.updated": "Dados da organização atualizados",
    "team.invitation_sent": "Convite de equipe enviado",
    "team.invitation_resent": "Convite de equipe reenviado",
    "team.invitation_cancelled": "Convite de equipe cancelado",
    "team.member_removed": "Membro removido da equipe",
    "team.member_role_changed": "Papel de membro alterado",
    "supplier.invitation_sent": "Convite a fornecedor enviado",
    "supplier.invitation_resent": "Convite a fornecedor reenviado",
    "supplier.invitation_accepted": "Convite a fornecedor aceito",
    "supplier.favorite_added": "Fornecedor favoritado",
    "supplier.favorite_removed": "Fornecedor removido dos favoritos",
    "supplier.reviewed": "Fornecedor avaliado",
    "quote.created": "Cotação criada",
    "quote.updated": "Cotação atualizada",
    "quote.closed": "Cotação encerrada",
    "quote.auto_closed": "Cotação encerrada automaticamente",
    "quote.deadline_extended": "Prazo da cotação prorrogado",
    "quote.decision_criteria_updated": "Critérios de decisão atualizados",
    "proposal.submitted": "Proposta enviada",
    "proposal.selected": "Proposta selecionada",
    "poll.created": "Votação criada",
    "poll.voted": "Voto registrado",
    "message.sent": "Mensagem enviada",
    "support.requested": "Chamado de suporte aberto",
    "support.answered": "Chamado de suporte respondido",
    "support.category_reviewed": "Pedido de categoria analisado",
    "admin.directory_viewed": "Consultado pela administração",
}


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def user_status(user) -> str:
    if user.is_active:
        return USER_STATUS_ACTIVE
    if user.is_registration_pending:
        return USER_STATUS_PENDING
    return USER_STATUS_SUSPENDED


def describe_user_status(user) -> tuple[str, str]:
    """Rótulo e tom visual da situação de uma conta."""

    status = user_status(user)
    return dict(USER_STATUS_CHOICES)[status], USER_STATUS_TONES[status]


def search_users(*, query: str = "", status: str = ""):
    """Contas de produto, sem a equipe BidXchange, filtradas por texto e situação."""

    queryset = User.objects.filter(is_staff=False, is_superuser=False).annotate(
        # distinct: a busca por organização junta os vínculos de novo e,
        # sem ele, cada vínculo extra multiplicaria a contagem.
        organization_count=Count(
            "organization_memberships",
            filter=Q(organization_memberships__is_active=True),
            distinct=True,
        )
    )
    query = (query or "").strip()
    if query:
        queryset = queryset.filter(
            Q(full_name__icontains=query)
            | Q(email__icontains=query)
            | Q(organization_memberships__organization__legal_name__icontains=query)
            | Q(organization_memberships__organization__trade_name__icontains=query)
        ).distinct()
    if status == USER_STATUS_ACTIVE:
        queryset = queryset.filter(is_active=True)
    elif status == USER_STATUS_PENDING:
        queryset = queryset.filter(
            is_active=False, email_verified_at__isnull=True, access_revoked_at=None
        )
    elif status == USER_STATUS_SUSPENDED:
        queryset = queryset.filter(is_active=False).filter(
            Q(email_verified_at__isnull=False) | Q(access_revoked_at__isnull=False)
        )
    return queryset.order_by("full_name", "email")


def search_organizations(*, query: str = "", kind: str = "", active: str = ""):
    """Organizações filtradas por nome, CNPJ, e-mail, tipo e situação."""

    queryset = Organization.objects.annotate(
        member_count=Count("memberships", filter=Q(memberships__is_active=True))
    )
    query = (query or "").strip()
    if query:
        condition = (
            Q(legal_name__icontains=query)
            | Q(trade_name__icontains=query)
            | Q(email__icontains=query)
        )
        digits = _digits(query)
        if len(digits) >= 3:
            condition |= Q(cnpj__contains=digits)
        queryset = queryset.filter(condition)
    if kind in Organization.Kind.values:
        queryset = queryset.filter(kind=kind)
    if active == "1":
        queryset = queryset.filter(is_active=True)
    elif active == "0":
        queryset = queryset.filter(is_active=False)
    return queryset.order_by("legal_name")


def _targets(target_type: str, ids) -> Q:
    ids = [str(pk) for pk in ids]
    if not ids:
        return Q(pk__in=[])
    return Q(target_type=target_type, target_id__in=ids)


def _history(condition: Q):
    events = list(
        AuditEvent.objects.filter(condition)
        .select_related("actor")
        .order_by("-created_at")[:HISTORY_LIMIT]
    )
    for event in events:
        event.label = AUDIT_ACTION_LABELS.get(event.action, event.action)
    return events


def get_user_overview(user_id):
    """Dados, vínculos e histórico de uma conta de produto."""

    user = User.objects.get(pk=user_id, is_staff=False, is_superuser=False)
    memberships = list(
        OrganizationMembership.objects.filter(user=user)
        .select_related("organization")
        .order_by("organization__legal_name")
    )
    history = _history(
        Q(actor=user)
        | _targets("accounts.User", [user.pk])
        | _targets("accounts.OrganizationMembership", [m.pk for m in memberships])
    )
    return {"account": user, "memberships": memberships, "history": history}


def get_organization_overview(organization_id):
    """Dados, equipe e histórico de uma organização."""

    organization = Organization.objects.get(pk=organization_id)
    memberships = list(
        OrganizationMembership.objects.filter(organization=organization)
        .select_related("user")
        .order_by("user__full_name", "user__email")
    )
    if organization.kind == Organization.Kind.INSTITUTION:
        quote_ids = Quote.objects.filter(institution=organization).values_list(
            "pk", flat=True
        )
        proposal_ids = []
    else:
        quote_ids = []
        proposal_ids = Proposal.objects.filter(supplier=organization).values_list(
            "pk", flat=True
        )
    history = _history(
        _targets("accounts.Organization", [organization.pk])
        | _targets("accounts.OrganizationMembership", [m.pk for m in memberships])
        | _targets(
            "accounts.TeamInvitation",
            TeamInvitation.objects.filter(organization=organization).values_list(
                "pk", flat=True
            ),
        )
        | _targets(
            "accounts.SupplierInvitation",
            SupplierInvitation.objects.filter(organization=organization).values_list(
                "pk", flat=True
            ),
        )
        | _targets("quotes.Quote", quote_ids)
        | _targets("proposals.Proposal", proposal_ids)
    )
    return {
        "organization": organization,
        # Chave própria: o termo do campo coincide com um seletor do Bootstrap
        # que a distribuição purgada não inclui.
        "organization_location": organization.address,
        "memberships": memberships,
        "history": history,
    }
