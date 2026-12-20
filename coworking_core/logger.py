"""Журналирование приложения с ротацией файлов."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOGGER_NAME = "coworking"


def get_logger(data_dir: str | Path) -> logging.Logger:
    """Возвращает логгер приложения с RotatingFileHandler в data/app.log.

    Args:
        data_dir: Каталог данных приложения.

    Returns:
        Настроенный логгер.
    """
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)
    log_file = Path(data_dir) / "app.log"

    if getattr(logger, "_coworking_log_file", None) == log_file and logger.handlers:
        return logger

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    log_file.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s"))
    logger.addHandler(handler)
    logger.propagate = False
    logger._coworking_log_file = log_file  # type: ignore[attr-defined]
    return logger
def close_logger() -> None:
    """Закрывает и снимает файловые обработчики логгера."""
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    if hasattr(logger, "_coworking_log_file"):
        delattr(logger, "_coworking_log_file")