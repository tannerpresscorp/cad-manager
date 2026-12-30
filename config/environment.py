import os
import selectors
import stat
import time
from io import StringIO

from django.core.exceptions import ImproperlyConfigured
from dotenv import dotenv_values

MAX_MOUNT_BYTES = 1024 * 1024


def _validate(info):
    if (not stat.S_ISFIFO(info.st_mode) or info.st_uid != os.getuid()
            or info.st_mode & 0o077):
        raise ImproperlyConfigured("Expected a private, user-owned 1Password FIFO.")


def _read_fifo(fd, timeout):
    # One deadline includes waiting for approval and receiving the entire file.
    deadline = time.monotonic() + timeout
    data = bytearray()
    with selectors.DefaultSelector() as selector:
        selector.register(fd, selectors.EVENT_READ)
        wait_for_data = True
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or (wait_for_data and not selector.select(remaining)):
                raise ImproperlyConfigured("1Password mount timed out. Unlock and retry.")
            try:
                chunk = os.read(fd, 65536)
            except BlockingIOError:
                wait_for_data = True
                continue
            if not chunk:
                break
            # Drain queued bytes and check EOF immediately. A writer that
            # already closed may not trigger another readiness event.
            wait_for_data = False
            data.extend(chunk)
            if len(data) > MAX_MOUNT_BYTES:
                raise ImproperlyConfigured("1Password mount exceeds the size limit.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ImproperlyConfigured("Expected UTF-8 from the 1Password mount.") from None


def read_mount(path, *, timeout=25):
    """Read a private FIFO without blocking Django indefinitely on a stale mount."""
    before = os.lstat(path)
    _validate(before)
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        opened = os.fstat(fd)
        _validate(opened)
        if not os.path.samestat(before, opened):
            raise ImproperlyConfigured("1Password mount changed while opening.")
        contents = _read_fifo(fd, timeout)
    finally:
        os.close(fd)
    values = dotenv_values(stream=StringIO(contents), interpolate=False)
    return {key: value for key, value in values.items() if value is not None}
