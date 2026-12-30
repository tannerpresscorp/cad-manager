"""Production access logs omit request targets, client addresses and headers."""

accesslog = "-"
access_log_format = "%(t)s status=%(s)s bytes=%(B)s duration_us=%(D)s"
