from unittest.mock import patch


class ImmediateEmailDeliveryMixin:
    """Entregue o e-mail na hora, já que TestCase nunca confirma a transação."""

    def setUp(self):
        super().setUp()
        patcher = patch(
            "accounts.services.outbox._after_commit", side_effect=lambda f: f()
        )
        patcher.start()
        self.addCleanup(patcher.stop)
