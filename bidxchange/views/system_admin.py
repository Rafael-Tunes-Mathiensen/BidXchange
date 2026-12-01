"""Área exclusiva da equipe BidXchange: chamados e relatórios."""

import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import redirect

from accounts.models import User
from accounts.policies import can_manage_accounts
from accounts.selectors import list_product_accounts
from accounts.services.administration import set_account_active
from bidxchange.forms.core import (
    AccountStatusForm,
    CategoryRequestReviewForm,
    SupportAnswerForm,
)
from bidxchange.models import SupportRequest, normalize_multiline
from bidxchange.selectors import core as core_selectors
from bidxchange.services import core as core_service
from bidxchange.views.pagination import paginate
from bidxchange.views.workspace import SYSTEM_ADMIN_BASE_TEMPLATE, SystemAdminView

Decision = SupportRequest.CategoryDecision
Status = SupportRequest.Status
SUPPORT_STATE_TONES = {
    Decision.APPROVED: "success",
    Decision.APPROVED_WITH_CHANGES: "info",
    Decision.REJECTED: "danger",
    Status.OPEN: "warning",
    Status.IN_PROGRESS: "warning",
    Status.ANSWERED: "info",
    Status.CLOSED: "neutral",
}


def support_state(item) -> tuple[str, str]:
    """Rótulo e tom do selo de situação exibido em cada chamado."""

    if item.kind == SupportRequest.Kind.CATEGORY:
        if not item.category_decision:
            return "Aguardando análise", "warning"
        return (
            item.get_category_decision_display(),
            SUPPORT_STATE_TONES[item.category_decision],
        )
    return item.get_status_display(), SUPPORT_STATE_TONES[item.status]


class SupportAdminView(SystemAdminView):
    """Fila de chamados de todas as organizações para a equipe BidXchange."""

    template_name = "bidxchange/core/support_admin.html"
    active_section = "support-admin"
    page_title = "Chamados de suporte"
    page_description = (
        "Todas as solicitações recebidas, incluindo pedidos de novas categorias."
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        kind = self.request.GET.get("tipo", "")
        if kind not in SupportRequest.Kind.values:
            kind = ""
        page, page_query_prefix = paginate(
            self.request,
            core_selectors.list_all_support_requests(
                kind=kind,
                pending_only=self.request.GET.get("pendentes") == "1",
            ),
        )
        form_errors = getattr(self, "form_errors", {})
        for item in page.object_list:
            prefix = str(item.pk)
            item.state_label, item.state_tone = support_state(item)
            if item.created_category:
                item.name_adjusted = (
                    item.created_category.name.strip()
                    != item.requested_category_name.strip()
                )
                item.products_adjusted = normalize_multiline(
                    item.created_category.description
                ) != normalize_multiline(item.requested_category_products)
            if item.kind == SupportRequest.Kind.CATEGORY:
                item.review_form = form_errors.get(
                    item.pk
                ) or CategoryRequestReviewForm(
                    initial={
                        "name": item.requested_category_name,
                        "products": item.requested_category_products,
                    },
                    prefix=prefix,
                )
            else:
                item.answer_form = form_errors.get(item.pk) or SupportAnswerForm(
                    prefix=prefix
                )
        context.update(
            {
                "support_requests": page.object_list,
                "page_obj": page,
                "page_query_prefix": page_query_prefix,
                "kind_filter": kind,
                "pending_filter": self.request.GET.get("pendentes") == "1",
                "kind_choices": SupportRequest.Kind.choices,
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        try:
            request_id = uuid.UUID(request.POST.get("support_request", ""))
        except ValueError as exc:
            raise Http404 from exc
        ip_address = request.META.get("REMOTE_ADDR") or None
        if request.POST.get("form") == "answer":
            form = SupportAnswerForm(request.POST, prefix=str(request_id))
            success_message = "Resposta enviada ao solicitante."

            def submit(data):
                core_service.answer_support_request(
                    support_request_id=request_id,
                    responder=request.user,
                    response=data["response"],
                    close=data["decision"] == form.CLOSE,
                    ip_address=ip_address,
                )

        else:
            form = CategoryRequestReviewForm(request.POST, prefix=str(request_id))
            success_message = "Pedido de categoria analisado."

            def submit(data):
                core_service.review_category_request(
                    support_request_id=request_id,
                    reviewer=request.user,
                    approve=data["decision"] == form.APPROVE,
                    name=data["name"],
                    products=data["products"],
                    reason=data["reason"],
                    ip_address=ip_address,
                )

        if form.is_valid():
            try:
                submit(form.cleaned_data)
            except SupportRequest.DoesNotExist as exc:
                raise Http404 from exc
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, success_message)
                return redirect(request.get_full_path())
        self.form_errors = {request_id: form}
        return self.render_to_response(self.get_context_data(), status=400)


class ReportsView(SystemAdminView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "reports"
    page_title = "Relatórios e auditoria"
    page_description = "Indicadores administrativos calculados em tempo real."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Administração",
                "columns": ("Indicador", "Valor", "Atualização", "Fonte"),
                "rows": core_selectors.get_report_rows(),
                "is_demonstrative": False,
                "section_base_template": SYSTEM_ADMIN_BASE_TEMPLATE,
            }
        )
        return context


class AccountManagementView(SystemAdminView):
    template_name = "bidxchange/system_admin/accounts.html"
    active_section = "accounts"
    page_title = "Contas de usuários"
    page_description = "Gerencie o acesso de usuários ao BidXchange."

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not can_manage_accounts(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        page, page_query_prefix = paginate(self.request, list_product_accounts())
        rows = []
        for account in page.object_list:
            row = {"id": account.pk, "cells": (account.get_full_name(), account.email)}
            if account.is_registration_pending:
                row.update(status="Aguardando confirmação", tone="warning")
            elif account.is_active:
                row.update(
                    status="Ativa",
                    tone="success",
                    operation=AccountStatusForm.DEACTIVATE,
                    label="Desativar conta",
                )
            else:
                row.update(
                    status="Suspensa",
                    tone="danger",
                    operation=AccountStatusForm.ACTIVATE,
                    label="Ativar conta",
                )
            rows.append(row)
        context.update(
            {
                "eyebrow": "Administração",
                "columns": ("Nome", "E-mail"),
                "rows": rows,
                "section_base_template": SYSTEM_ADMIN_BASE_TEMPLATE,
                "page_obj": page,
                "page_query_prefix": page_query_prefix,
                "empty_message": "Nenhuma conta de usuário encontrada.",
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = AccountStatusForm(request.POST)
        if not form.is_valid():
            messages.error(request, "Não foi possível identificar a conta ou a ação.")
            return self.render_to_response(self.get_context_data(), status=400)

        is_active = form.cleaned_data["operation"] == AccountStatusForm.ACTIVATE
        try:
            changed = set_account_active(
                actor=request.user,
                user_id=form.cleaned_data["account"],
                is_active=is_active,
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except User.DoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
            return self.render_to_response(self.get_context_data(), status=400)

        if changed:
            messages.success(
                request, "Conta ativada." if is_active else "Conta desativada."
            )
        else:
            messages.info(request, "A conta já está no estado solicitado.")
        return redirect(request.get_full_path())
