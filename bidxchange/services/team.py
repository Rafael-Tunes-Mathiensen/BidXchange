"""Efeitos de comunicacao para mudancas de acesso em equipes."""

from accounts.emails import send_templated_email
from bidxchange.models import Notification
from bidxchange.routing import workspace_reverse

ACCESS_CHANGE_MESSAGES = {
    "deactivated": {
        "title": "Acesso à equipe desativado",
        "description": (
            "Seu acesso à equipe {organization} foi desativado. "
            "Fale com o administrador da organização se precisar de ajuda."
        ),
        "email_subject": "Seu acesso à equipe foi desativado | BidXchange",
        "email_heading": "Seu acesso à equipe foi desativado.",
    },
    "reactivated": {
        "title": "Acesso à equipe reativado",
        "description": "Seu acesso à equipe {organization} foi reativado.",
        "email_subject": "Seu acesso à equipe foi reativado | BidXchange",
        "email_heading": "Seu acesso à equipe foi reativado.",
    },
    "removed": {
        "title": "Você foi removido da equipe",
        "description": (
            "Seu acesso à equipe {organization} foi removido. "
            "Sua conta BidXchange permanece ativa."
        ),
        "email_subject": "Você foi removido de uma equipe | BidXchange",
        "email_heading": "Você foi removido da equipe.",
    },
    "role_changed": {
        "title": "Seu cargo na equipe foi atualizado",
        "description": "Seu cargo na equipe {organization} agora é {role}.",
        "email_subject": "Seu cargo na equipe foi atualizado | BidXchange",
        "email_heading": "Seu cargo na equipe foi atualizado.",
    },
}


def notify_team_access_change(*, membership, action: str) -> Notification:
    """Registre e envie um aviso direto sobre uma mudança de acesso."""

    message = ACCESS_CHANGE_MESSAGES[action]
    organization = membership.organization
    description = message["description"].format(
        organization=organization,
        role=membership.get_role_display(),
    )
    notification = Notification.objects.create(
        recipient=membership.user,
        title=message["title"],
        description=description,
        kind=f"team.membership_{action}",
        target_url=(
            workspace_reverse(organization, "dashboard")
            if action == "reactivated"
            else ""
        ),
    )
    send_templated_email(
        subject=message["email_subject"],
        recipient=membership.user.email,
        template_name="team_membership_status",
        context={
            "member": membership.user,
            "organization": organization,
            "description": description,
            "heading": message["email_heading"],
        },
    )
    return notification
