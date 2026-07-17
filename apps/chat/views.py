"""Canal privado entre a instituicao e o fornecedor selecionado."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse

from apps.core.mixins import WorkspaceView
from apps.core.models import AuditEvent

from .forms import MessageForm
from .models import Conversation


def get_membership(user):
    return (
        user.organization_memberships.filter(
            is_active=True,
            organization__is_active=True,
        )
        .select_related("organization")
        .order_by("organization__legal_name")
        .first()
    )


class InboxView(WorkspaceView):
    template_name = "chat/inbox.html"
    active_section = "chat"
    page_title = "Mensagens"
    page_description = "Conversas liberadas após a seleção de uma proposta."

    def get_conversations(self):
        membership = get_membership(self.request.user)
        if not membership:
            return Conversation.objects.none()
        organization = membership.organization
        return (
            (
                Conversation.objects.filter(proposal__quote__institution=organization)
                | Conversation.objects.filter(proposal__supplier=organization)
            )
            .select_related(
                "proposal__supplier",
                "proposal__quote__institution",
                "proposal__quote",
            )
            .prefetch_related("messages__sender")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_membership(self.request.user)
        organization = membership.organization if membership else None
        conversations = self.get_conversations()
        threads = []
        for conversation in conversations:
            proposal = conversation.proposal
            counterpart = (
                proposal.supplier
                if proposal.quote.institution_id == getattr(organization, "id", None)
                else proposal.quote.institution
            )
            last_message = conversation.messages.last()
            threads.append(
                {
                    "id": conversation.pk,
                    "name": str(counterpart),
                    "subject": f"{proposal.quote.code} · {proposal.quote.title}",
                    "preview": (
                        last_message.content[:90]
                        if last_message
                        else "Conversa liberada. Envie a primeira mensagem."
                    ),
                    "time": last_message.created_at
                    if last_message
                    else conversation.created_at,
                    "url": reverse(
                        "chat:thread", kwargs={"conversation_id": conversation.pk}
                    ),
                }
            )
        context.update(
            {
                "threads": threads,
                "selected_thread": None,
                "message_form": MessageForm(),
            }
        )
        return context


class ThreadView(InboxView):
    def get_conversation(self):
        conversation = get_object_or_404(
            self.get_conversations(),
            pk=self.kwargs["conversation_id"],
        )
        if conversation.closed_at:
            return conversation
        return conversation

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        conversation = self.get_conversation()
        membership = get_membership(self.request.user)
        organization = membership.organization
        proposal = conversation.proposal
        counterpart = (
            proposal.supplier
            if proposal.quote.institution_id == organization.id
            else proposal.quote.institution
        )
        context.update(
            {
                "selected_thread": {
                    "id": conversation.pk,
                    "name": str(counterpart),
                    "subject": f"{proposal.quote.code} · {proposal.quote.title}",
                    "messages": conversation.messages.select_related("sender"),
                    "closed": bool(conversation.closed_at),
                },
                "message_form": getattr(self, "message_form", MessageForm()),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        conversation = self.get_conversation()
        if conversation.closed_at:
            raise Http404
        form = MessageForm(request.POST)
        if not form.is_valid():
            self.message_form = form
            return self.render_to_response(self.get_context_data())

        message = form.save(commit=False)
        message.conversation = conversation
        message.sender = request.user
        message.full_clean()
        message.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="message.sent",
            target_type="chat.Conversation",
            target_id=str(conversation.pk),
        )
        messages.success(request, "Mensagem enviada.")
        return redirect("chat:thread", conversation_id=conversation.pk)
