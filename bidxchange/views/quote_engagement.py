"""Favoritos e votações pertencentes ao ciclo de cotações."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization
from bidxchange.forms.quotes import PollForm
from bidxchange.models import (
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
)
from bidxchange.policies.quotes import can_manage_poll
from bidxchange.routing import workspace_reverse
from bidxchange.selectors.quotes import favorite_suppliers_for, polls_for
from bidxchange.services.quotes import cast_poll_vote, create_poll, toggle_favorite
from bidxchange.views.workspace import SectionView, WorkspaceView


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
            favorites = favorite_suppliers_for(membership.organization)
        context["rows"] = tuple(
            {
                "cells": (
                    favorite.supplier.trade_name or favorite.supplier.legal_name,
                    ", ".join(
                        item.category.name
                        for item in favorite.supplier.supplier_categories.all()
                    )
                    or "Sem categorias",
                    (
                        f"{favorite.rating:.1f} de 5"
                        if favorite.rating
                        else "Sem avaliação"
                    ),
                    f"{favorite.created_at:%d/%m/%Y}",
                ),
                "status": (
                    "Verificado" if favorite.supplier.is_verified else "Cadastrado"
                ),
                "tone": "success" if favorite.supplier.is_verified else "neutral",
            }
            for favorite in favorites
        )
        return context


class FavoriteToggleView(LoginRequiredMixin, View):
    def post(self, request, supplier_id):
        membership = get_active_membership(request)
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
        created = toggle_favorite(
            institution=membership.organization,
            supplier=supplier,
            actor=request.user,
            request=request,
        )
        messages.success(
            request,
            (
                "Fornecedor adicionado aos favoritos."
                if created
                else "Fornecedor removido dos favoritos."
            ),
        )
        next_url = request.POST.get("next")
        if not next_url or not url_has_allowed_host_and_scheme(
            next_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            next_url = workspace_reverse(membership.organization, "favorites")
        return redirect(next_url)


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
            polls = polls_for(membership.organization)
        context["rows"] = tuple(
            {
                "cells": (
                    poll.quote.title,
                    poll.title,
                    str(poll.participants.count()),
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
        self.quote = get_object_or_404(
            Quote,
            pk=self.kwargs["quote_id"],
            institution=(self.membership.organization if self.membership else None),
            status=Quote.Status.OPEN,
        )
        if not can_manage_poll(self.membership, self.quote):
            raise PermissionDenied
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
        poll = create_poll(
            poll=form.save(commit=False),
            quote=self.quote,
            participants=form.cleaned_data["participants"],
            actor=request.user,
            request=request,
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
        cast_poll_vote(
            poll=self.poll,
            participant=self.participant,
            option=option,
            actor=request.user,
            request=request,
        )
        messages.success(request, "Voto registrado.")
        return redirect(
            self.workspace_reverse("poll-detail", kwargs={"poll_id": self.poll.pk})
        )
