"""JSON log output for disk and shipping.

One JSON object per line. A shipper reads the file unchanged, and an operator can read a line
without a parser. Request id, actor and status code are added when a log call passes them.
"""
import json
import logging
import os
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

EXTRA_FIELDS = (
    "request_id",
    "user_id",
    "actor_id",
    "method",
    "path",
    "status_code",
    "action",
    "provider",
)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for field in EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


class JsonFileHandler(RotatingFileHandler):
    """Rotating handler that creates its directory on first use."""

    def __init__(self, filename, **kwargs):
        directory = os.path.dirname(os.path.abspath(filename))
        os.makedirs(directory, exist_ok=True)
        super().__init__(filename, encoding="utf-8", **kwargs)
