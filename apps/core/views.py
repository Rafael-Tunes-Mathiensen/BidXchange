"""Views publicas e fluxos transversais persistentes do BidXchange."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import DatabaseError, connection, transaction
from django.db.models import Avg, Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from apps.accounts.membership import get_active_membership
from apps.accounts.models import Organization, OrganizationMembership
from apps.proposals.forms import SupplierReviewForm
from apps.proposals.models import Proposal, SupplierReview
from apps.quotes.models import (
    FavoriteSupplier,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Quote,
)

from .forms import PollForm, SupportRequestForm
from .mixins import StaffWorkspaceView, WorkspaceView
from .models import AuditEvent, Notification, SupportRequest


def page_not_found(request, exception=None):
    """Renderize uma recuperacao de rota segura e coerente com a plataforma."""
    return render(
        request,
        "404.html",
        {"requested_path": request.path},
        status=404,
    )


def permission_denied(request, exception=None):
    """Render a useful, branded response for authorization failures."""

    return render(request, "403.html", status=403)


def server_error(request):
    """Render a minimal error page without leaking exception details."""

    return render(request, "500.html", status=500)


def get_membership(request):
    return get_active_membership(request)


class HomeView(TemplateView):
    template_name = "core/home.html"


class PublicSupportView(TemplateView):
    template_name = "core/support_public.html"


class SystemStatusView(TemplateView):
    template_name = "core/system_status.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            available = False
        else:
            available = True
        context["system_available"] = available
        return context


class SectionView(WorkspaceView):
    template_name = "workspace/section.html"
    eyebrow = "Área de trabalho"
    primary_label = ""
    primary_url_name = ""
    columns = ()
    rows = ()
    empty_message = "Nenhum registro encontrado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": self.eyebrow,
                "primary_label": self.primary_label,
                "primary_url_name": self.primary_url_name,
                "columns": self.columns,
                "rows": self.rows,
                "empty_message": self.empty_message,
                "is_demonstrative": False,
            }
        )
        return context


class FavoritesView(SectionView):
    active_section = "favorites"
    page_title = "Fornecedores favoritos"
    page_description = "Acompanhe fornecedores salvos pela sua instituição."
    columns = ("Fornecedor", "Categorias", "Avaliação", "Adicionado em")
    empty_message = "Nenhum fornecedor foi favoritado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_membership(self.request)
        favorites = FavoriteSupplier.objects.none()
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            favorites = (
                FavoriteSupplier.objects.filter(institution=membership.organization)
                .select_related("supplier")
                .prefetch_related("supplier__supplier_categories__category")
                .annotate(rating=Avg("supplier__reviews_received__rating"))
            )
        context["rows"] = tuple(
            {
                "cells": (
                    favorite.supplier.trade_name or favorite.supplier.legal_name,
                    ", ".join(
                        supplier_category.category.name
                        for supplier_category in (
                            favorite.supplier.supplier_categories.all()
                        )
                    )
                    or "Sem categorias",
                    f"{favorite.rating:.1f} de 5"
                    if favorite.rating
                    else "Sem avaliação",
                    f"{favorite.created_at:%d/%m/%Y}",
                ),
                "status": "Verificado"
                if favorite.supplier.is_verified
                else "Cadastrado",
                "tone": "success" if favorite.supplier.is_verified else "neutral",
            }
            for favorite in favorites
        )
        return context


class FavoriteToggleView(LoginRequiredMixin, View):
    def post(self, request, supplier_id):
        membership = get_membership(request)
        if (
            not membership
            or membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        supplier = get_object_or_404(
            Organization,
            pk=supplier_id,
            kind=Organization.Kind.SUPPLIER,
            is_active=True,
        )
        favorite, created = FavoriteSupplier.objects.get_or_create(
            institution=membership.organization,
            supplier=supplier,
            defaults={"created_by": request.user},
        )
        if not created:
            favorite.delete()
        AuditEvent.objects.create(
            actor=request.user,
            action="supplier.favorite_added"
            if created
            else "supplier.favorite_removed",
            target_type="accounts.Organization",
            target_id=str(supplier.pk),
        )
        messages.success(
            request,
            "Fornecedor adicionado aos favoritos."
            if created
            else "Fornecedor removido dos favoritos.",
        )
        next_url = request.POST.get("next")
        if not next_url or not url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            next_url = reverse("core:favorites")
        return redirect(next_url)


class RatingsView(SectionView):
    active_section = "ratings"
    page_title = "Avaliações"
    page_description = "Registre e consulte a experiência após cada negociação."
    columns = ("Cotação", "Fornecedor", "Nota", "Situação")
    empty_message = "Nenhuma negociação concluída para avaliar."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_membership(self.request)
        rows = []
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            quotes = Quote.objects.filter(
                institution=membership.organization,
                status=Quote.Status.CLOSED_WITH_WINNER,
                winning_proposal__isnull=False,
            ).select_related("winning_proposal__supplier")
            reviews = {
                review.quote_id: review
                for review in SupplierReview.objects.filter(quote__in=quotes)
            }
            for quote in quotes:
                review = reviews.get(quote.pk)
                rows.append(
                    {
                        "cells": (
                            quote.title,
                            str(quote.winning_proposal.supplier),
                            f"{review.rating} de 5" if review else "-",
                            "Avaliada" if review else "Aguardando avaliação",
                        ),
                        "status": "Concluida" if review else "Pendente",
                        "tone": "success" if review else "warning",
                        "url": reverse(
                            "core:rating-create", kwargs={"quote_id": quote.pk}
                        ),
                    }
                )
        elif membership:
            reviews = SupplierReview.objects.filter(
                supplier=membership.organization
            ).select_related("quote")
            rows = [
                {
                    "cells": (
                        review.quote.title,
                        str(review.supplier),
                        f"{review.rating} de 5",
                        f"Recebida em {review.created_at:%d/%m/%Y}",
                    ),
                    "status": "Recebida",
                    "tone": "success",
                }
                for review in reviews
            ]
        context["rows"] = tuple(rows)
        return context


class RatingCreateView(WorkspaceView):
    template_name = "core/review_form.html"
    active_section = "ratings"
    page_title = "Avaliar fornecedor"
    page_description = "Registre a experiência da negociação concluída."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_membership(request)
        if not self.membership or self.membership.role not in {
            OrganizationMembership.Role.OWNER,
            OrganizationMembership.Role.APPROVER,
        }:
            raise PermissionDenied
        self.quote = get_object_or_404(
            Quote.objects.select_related("winning_proposal__supplier"),
            pk=self.kwargs["quote_id"],
            institution=self.membership.organization,
            status=Quote.Status.CLOSED_WITH_WINNER,
            winning_proposal__isnull=False,
        )
        self.review = SupplierReview.objects.filter(quote=self.quote).first()
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "quote": self.quote,
                "review_form": getattr(
                    self,
                    "review_form",
                    SupplierReviewForm(instance=self.review),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = SupplierReviewForm(request.POST, instance=self.review)
        if not form.is_valid():
            self.review_form = form
            return self.render_to_response(self.get_context_data())
        review = form.save(commit=False)
        review.quote = self.quote
        review.supplier = self.quote.winning_proposal.supplier
        review.evaluator = request.user
        review.full_clean()
        review.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="supplier.reviewed",
            target_type="accounts.Organization",
            target_id=str(review.supplier_id),
            metadata={"quote_id": str(self.quote.pk), "rating": review.rating},
        )
        messages.success(request, "Avaliação salva.")
        return redirect("core:ratings")


class NotificationsView(WorkspaceView):
    template_name = "core/notifications.html"
    active_section = "notifications"
    page_title = "Notificações"
    page_description = "Atualizações importantes de cotações, propostas e equipe."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_membership(self.request)
        organization = membership.organization if membership else None
        notifications = (
            Notification.objects.filter(
                Q(recipient=self.request.user) | Q(organization=organization)
            ).distinct()
            if organization
            else Notification.objects.filter(recipient=self.request.user)
        )
        context.update(
            {
                "notifications": notifications,
            }
        )
        return context


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    def post(self, request):
        membership = get_membership(request)
        organization = membership.organization if membership else None
        query = Q(recipient=request.user)
        if organization:
            query |= Q(organization=organization)
        Notification.objects.filter(query, read_at__isnull=True).update(
            read_at=timezone.now()
        )
        messages.success(request, "Notificações marcadas como lidas.")
        return redirect("core:notifications")


class NotificationOpenView(LoginRequiredMixin, View):
    """Abra uma notificação autorizada e registre a leitura no mesmo clique."""

    def get(self, request, notification_id):
        membership = get_membership(request)
        query = Q(recipient=request.user)
        if membership:
            query |= Q(organization=membership.organization)
        notification = get_object_or_404(Notification, query, pk=notification_id)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at", "updated_at"])

        target_url = notification.target_url
        if not target_url or not url_has_allowed_host_and_scheme(
            target_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            target_url = reverse("core:notifications")
        return redirect(target_url)


class VotesView(SectionView):
    active_section = "votes"
    page_title = "Votações internas"
    page_description = "Acompanhe decisões internas vinculadas a cotações."
    columns = ("Cotação", "Votação", "Participantes", "Prazo")
    empty_message = "Nenhuma votacao interna foi criada."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_membership(self.request)
        polls = InternalPoll.objects.none()
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            polls = (
                InternalPoll.objects.filter(quote__institution=membership.organization)
                .select_related("quote")
                .prefetch_related("participants")
            )
        context["rows"] = tuple(
            {
                "cells": (
                    poll.quote.title,
                    poll.title,
                    str(poll.participants.count()),
                    f"{timezone.localtime(poll.closes_at):%d/%m/%Y %H:%M}",
                ),
                "status": poll.effective_status_label,
                "tone": "primary" if poll.is_open else "neutral",
                "url": reverse("core:poll-detail", kwargs={"poll_id": poll.pk}),
            }
            for poll in polls
        )
        return context


class PollCreateView(WorkspaceView):
    template_name = "core/poll_form.html"
    active_section = "votes"
    page_title = "Nova votação interna"
    page_description = "Convide a equipe para avaliar as propostas atuais."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_membership(request)
        if not self.membership or self.membership.role not in {
            OrganizationMembership.Role.OWNER,
            OrganizationMembership.Role.APPROVER,
        }:
            raise PermissionDenied
        self.quote = get_object_or_404(
            Quote,
            pk=self.kwargs["quote_id"],
            institution=self.membership.organization,
            status=Quote.Status.OPEN,
        )
        if not self.quote.proposals.filter(status=Proposal.Status.ACTIVE).exists():
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "quote": self.quote,
                "poll_form": getattr(
                    self,
                    "poll_form",
                    PollForm(organization=self.membership.organization),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = PollForm(request.POST, organization=self.membership.organization)
        if not form.is_valid():
            self.poll_form = form
            return self.render_to_response(self.get_context_data())

        with transaction.atomic():
            poll = form.save(commit=False)
            poll.quote = self.quote
            poll.created_by = request.user
            poll.status = InternalPoll.Status.OPEN
            poll.full_clean()
            poll.save()
            PollOption.objects.bulk_create(
                [
                    PollOption(
                        poll=poll,
                        label=str(proposal.supplier),
                        proposal=proposal,
                    )
                    for proposal in self.quote.proposals.filter(
                        status=Proposal.Status.ACTIVE
                    ).select_related("supplier")
                ]
            )
            PollParticipant.objects.bulk_create(
                [
                    PollParticipant(poll=poll, membership=membership)
                    for membership in form.cleaned_data["participants"]
                ]
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="poll.created",
                target_type="quotes.InternalPoll",
                target_id=str(poll.pk),
                metadata={"quote_id": str(self.quote.pk)},
            )

        messages.success(request, "Votação interna criada.")
        return redirect("core:poll-detail", poll_id=poll.pk)


class PollDetailView(WorkspaceView):
    template_name = "core/poll_detail.html"
    active_section = "votes"
    page_title = "Votação interna"
    page_description = "Escolha uma proposta e acompanhe o resultado da equipe."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_membership(request)
        if not self.membership:
            raise PermissionDenied
        self.poll = get_object_or_404(
            InternalPoll.objects.select_related("quote"),
            pk=self.kwargs["poll_id"],
            quote__institution=self.membership.organization,
        )
        self.participant = PollParticipant.objects.filter(
            poll=self.poll,
            membership=self.membership,
        ).first()
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        options = self.poll.options.select_related("proposal__supplier").annotate(
            vote_count=Count("votes")
        )
        current_vote = (
            PollVote.objects.filter(participant=self.participant).first()
            if self.participant
            else None
        )
        context.update(
            {
                "poll": self.poll,
                "options": options,
                "participant": self.participant,
                "current_vote": current_vote,
                "can_vote": bool(self.participant and self.poll.is_open),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        if not (self.participant and self.poll.is_open):
            raise PermissionDenied
        option = get_object_or_404(
            PollOption,
            pk=request.POST.get("option"),
            poll=self.poll,
        )
        PollVote.objects.update_or_create(
            participant=self.participant,
            defaults={"option": option},
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="poll.voted",
            target_type="quotes.InternalPoll",
            target_id=str(self.poll.pk),
        )
        messages.success(request, "Voto registrado.")
        return redirect("core:poll-detail", poll_id=self.poll.pk)


class SupportView(WorkspaceView):
    template_name = "core/support.html"
    active_section = "support"
    page_title = "Suporte"
    page_description = "Registre e acompanhe solicitações de suporte."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "support_requests": SupportRequest.objects.filter(
                    requester=self.request.user
                ),
                "support_form": getattr(
                    self,
                    "support_form",
                    SupportRequestForm(
                        initial={"response_email": self.request.user.email}
                    ),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = SupportRequestForm(request.POST)
        if not form.is_valid():
            self.support_form = form
            return self.render_to_response(self.get_context_data())
        support_request = form.save(commit=False)
        support_request.requester = request.user
        support_request.save()
        messages.success(request, "Solicitacao de suporte registrada.")
        return redirect("core:support-requests")


class ReportsView(StaffWorkspaceView):
    template_name = "workspace/section.html"
    active_section = "reports"
    page_title = "Relatórios e auditoria"
    page_description = "Indicadores administrativos calculados em tempo real."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Administracao",
                "primary_label": "Abrir Django Admin",
                "primary_url": reverse("admin:index"),
                "columns": ("Indicador", "Valor", "Atualizacao", "Fonte"),
                "rows": (
                    {
                        "cells": (
                            "Organizacoes ativas",
                            str(Organization.objects.filter(is_active=True).count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Cotacoes abertas",
                            str(Quote.objects.filter(status=Quote.Status.OPEN).count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Eventos de auditoria",
                            str(AuditEvent.objects.count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                ),
                "is_demonstrative": False,
            }
        )
        return context


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
