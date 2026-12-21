from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse


class HealthCheckTest(TestCase):
    def test_health_endpoint_returns_json_without_database_access(self):
        with patch(
            "config.health.connection.cursor",
            side_effect=AssertionError("health endpoint must not query the database"),
        ):
            response = self.client.get(reverse("health_check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_database_health_endpoint_checks_database_and_returns_json(self):
        response = self.client.get(reverse("database_health_check"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})
