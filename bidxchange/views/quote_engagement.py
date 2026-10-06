"""Favoritos e votações pertencentes ao ciclo de cotações."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization
from bidxchange.forms.quotes import PollForm
from bidxchange.models import Quote
from bidxchange.policies.quotes import can_manage_poll
from bidxchange.routing import workspace_reverse
from bidxchange.selectors import quotes as quote_selector
from bidxchange.services import quotes as quote_service
from bidxchange.views.workspace import SectionView, WorkspaceView


def _redirect_after_favorite_change(request, organization):
    next_url = request.POST.get("next")
    if not next_url or not url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        next_url = workspace_reverse(organization, "favorites")
    return redirect(next_url)


class FavoritesView(SectionView):
    section_base_template = "bidxchange/quotes/base.html"
    active_section = "favorites"
    page_title = "Fornecedores favoritos"
    page_description = "Acompanhe fornecedores salvos pela sua instituição."
    columns = ("Fornecedor", "Categorias", "Avaliação", "Adicionado em")
    empty_message = "Nenhum fornecedor foi favoritado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        favorites = ()
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            favorites = quote_selector.favorite_suppliers_for(membership.organization)
        context["rows"] = tuple(self._row_for(favorite) for favorite in favorites)
        return context

    def _row_for(self, favorite):
        supplier = favorite.supplier
        name = supplier.trade_name or supplier.legal_name
        return {
            "cells": (
                name,
                ", ".join(
                    item.category.name for item in supplier.supplier_categories.all()
                )
                or "Sem categorias",
                f"{favorite.rating:.1f} de 5" if favorite.rating else "Sem avaliação",
                f"{favorite.created_at:%d/%m/%Y}",
            ),
            "status": "Verificado" if supplier.is_verified else "Cadastrado",
            "tone": "success" if supplier.is_verified else "neutral",
            "action": {
                "url": self.workspace_reverse(
                    "favorite-remove", kwargs={"supplier_id": supplier.pk}
                ),
                "label": "Desfavoritar",
                "aria_label": f"Remover {name} dos favoritos",
            },
        }


class FavoriteToggleView(LoginRequiredMixin, View):
    def post(self, request, supplier_id):
        membership = get_active_membership(request)
        if (
            not membership
            or membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        try:
            supplier = quote_selector.get_active_supplier(supplier_id)
        except Organization.DoesNotExist as exc:
            raise Http404 from exc
        created = quote_service.toggle_favorite(
            institution=membership.organization,
            supplier=supplier,
            actor=request.user,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(
            request,
            (
                "Fornecedor adicionado aos favoritos."
                if created
                else "Fornecedor removido dos favoritos."
            ),
        )
        return _redirect_after_favorite_change(request, membership.organization)


class FavoriteRemoveView(LoginRequiredMixin, View):
    """Remova um favorito sem recriá-lo caso a página esteja desatualizada."""

    def post(self, request, supplier_id):
        membership = get_active_membership(request)
        if (
            not membership
            or membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        removed = quote_service.remove_favorite(
            institution=membership.organization,
            supplier_id=supplier_id,
            actor=request.user,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        if removed:
            messages.success(request, "Fornecedor removido dos favoritos.")
        else:
            messages.info(request, "Este fornecedor já não estava nos favoritos.")
        return _redirect_after_favorite_change(request, membership.organization)


class VotesView(SectionView):
    section_base_template = "bidxchange/quotes/base.html"
    active_section = "votes"
    page_title = "Votações internas"
    page_description = "Acompanhe decisões internas vinculadas a cotações."
    columns = ("Cotação", "Votação", "Participantes", "Prazo")
    empty_message = "Nenhuma votação interna foi criada."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        polls = ()
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            polls = quote_selector.polls_for(membership.organization)
        context["rows"] = tuple(
            {
                "cells": (
                    poll.quote.title,
                    poll.title,
                    str(poll.participant_count),
                    timezone.localtime(poll.closes_at).strftime("%d/%m/%Y %H:%M"),
                ),
                "status": poll.effective_status_label,
                "tone": "primary" if poll.is_open else "neutral",
                "url": self.workspace_reverse(
                    "poll-detail", kwargs={"poll_id": poll.pk}
                ),
            }
            for poll in polls
        )
        return context


class PollCreateView(WorkspaceView):
    template_name = "bidxchange/quotes/poll_form.html"
    active_section = "votes"
    page_title = "Nova votação interna"
    page_description = "Convide a equipe para avaliar as propostas atuais."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        try:
            self.quote = quote_selector.get_pollable_quote(
                quote_id=self.kwargs["quote_id"],
                institution=(self.membership.organization if self.membership else None),
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        except ValueError as exc:
            raise PermissionDenied from exc
        if not can_manage_poll(self.membership, self.quote):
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
                    PollForm(
                        organization=self.membership.organization,
                        initial={"title": self.quote.title},
                    ),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = PollForm(request.POST, organization=self.membership.organization)
        if not form.is_valid():
            self.poll_form = form
            return self.render_to_response(self.get_context_data())
        poll = quote_service.create_poll(
            validated_data=form.cleaned_data,
            quote=self.quote,
            participants=form.cleaned_data["participants"],
            actor=request.user,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(request, "Votação interna criada.")
        return redirect(
            self.workspace_reverse("poll-detail", kwargs={"poll_id": poll.pk})
        )


class PollDetailView(WorkspaceView):
    template_name = "bidxchange/quotes/poll_detail.html"
    active_section = "votes"
    page_title = "Votação interna"
    page_description = "Escolha uma proposta e acompanhe o resultado da equipe."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if not self.membership:
            raise PermissionDenied
        try:
            self.poll, self.participant = quote_selector.get_poll_for_membership(
                poll_id=self.kwargs["poll_id"],
                membership=self.membership,
            )
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        detail_state = quote_selector.get_poll_detail_state(
            poll=self.poll,
            participant=self.participant,
        )
        context.update(
            {
                "poll": self.poll,
                "options": detail_state["options"],
                "participant": self.participant,
                "current_vote": detail_state["current_vote"],
                "can_vote": bool(self.participant and self.poll.is_open),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        if not (self.participant and self.poll.is_open):
            raise PermissionDenied
        try:
            option = quote_selector.get_poll_option(
                option_id=request.POST.get("option"),
                poll=self.poll,
            )
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
        quote_service.cast_poll_vote(
            poll=self.poll,
            participant=self.participant,
            option=option,
            actor=request.user,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(request, "Voto registrado.")
        return redirect(
            self.workspace_reverse("poll-detail", kwargs={"poll_id": self.poll.pk})
        )
