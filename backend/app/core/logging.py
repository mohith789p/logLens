"""Centralized structured logging with investigation and request correlation."""

from contextvars import ContextVar
from datetime import datetime, timezone
import logging
import sys

investigation_id_var: ContextVar[str] = ContextVar("investigation_id", default="-")
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "investigation_id"):
            record.investigation_id = investigation_id_var.get()
        if not hasattr(record, "request_id"):
            record.request_id = request_id_var.get()
        if not hasattr(record, "stage"):
            record.stage = "-"
        if not hasattr(record, "event"):
            record.event = "-"
        return True


class StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ts = datetime.now(timezone.utc).isoformat()
        base = (
            f"ts={ts} level={record.levelname} logger={record.name} "
            f"event={record.event} stage={record.stage} "
            f"investigation_id={record.investigation_id} request_id={record.request_id} "
            f"msg={record.getMessage()!r}"
        )
        if record.exc_info:
            base = f"{base}\n{self.formatException(record.exc_info)}"
        return base


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure the 'app' logger idempotently without duplicating Uvicorn logs."""
    app_logger = logging.getLogger("app")
    app_logger.setLevel(level)
    app_logger.propagate = False

    if not any(getattr(h, "_loglens_handler", False) for h in app_logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler._loglens_handler = True  # type: ignore[attr-defined]
        handler.setLevel(level)
        handler.addFilter(ContextFilter())
        handler.setFormatter(StructuredFormatter())
        app_logger.addHandler(handler)

    return app_logger
