"""Canal privado entre a instituição e o fornecedor selecionado."""

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect

from accounts.membership import get_active_membership
from bidxchange.forms.chat import MessageForm
from bidxchange.selectors.chat import (
    CONVERSATION_PAGE_SIZE,
    MESSAGE_PAGE_SIZE,
    conversations_for,
    cursor_for,
    find_conversation,
    messages_for,
)
from bidxchange.services import chat as chat_service
from bidxchange.views.workspace import WorkspaceView


class InboxView(WorkspaceView):
    template_name = "bidxchange/chat/inbox.html"
    active_section = "chat"
    page_title = "Mensagens"
    page_description = "Conversas liberadas após a seleção de uma proposta."

    def get_conversations(self):
        membership = get_active_membership(self.request)
        if membership is None:
            return []
        return list(
            conversations_for(
                membership.organization,
                cursor=self.request.GET.get("cursor"),
            )
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        organization = membership.organization if membership else None
        conversations = self.get_conversations()
        has_more_conversations = len(conversations) > CONVERSATION_PAGE_SIZE
        if has_more_conversations:
            conversations.pop()
        threads = []
        for conversation in conversations:
            proposal = conversation.proposal
            counterpart = (
                proposal.supplier
                if proposal.quote.institution_id == getattr(organization, "id", None)
                else proposal.quote.institution
            )
            threads.append(
                {
                    "id": conversation.pk,
                    "name": str(counterpart),
                    "subject": f"{proposal.quote.code} · {proposal.quote.title}",
                    "preview": conversation.latest_message_content[:90]
                    if conversation.latest_message_content
                    else "Conversa liberada. Envie a primeira mensagem.",
                    "time": conversation.latest_message_created_at
                    or conversation.created_at,
                    "url": self.workspace_reverse(
                        "chat-thread", kwargs={"conversation_id": conversation.pk}
                    ),
                }
            )
        context.update(
            {
                "threads": threads,
                "next_conversations_cursor": (
                    cursor_for(conversations[-1]) if has_more_conversations else None
                ),
                "selected_thread": None,
                "message_form": MessageForm(),
            }
        )
        return context


class ThreadView(InboxView):
    def get_conversation(self):
        membership = get_active_membership(self.request)
        if membership is None:
            raise Http404
        conversation = find_conversation(
            organization=membership.organization,
            conversation_id=self.kwargs["conversation_id"],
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
        message_rows = list(
            messages_for(
                conversation,
                cursor=self.request.GET.get("history_cursor"),
            )
        )
        has_more_messages = len(message_rows) > MESSAGE_PAGE_SIZE
        if has_more_messages:
            message_rows.pop()
        context.update(
            {
                "selected_thread": {
                    "id": conversation.pk,
                    "name": str(counterpart),
                    "subject": f"{proposal.quote.code} · {proposal.quote.title}",
                    "messages": message_rows,
                    "next_messages_cursor": (
                        cursor_for(message_rows[-1]) if has_more_messages else None
                    ),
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

        sender_membership = get_active_membership(request)
        chat_service.send_message(
            validated_data=form.cleaned_data,
            conversation=conversation,
            sender=request.user,
            sender_organization=sender_membership.organization,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(request, "Mensagem enviada.")
        return redirect(
            self.workspace_reverse(
                "chat-thread", kwargs={"conversation_id": conversation.pk}
            )
        )
