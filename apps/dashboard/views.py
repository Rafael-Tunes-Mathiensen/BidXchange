"""Painel autenticado alimentado pelo estado real da organizacao."""

from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Organization, OrganizationMembership
from apps.core.mixins import WorkspaceView
from apps.proposals.models import Proposal
from apps.quotes.models import Quote


class DashboardView(WorkspaceView):
    template_name = "dashboard/index.html"
    active_section = "dashboard"
    page_title = "Visão geral"
    page_description = "Acompanhe prazos, propostas e decisões da sua organização."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = context.get("workspace_membership")
        metrics = []
        priorities = []
        recent_quotes = []
        can_create_quote = False

        if membership:
            organization = membership.organization
            if organization.kind == Organization.Kind.INSTITUTION:
                quotes = Quote.objects.filter(institution=organization)
                open_quotes = quotes.filter(
                    status=Quote.Status.OPEN,
                    closes_at__gt=timezone.now(),
                )
                proposal_count = Proposal.objects.filter(
                    quote__institution=organization,
                    status__in=[Proposal.Status.ACTIVE, Proposal.Status.SELECTED],
                ).count()
                metrics = (
                    {
                        "label": "Cotações abertas",
                        "value": str(open_quotes.count()),
                        "detail": "recebendo propostas agora",
                    },
                    {
                        "label": "Propostas recebidas",
                        "value": str(proposal_count),
                        "detail": "ofertas atuais e selecionadas",
                    },
                    {
                        "label": "Negociações concluídas",
                        "value": str(
                            quotes.filter(
                                status=Quote.Status.CLOSED_WITH_WINNER
                            ).count()
                        ),
                        "detail": "com fornecedor escolhido",
                    },
                )
                can_create_quote = membership.role in {
                    OrganizationMembership.Role.OWNER,
                    OrganizationMembership.Role.REQUESTER,
                }
                source_quotes = quotes.annotate(
                    offer_count=Count(
                        "proposals",
                        filter=Q(proposals__status=Proposal.Status.ACTIVE),
                    )
                ).select_related("category")[:5]
                priorities = tuple(
                    {
                        "title": f"Revisar {quote.title}",
                        "meta": (
                            f"{quote.offer_count} proposta(s) · encerra "
                            f"{timezone.localtime(quote.closes_at):%d/%m %H:%M}"
                        ),
                        "url": reverse("quotes:detail", kwargs={"quote_id": quote.pk}),
                    }
                    for quote in open_quotes.annotate(
                        offer_count=Count(
                            "proposals",
                            filter=Q(proposals__status=Proposal.Status.ACTIVE),
                        )
                    ).order_by("closes_at")[:4]
                )
            else:
                available_quotes = Quote.objects.filter(
                    status=Quote.Status.OPEN,
                    opens_at__lte=timezone.now(),
                    closes_at__gt=timezone.now(),
                )
                own_proposals = Proposal.objects.filter(supplier=organization)
                metrics = (
                    {
                        "label": "Oportunidades abertas",
                        "value": str(available_quotes.count()),
                        "detail": "cotacoes recebendo propostas",
                    },
                    {
                        "label": "Propostas ativas",
                        "value": str(
                            own_proposals.filter(status=Proposal.Status.ACTIVE).count()
                        ),
                        "detail": "ofertas em avaliacao",
                    },
                    {
                        "label": "Propostas selecionadas",
                        "value": str(
                            own_proposals.filter(
                                status=Proposal.Status.SELECTED
                            ).count()
                        ),
                        "detail": "negociações conquistadas",
                    },
                )
                source_quotes = available_quotes.annotate(
                    offer_count=Count(
                        "proposals",
                        filter=Q(proposals__status=Proposal.Status.ACTIVE),
                    )
                ).select_related("category")[:5]
                priorities = tuple(
                    {
                        "title": f"Avaliar oportunidade: {quote.title}",
                        "meta": (
                            f"Encerra {timezone.localtime(quote.closes_at):%d/%m %H:%M}"
                        ),
                        "url": reverse("quotes:detail", kwargs={"quote_id": quote.pk}),
                    }
                    for quote in available_quotes.order_by("closes_at")[:4]
                )

            recent_quotes = tuple(
                {
                    "title": quote.title,
                    "code": quote.code,
                    "offers": f"{quote.offer_count} proposta(s)",
                    "status": quote.get_status_display(),
                    "tone": "primary" if quote.is_accepting_proposals else "neutral",
                    "url": reverse("quotes:detail", kwargs={"quote_id": quote.pk}),
                }
                for quote in source_quotes
            )

        context.update(
            {
                "today": timezone.localdate(),
                "metrics": metrics,
                "priorities": priorities,
                "recent_quotes": recent_quotes,
                "can_create_quote": can_create_quote,
            }
        )
        return context
