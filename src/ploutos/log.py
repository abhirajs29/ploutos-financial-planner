"""Log setup, with Plaid tokens removed from every line.

An access token is the key to one bank login and cannot be issued again, so it
must never reach a terminal or a log file. Redaction runs on the finished line,
at the last moment before it is written. That covers the message, the values
filled into it and any error text attached to it.
"""

import logging
import re

REDACTED = "[redacted]"

LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# A Plaid token is a kind, an environment and an id joined by hyphens, such as
# access-sandbox-<id>. Matching that shape catches a token wherever it turns up.
# "development" is an environment Plaid has retired; old tokens still carry it.
_PLAID_TOKEN = re.compile(
    r"(?:access|public|link)-(?:sandbox|development|production)-[\w-]+"
)


def redact(text: str) -> str:
    """Replace anything shaped like a Plaid token with [redacted]."""
    return _PLAID_TOKEN.sub(REDACTED, text)


class RedactingFormatter(logging.Formatter):
    """Builds each log line the usual way, then redacts the finished line."""

    def format(self, record: logging.LogRecord) -> str:
        return redact(super().format(record))


def setup_logging(level: int = logging.INFO) -> None:
    """Send all logging through one handler that redacts.

    It replaces whatever was set up before, so calling it twice does not print
    each line twice, and no older handler is left writing unredacted lines.
    """
    handler = logging.StreamHandler()
    handler.setFormatter(RedactingFormatter(LOG_FORMAT))
    logging.basicConfig(level=level, handlers=[handler], force=True)
