import base64
import os
import runpy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured

from config.environment import read_mount


def settings(**env):
    with patch.dict(os.environ, env, clear=True):
        return runpy.run_path(str(Path(__file__).resolve().parents[1] / "config/settings.py"))


class EnvironmentTests(TestCase):
    def test_mount_preserves_process_overrides(self):
        with patch("config.environment.read_mount", return_value={
            "DJANGO_SECRET_KEY": "example", "DJANGO_DEBUG": "true"
        }):
            result = settings(DJANGO_ENV_FILE="/example/.env", DJANGO_DEBUG="false")
        self.assertEqual(result["SECRET_KEY"], "example")
        self.assertFalse(result["DEBUG"])

    def test_reject_unsafe_mounts(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / ".env"
            path.touch(mode=0o600)
            fifo = path.with_name("fifo")
            os.mkfifo(fifo)
            fifo.chmod(0o644)
            link = path.with_name("link")
            link.symlink_to(fifo)
            for candidate in (path, link, fifo):
                with self.assertRaises(ImproperlyConfigured):
                    read_mount(candidate)

    def test_production_requires_host_managed_secret_and_hostname(self):
        for extra in ({}, {"DJANGO_ENV_FILE": "/workspace/.env"},
                      {"DJANGO_SECRET_KEY": "abcdef" * 10, "RENDER_EXTERNAL_HOSTNAME": "*"}):
            with self.assertRaises(ImproperlyConfigured):
                settings(DJANGO_ENV="production", **extra)

    def test_production_overrides_debug(self):
        result = settings(DJANGO_ENV="production", DJANGO_DEBUG="true",
                          DJANGO_SECRET_KEY="abcdef" * 10,
                          RENDER_EXTERNAL_HOSTNAME="example.onrender.com")
        self.assertFalse(result["DEBUG"])
        self.assertEqual(result["ALLOWED_HOSTS"], ["example.onrender.com"])

    def test_render_generated_key(self):
        key = bytes(range(32))
        result = settings(DJANGO_ENV="production", RENDER_EXTERNAL_HOSTNAME="app.onrender.com",
                          DJANGO_SECRET_KEY=base64.b64encode(key).decode())
        self.assertEqual(result["SECRET_KEY"], key.hex())

    def test_render_never_falls_back_to_development(self):
        for env in (
            {"RENDER": "true"},
            {"RENDER_EXTERNAL_HOSTNAME": "example.onrender.com"},
            {"RENDER": "true", "DJANGO_ENV": "development"},
            {"DJANGO_ENV": "prodution"},
        ):
            with self.subTest(env=env), self.assertRaises(ImproperlyConfigured):
                settings(**env)

    def test_render_rejects_mount_before_access(self):
        with patch("config.environment.read_mount") as read:
            with self.assertRaises(ImproperlyConfigured):
                settings(RENDER="true", DJANGO_ENV_FILE="/workspace/.env")
            read.assert_not_called()
