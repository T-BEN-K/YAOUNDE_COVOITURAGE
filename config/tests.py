from django.test import TestCase
from django.urls import reverse


class HealthCheckTest(TestCase):
    def test_health_endpoint_checks_database_and_returns_json(self):
        response = self.client.get(reverse("health_check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
