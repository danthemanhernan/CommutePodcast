from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

LOGGER = logging.getLogger("commute_podcast")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname.lower(),
            "event": getattr(record, "event", record.getMessage()),
        }
        for name in ("episode_id", "chunk_id", "phase", "attempt", "status"):
            value = getattr(record, name, None)
            if value is not None:
                event[name] = value
        if record.exc_info:
            event["error"] = self.formatException(record.exc_info)
        return json.dumps(event)


def configure_logging(level: int = logging.INFO) -> None:
    if not LOGGER.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonFormatter())
        LOGGER.addHandler(handler)
    else:
        # Re-entering the CLI may replace stderr (for example in an embedding or test).
        # Do not write through a stale stream: logging's fallback can expose exception context.
        for handler in LOGGER.handlers:
            if type(handler) is logging.StreamHandler and isinstance(
                handler.formatter, JsonFormatter
            ):
                handler.stream = sys.stderr
    LOGGER.setLevel(level)
    LOGGER.propagate = False


def log_event(event: str, **fields: Any) -> None:
    LOGGER.info(event, extra={"event": event, **fields})
