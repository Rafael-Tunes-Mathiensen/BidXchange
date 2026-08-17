"""Canal privado entre a instituicao e o fornecedor selecionado."""

from django.contrib import messages
from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse

from apps.accounts.membership import get_active_membership
from apps.core.mixins import WorkspaceView
from apps.core.models import AuditEvent, Notification

from .forms import MessageForm
from .models import Conversation, Message


class InboxView(WorkspaceView):
    template_name = "chat/inbox.html"
    active_section = "chat"
    page_title = "Mensagens"
    page_description = "Conversas liberadas após a seleção de uma proposta."

    def get_conversations(self):
        if hasattr(self, "_conversation_queryset"):
            return self._conversation_queryset
        membership = get_active_membership(self.request)
        if not membership:
            return Conversation.objects.none()
        organization = membership.organization
        self._conversation_queryset = (
            (
                Conversation.objects.filter(proposal__quote__institution=organization)
                | Conversation.objects.filter(proposal__supplier=organization)
            )
            .select_related(
                "proposal__supplier",
                "proposal__quote__institution",
                "proposal__quote",
            )
            .prefetch_related(
                Prefetch(
                    "messages",
                    queryset=Message.objects.select_related("sender").order_by(
                        "created_at"
                    ),
                    to_attr="prefetched_messages",
                )
            )
        )
        return self._conversation_queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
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
            last_message = (
                conversation.prefetched_messages[-1]
                if conversation.prefetched_messages
                else None
            )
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
        conversation_id = str(self.kwargs["conversation_id"])
        conversation = next(
            (
                item
                for item in self.get_conversations()
                if str(item.pk) == conversation_id
            ),
            None,
        )
        if conversation is None:
            raise Http404
        if conversation.closed_at:
            return conversation
        return conversation

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        conversation = self.get_conversation()
        membership = get_active_membership(self.request)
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
                    "messages": conversation.prefetched_messages,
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
        proposal = conversation.proposal
        sender_membership = get_active_membership(request)
        recipient_organization = (
            proposal.supplier
            if proposal.quote.institution_id == sender_membership.organization_id
            else proposal.quote.institution
        )
        target_url = reverse("chat:thread", kwargs={"conversation_id": conversation.pk})
        recipients = recipient_organization.memberships.filter(
            is_active=True,
            user__is_active=True,
        ).exclude(user=request.user)
        Notification.objects.bulk_create(
            [
                Notification(
                    recipient=membership.user,
                    title="Nova mensagem recebida",
                    description=(
                        f"{request.user.full_name or request.user.email} enviou uma "
                        f"mensagem sobre {proposal.quote.title}."
                    ),
                    kind="message.sent",
                    target_url=target_url,
                )
                for membership in recipients
            ]
        )
        AuditEvent.objects.create(
            actor=request.user,
            action="message.sent",
            target_type="chat.Conversation",
            target_id=str(conversation.pk),
        )
        messages.success(request, "Mensagem enviada.")
        return redirect("chat:thread", conversation_id=conversation.pk)
