"""Área exclusiva da equipe BidXchange: chamados e relatórios."""

import csv
import uuid

from django.contrib import messages
from django.core.exceptions import (
    ObjectDoesNotExist,
    PermissionDenied,
    ValidationError,
)
from django.forms.models import model_to_dict
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.cache import add_never_cache_headers

from accounts.models import Organization, User
from accounts.policies import can_manage_accounts
from accounts.selectors import list_product_accounts
from accounts.services.administration import set_account_active
from bidxchange.forms.core import (
    AccountStatusForm,
    AdminReportFilterForm,
    CategoryRequestReviewForm,
    SupportAnswerForm,
)
from bidxchange.models import AdministrativeReport, SupportRequest, normalize_multiline
from bidxchange.selectors import core as core_selectors
from bidxchange.selectors import directory as directory_selectors
from bidxchange.selectors.reports import (
    REPORT_SUBJECTS,
    get_report_counts,
    get_report_rows,
    list_saved_reports,
)
from bidxchange.services import core as core_service
from bidxchange.services.audit import record_audit
from bidxchange.services.reports import (
    load_report_preview,
    save_report_preview,
    sign_report_preview,
)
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


def report_csv_response(snapshot):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response.headers["Content-Disposition"] = (
        'attachment; filename="relatorio-administrativo.csv"'
    )
    add_never_cache_headers(response)
    # A marca UTF-8 permite que planilhas reconheçam os acentos ao abrir o arquivo.
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(
        (
            "Assunto",
            "Criado a partir de",
            "Criado até",
            "Gerado em",
            "Filtro de situação",
            "Situação",
            "Quantidade",
        )
    )
    metadata = (
        snapshot["subject_label"],
        snapshot["period_start"],
        snapshot["period_end"],
        snapshot["generated_at"],
        snapshot["status_label"],
    )
    writer.writerows((*metadata, label, count) for label, count in snapshot["counts"])
    return response


class ReportsView(SystemAdminView):
    template_name = "bidxchange/system_admin/reports.html"
    active_section = "reports"
    page_title = "Relatórios e auditoria"
    page_description = "Consulte indicadores atuais e gere relatórios por assunto."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["report_subjects"] = REPORT_SUBJECTS
        if "assunto" not in self.request.GET:
            context["rows"] = get_report_rows()
            return context

        form = AdminReportFilterForm(self.request.GET)
        subject = self.request.GET.get("assunto")
        context.update(
            report_form=form,
            report_subject=subject,
            report_label=dict(REPORT_SUBJECTS).get(subject),
        )
        if form.is_valid():
            filters = form.cleaned_data
            generated_at = timezone.now()
            counts = get_report_counts(
                subject=filters["assunto"],
                start=filters["inicio"],
                end=filters["fim"],
                status=filters["situacao"],
                now=generated_at,
            )
            context.update(
                report_counts=counts,
                report_total=sum(count for _, count in counts),
                preview_token=sign_report_preview(
                    actor=self.request.user,
                    filters=filters,
                    generated_at=generated_at,
                    counts=counts,
                ),
            )
        return context

    def post(self, request, *args, **kwargs):
        preview_token = request.POST.get("preview_token", "")
        if request.POST.get("export_csv") == "1":
            try:
                snapshot = load_report_preview(
                    actor=request.user, preview_token=preview_token
                )
            except ValidationError:
                return self.render_to_response(
                    self.get_context_data(
                        report_error="Gere o relatório novamente antes de exportá-lo."
                    ),
                    status=400,
                )
            return report_csv_response(snapshot)

        try:
            report = save_report_preview(
                actor=request.user, preview_token=preview_token
            )
        except ValidationError as exc:
            return self.render_to_response(
                self.get_context_data(report_error=exc.message), status=400
            )
        messages.success(request, "Relatório salvo no histórico.")
        return redirect("core:admin-report-detail", report_id=report.pk)


class ReportHistoryView(SystemAdminView):
    template_name = "bidxchange/system_admin/report_history.html"
    active_section = "reports"
    page_title = "Histórico de relatórios"
    page_description = "Consulte os resultados preservados dos relatórios salvos."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        subject = self.request.GET.get("assunto", "")
        if subject not in dict(REPORT_SUBJECTS):
            subject = ""
        page_obj, page_query_prefix = paginate(
            self.request, list_saved_reports(subject)
        )
        context.update(
            report_subject=subject,
            report_subjects=REPORT_SUBJECTS,
            page_obj=page_obj,
            page_query_prefix=page_query_prefix,
        )
        return context


class ReportDetailView(SystemAdminView):
    template_name = "bidxchange/system_admin/report_detail.html"
    active_section = "reports"
    page_title = "Relatório salvo"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["report"] = get_object_or_404(
            AdministrativeReport, pk=self.kwargs["report_id"]
        )
        return context


class ReportExportView(SystemAdminView):
    def get(self, request, *args, **kwargs):
        report = get_object_or_404(AdministrativeReport, pk=self.kwargs["report_id"])
        snapshot = model_to_dict(report)
        snapshot["generated_at"] = report.generated_at.isoformat()
        return report_csv_response(snapshot)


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


class DirectoryAccessMixin:
    """Consulta restrita à equipe que pode gerenciar contas."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not can_manage_accounts(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class DirectoryView(DirectoryAccessMixin, SystemAdminView):
    template_name = "bidxchange/system_admin/directory.html"
    active_section = "directory"
    page_title = "Usuários e organizações"
    page_description = (
        "Busque contas e organizações e consulte vínculos e histórico de ações."
    )

    SCOPES = (
        ("", "Usuários e organizações"),
        ("usuarios", "Usuários"),
        ("organizacoes", "Organizações"),
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET
        query = params.get("q", "").strip()[:150]
        scope = params.get("escopo", "")
        if scope not in dict(self.SCOPES):
            scope = ""
        status = params.get("situacao", "")
        if status not in dict(directory_selectors.USER_STATUS_CHOICES):
            status = ""
        kind = params.get("tipo", "")
        if kind not in Organization.Kind.values:
            kind = ""
        active = params.get("ativa", "")
        if active not in {"1", "0"}:
            active = ""
        users = organizations = None
        users_query = organizations_query = ""
        if scope != "organizacoes":
            users, users_query = paginate(
                self.request,
                directory_selectors.search_users(query=query, status=status),
                page_param="pagina_usuarios",
            )
            for user in users.object_list:
                status_key = directory_selectors.user_status(user)
                user.status_label = dict(directory_selectors.USER_STATUS_CHOICES)[
                    status_key
                ]
                user.status_tone = {
                    "ativo": "success",
                    "pendente": "warning",
                    "suspenso": "danger",
                }[status_key]
        if scope != "usuarios":
            organizations, organizations_query = paginate(
                self.request,
                directory_selectors.search_organizations(
                    query=query, kind=kind, active=active
                ),
                page_param="pagina_organizacoes",
            )
        context.update(
            {
                "query": query,
                "scope": scope,
                "scope_choices": self.SCOPES,
                "status_filter": status,
                "status_choices": directory_selectors.USER_STATUS_CHOICES,
                "kind_filter": kind,
                "kind_choices": Organization.Kind.choices,
                "active_filter": active,
                "users_page": users,
                "organizations_page": organizations,
                "users_query": users_query,
                "organizations_query": organizations_query,
            }
        )
        return context


class DirectoryDetailView(DirectoryAccessMixin, SystemAdminView):
    active_section = "directory"
    target_type = ""

    def load(self, pk):
        raise NotImplementedError

    def get(self, request, *args, **kwargs):
        try:
            self.overview = self.load(kwargs["pk"])
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
        record_audit(
            actor=request.user,
            action="admin.directory_viewed",
            target_type=self.target_type,
            target_id=kwargs["pk"],
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        return super().get(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(self.overview)
        return context


class DirectoryUserView(DirectoryDetailView):
    template_name = "bidxchange/system_admin/directory_user.html"
    page_title = "Consulta de usuário"
    target_type = "accounts.User"

    def load(self, pk):
        overview = directory_selectors.get_user_overview(pk)
        user = overview["account"]
        status_key = directory_selectors.user_status(user)
        overview["status_label"] = dict(directory_selectors.USER_STATUS_CHOICES)[
            status_key
        ]
        return overview


class DirectoryOrganizationView(DirectoryDetailView):
    template_name = "bidxchange/system_admin/directory_organization.html"
    page_title = "Consulta de organização"
    target_type = "accounts.Organization"

    def load(self, pk):
        return directory_selectors.get_organization_overview(pk)
