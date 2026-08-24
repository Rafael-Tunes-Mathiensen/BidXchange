from django.urls import path

from .views.chat import InboxView, ThreadView

app_name = "chat"

urlpatterns = [
    path("", InboxView.as_view(), name="inbox"),
    path("<uuid:conversation_id>/", ThreadView.as_view(), name="thread"),
]
