"""Exercise the production middleware without using real deployment credentials."""

import secrets

from django.core.checks import Tags, run_checks
from django.test import SimpleTestCase, override_settings

from .test_settings import settings


class ProductionTests(SimpleTestCase):
    host = "example.onrender.com"

    def setUp(self):
        config = settings(
            DJANGO_ENV="production",
            RENDER="true",
            RENDER_EXTERNAL_HOSTNAME=self.host,
            DJANGO_SECRET_KEY=secrets.token_hex(32),
        )
        self.enterContext(override_settings(**{
            key: value for key, value in config.items()
            if key.isupper() and key != "DATABASES"
        }))

    def test_security_checks(self):
        # This hosted subdomain deliberately avoids subdomain HSTS and preload.
        issues = run_checks(tags=[Tags.security], include_deployment_checks=True)
        self.assertEqual([i.id for i in issues if i.id not in {"security.W005", "security.W021"}], [])

    def test_proxy_https_and_host_checks(self):
        response = self.client.get("/", HTTP_HOST=self.host)
        self.assertRedirects(response, f"https://{self.host}/", 301, fetch_redirect_response=False)
        headers = {"HTTP_X_FORWARDED_PROTO": "https"}
        response = self.client.get("/", HTTP_HOST=self.host, **headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("max-age=", response.headers["Strict-Transport-Security"])
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        invalid = self.client.get("/", HTTP_HOST="wrong.example", **headers)
        self.assertEqual(invalid.status_code, 400)


class AccessLogTests(SimpleTestCase):
    def test_only_operational_fields_are_logged(self):
        from config.gunicorn import access_log_format

        # An unexpected log field (including request or header data) fails here.
        line = access_log_format % {"t": "[time]", "s": "200", "B": "47", "D": "420"}
        self.assertEqual(line, "[time] status=200 bytes=47 duration_us=420")
