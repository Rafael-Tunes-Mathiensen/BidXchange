"""Preferências da sessão autenticada."""

from django.contrib import messages
from django.shortcuts import redirect
from django.views import View

from accounts.membership import get_active_membership
from bidxchange.routing import redirect_to_workspace


class OrganizationSwitchView(View):
    """Troque com segurança a organização ativa da sessão."""

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        if request.user.is_superuser:
            messages.info(
                request,
                "A conta administradora utiliza o acesso global do sistema e não "
                "alterna entre organizações.",
            )
            return redirect_to_workspace(request)

        membership = get_active_membership(
            request,
            organization_id=request.POST.get("organization"),
            strict=True,
        )
        messages.success(
            request,
            f"Agora você está atuando como {membership.organization}.",
        )
        return redirect_to_workspace(request)
