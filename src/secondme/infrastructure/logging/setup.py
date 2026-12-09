"""Logging bootstrap: rotating file logs via corewishlib/loguru."""

from loguru import logger

from corewishlib.logging import setup_logging


def configure_logging(settings) -> None:
    """Called once at startup, before anything else logs."""
    setup_logging(
        service_name=settings.APP_NAME.lower().replace(" ", "-"),
        log_dir=settings.log_dir,
        level=settings.LOG_LEVEL,
    )
    logger.info("Application logging configured")


def cleanup_logging() -> None:
    """Nothing to clean up for file logging."""
    return None
