"""Structured logging that can never corrupt the MCP stdio protocol.

Rules enforced here:
* handlers write to **stderr** and a rotating file, never stdout (stdout carries JSON-RPC);
* every record carries the current correlation id;
* secrets are redacted before a record is formatted.
"""

from __future__ import annotations

import contextvars
import json
import logging
import logging.handlers
import sys
import time
from pathlib import Path
from typing import Any

from forge_studio.config import LoggingSettings
from forge_studio.security.secrets import redact, redact_text

correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "forge_correlation_id", default=None
)

_STANDARD_ATTRS = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {
    "message",
    "asctime",
}


class JsonFormatter(logging.Formatter):
    """One JSON object per line; extras passed via ``logger.info(msg, extra={...})`` are kept."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(record.created))
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname,
            "logger": record.name,
            "msg": redact_text(record.getMessage()),
            "correlation_id": correlation_id_var.get(),
        }
        for key, val in record.__dict__.items():
            if key not in _STANDARD_ATTRS and not key.startswith("_"):
                payload[key] = redact(val)
        if record.exc_info:
            payload["exc"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str, ensure_ascii=False)


class TextFormatter(logging.Formatter):
    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-7s %(name)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        record = logging.makeLogRecord(record.__dict__)
        record.msg = redact_text(record.getMessage())
        record.args = ()
        return super().format(record)


def setup_logging(settings: LoggingSettings, log_dir: Path | None = None) -> None:
    """Configure the ``forge_studio`` and ``blender_runtime`` loggers (idempotent)."""
    formatter: logging.Formatter = JsonFormatter() if settings.json_logs else TextFormatter()
    level = getattr(logging, settings.level)

    handlers: list[logging.Handler] = []
    # A windowed program has no stderr at all.
    stderr: logging.Handler = (
        logging.NullHandler() if sys.stderr is None else logging.StreamHandler(sys.stderr)
    )
    stderr.setFormatter(formatter)
    handlers.append(stderr)

    if settings.to_file and log_dir is not None:
        try:
            log_dir.mkdir(parents=True, exist_ok=True)
            file_handler = logging.handlers.RotatingFileHandler(
                log_dir / "forge-studio.log",
                maxBytes=settings.file_max_bytes,
                backupCount=settings.file_backups,
                encoding="utf-8",
            )
            file_handler.setFormatter(JsonFormatter())
            handlers.append(file_handler)
        except OSError as exc:  # unwritable log dir must not stop the server
            stderr.handle(
                logging.makeLogRecord(
                    {
                        "msg": f"File logging disabled: {exc}",
                        "levelno": logging.WARNING,
                        "levelname": "WARNING",
                        "name": "forge_studio.logging",
                    }
                )
            )

    for name in ("forge_studio", "mcp"):
        logger = logging.getLogger(name)
        for old in list(logger.handlers):
            logger.removeHandler(old)
            old.close()
        for handler in handlers:
            logger.addHandler(handler)
        logger.setLevel(level)
        logger.propagate = False


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name if name.startswith("forge_studio") else f"forge_studio.{name}")
