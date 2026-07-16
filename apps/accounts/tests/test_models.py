import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase


class UserModelTests(TestCase):
    def test_user_uses_uuid_and_hashes_password(self):
        user = get_user_model().objects.create_user(
            username="instituicao",
            password="a-local-test-password",
        )

        self.assertIsInstance(user.pk, uuid.UUID)
        self.assertNotEqual(user.password, "a-local-test-password")
        self.assertTrue(user.check_password("a-local-test-password"))
