import logging
import re

_SECRET_PATTERNS = [
    re.compile(r"(mongodb(?:\+srv)?://[^:\s]+:)([^@\s]+)(@)", re.IGNORECASE),
    re.compile(r"(Bearer\s+)([A-Za-z0-9._\-]+)", re.IGNORECASE),
    re.compile(r"(pt_?live_[A-Za-z0-9._\-]+)", re.IGNORECASE),
    re.compile(r"(vach_[A-Za-z0-9._\-]+)", re.IGNORECASE),
    re.compile(r"(rc_[A-Za-z0-9._\-]+)", re.IGNORECASE),
    re.compile(r"(x-api-key-id['\"]?\s*[:=]\s*['\"]?)([^'\",\s}]+)", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    masked = text
    masked = _SECRET_PATTERNS[0].sub(r"\1***\3", masked)
    masked = _SECRET_PATTERNS[1].sub(r"\1***", masked)
    masked = _SECRET_PATTERNS[2].sub("***", masked)
    masked = _SECRET_PATTERNS[3].sub("***", masked)
    masked = _SECRET_PATTERNS[4].sub("***", masked)
    masked = _SECRET_PATTERNS[5].sub(r"\1***", masked)
    return masked


class SecretRedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(redact_secrets(a) if isinstance(a, str) else a for a in record.args)
            elif isinstance(record.args, dict):
                record.args = {k: (redact_secrets(v) if isinstance(v, str) else v) for k, v in record.args.items()}
        return True


def configure_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    root = logging.getLogger()
    if not any(isinstance(f, SecretRedactingFilter) for f in root.filters):
        root.addFilter(SecretRedactingFilter())
    for handler in root.handlers:
        if not any(isinstance(f, SecretRedactingFilter) for f in handler.filters):
            handler.addFilter(SecretRedactingFilter())
