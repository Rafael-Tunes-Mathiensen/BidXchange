"""DTOs que limitam os dados que cruzam os limites da aplicação.

Os modelos Django continuam sendo a camada de persistência. Estes objetos
imutáveis definem explicitamente os dados que um caso de uso recebe ou que
uma listagem pode entregar à camada de apresentação, sem carregar hashes de
senha, tokens ou outros campos internos do ORM.
"""

from __future__ import annotations

import hashlib
import ipaddress
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from django.conf import settings

from .models import OrganizationMembership


@dataclass(frozen=True, slots=True)
class LoginAttemptDTO:
    """Identificador normalizado de uma tentativa de autenticação.

    O e-mail nunca é usado diretamente como chave de cache ou enviado a logs.
    """

    email: str
    remote_address: str

    @classmethod
    def from_request(cls, request) -> LoginAttemptDTO:
        return cls(
            email=request.POST.get("username", "").strip().lower(),
            remote_address=client_ip_from_request(request),
        )

    @property
    def account_key(self) -> str:
        return rate_limit_key("login:account", self.email)

    @property
    def origin_key(self) -> str:
        return rate_limit_key("login:origin", self.remote_address)


def rate_limit_key(scope: str, value: str) -> str:
    namespaced_value = f"{settings.AUTH_RATE_LIMIT_NAMESPACE}|{value}"
    digest = hashlib.sha256(namespaced_value.encode("utf-8")).hexdigest()
    return f"auth-rate:{scope}:{digest}"


def client_ip_from_request(request) -> str:
    """Leia apenas o endereço fornecido pelo proxy controlado ou pelo servidor."""

    address = (
        request.META.get("HTTP_X_VERCEL_FORWARDED_FOR")
        if settings.IS_VERCEL
        else request.META.get("REMOTE_ADDR")
    )
    try:
        return str(ipaddress.ip_address(address))
    except (ValueError, TypeError):
        return "unknown"


@dataclass(frozen=True, slots=True)
class OrganizationRegistrationDTO:
    """Dados de cadastro permitidos para gravar uma organização."""

    legal_name: str
    trade_name: str
    cnpj: str
    email: str
    phone: str
    address: str
    terms_accepted: bool

    @classmethod
    def from_cleaned_data(
        cls, cleaned_data: dict[str, Any]
    ) -> OrganizationRegistrationDTO:
        return cls(
            legal_name=cleaned_data["legal_name"],
            trade_name=cleaned_data["trade_name"],
            cnpj=cleaned_data["cnpj"],
            email=cleaned_data["email"],
            phone=cleaned_data["phone"],
            address=cleaned_data["address"],
            terms_accepted=bool(cleaned_data["terms_accepted"]),
        )


@dataclass(frozen=True, slots=True)
class TeamInvitationRequestDTO:
    """Dados validados para emitir ou reenviar um convite."""

    email: str
    role: str

    @classmethod
    def from_cleaned_data(
        cls, cleaned_data: dict[str, Any]
    ) -> TeamInvitationRequestDTO:
        return cls(email=cleaned_data["identifier"], role=cleaned_data["role"])


@dataclass(frozen=True, slots=True)
class TeamMemberListItemDTO:
    """Projeção segura para uma linha da listagem de equipe."""

    id: UUID
    display_name: str
    role: str
    role_label: str
    last_login: datetime | None
    is_active: bool
    email: str | None = None


@dataclass(frozen=True, slots=True)
class PendingInvitationListItemDTO:
    """Projeção segura de convite, sem o hash do token."""

    id: UUID
    email: str
    role_label: str
    expires_at: datetime
    sent_at: datetime


ROLE_LABELS = dict(OrganizationMembership.Role.choices)
