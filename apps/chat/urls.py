from django.urls import path

from .views import InboxView, ThreadView

app_name = "chat"

urlpatterns = [
    path("", InboxView.as_view(), name="inbox"),
    path("<slug:thread_slug>/", ThreadView.as_view(), name="thread"),
]
