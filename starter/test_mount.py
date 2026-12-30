import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured

from config.environment import read_mount
from .test_settings import settings


class MountTests(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / ".env"
        os.mkfifo(self.path, 0o600)

    def test_missing_writer_times_out(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "timed out"):
            read_mount(self.path, timeout=0.05)

    def test_unfinished_write_times_out(self):
        with open(self.path, "r+b", buffering=0) as writer:
            writer.write(b"DJANGO_SECRET_KEY=partial")
            with self.assertRaisesRegex(ImproperlyConfigured, "timed out"):
                read_mount(self.path, timeout=0.05)

    def read_payload(self, data):
        # Hold a second reader open while the writer queues a small test payload.
        fd = os.open(self.path, os.O_RDONLY | os.O_NONBLOCK)
        try:
            with open(self.path, "wb") as writer:
                writer.write(data)
            return read_mount(self.path, timeout=1)
        finally:
            os.close(fd)

    def test_valid_payload_preserves_literal_values(self):
        values = self.read_payload(b"DJANGO_SECRET_KEY='dummy-${HOME}'\n")
        self.assertEqual(values, {"DJANGO_SECRET_KEY": "dummy-${HOME}"})

    def test_invalid_encoding_does_not_log_payload(self):
        with self.assertRaisesRegex(ImproperlyConfigured, "UTF-8") as caught:
            self.read_payload(b"dummy-value\xff")
        self.assertNotIn("dummy-value", str(caught.exception))

    def test_size_limit(self):
        with patch("config.environment.MAX_MOUNT_BYTES", 8):
            with self.assertRaisesRegex(ImproperlyConfigured, "size limit"):
                self.read_payload(b"123456789")

    def test_replaced_pipe_is_rejected(self):
        other = self.path.with_name("other")
        os.mkfifo(other, 0o600)
        with patch("config.environment.os.lstat", return_value=other.stat()):
            with self.assertRaisesRegex(ImproperlyConfigured, "changed"):
                read_mount(self.path, timeout=0.05)

    def test_missing_key_never_selects_development_default(self):
        with patch("config.environment.read_mount", return_value={}):
            with self.assertRaisesRegex(ImproperlyConfigured, "DJANGO_SECRET_KEY"):
                settings(DJANGO_ENV_FILE=str(self.path))
            result = settings(DJANGO_ENV_FILE=str(self.path), DJANGO_SECRET_KEY="override")
            self.assertEqual(result["SECRET_KEY"], "override")
