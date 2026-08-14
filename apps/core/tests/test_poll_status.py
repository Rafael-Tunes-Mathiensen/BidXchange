from datetime import timedelta

from django.test import SimpleTestCase
from django.utils import timezone

from apps.quotes.models import InternalPoll


class InternalPollStatusTests(SimpleTestCase):
    def test_expired_open_poll_is_presented_as_closed(self):
        poll = InternalPoll(
            status=InternalPoll.Status.OPEN,
            closes_at=timezone.now() - timedelta(minutes=1),
        )

        self.assertFalse(poll.is_open)
        self.assertEqual(poll.effective_status_label, "Encerrada")

    def test_future_open_poll_remains_open(self):
        poll = InternalPoll(
            status=InternalPoll.Status.OPEN,
            closes_at=timezone.now() + timedelta(minutes=1),
        )

        self.assertTrue(poll.is_open)
        self.assertEqual(poll.effective_status_label, "Aberta")
