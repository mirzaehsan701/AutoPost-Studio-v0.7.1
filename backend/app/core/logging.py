import logging
from logging.config import dictConfig

from app.core.security import mask_sensitive_text


class SensitiveDataFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_sensitive_text(record.msg)
        if record.args:
            record.args = tuple(
                mask_sensitive_text(arg) if isinstance(arg, str) else arg
                for arg in record.args
            )
        return True


def configure_logging(level: str = "INFO") -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {
                "default": {
                    "format": "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                    "datefmt": "%Y-%m-%d %H:%M:%S",
                }
            },
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "default",
                    "filters": ["sensitive_data"],
                }
            },
            "filters": {
                "sensitive_data": {
                    "()": SensitiveDataFilter,
                }
            },
            "root": {"handlers": ["console"], "level": level.upper()},
        }
    )
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
