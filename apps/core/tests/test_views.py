from django.test import TestCase
from django.urls import reverse


class HomeViewTests(TestCase):
    def test_home_page_is_available(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "BidXchange")
        self.assertTemplateUsed(response, "core/home.html")

    def test_home_page_has_security_headers(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertIn("default-src 'self'", response.headers["Content-Security-Policy"])


class HealthCheckTests(TestCase):
    def test_health_check_returns_minimal_payload(self):
        response = self.client.get(reverse("core:health-check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_check_rejects_post(self):
        response = self.client.post(reverse("core:health-check"))

        self.assertEqual(response.status_code, 405)
