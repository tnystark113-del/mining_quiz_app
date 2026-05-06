"""Mining Quiz App package and shared runtime helpers."""

from __future__ import annotations

import logging
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Callable

from app.config import APP_LOG_PATH

LOGGER_ROOT = "mining_exam_prep"


def setup_logging(log_path: Path = APP_LOG_PATH) -> logging.Logger:
    logger = logging.getLogger(LOGGER_ROOT)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    file_handler = RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger


def get_logger(module_name: str | None = None) -> logging.Logger:
    root = setup_logging()
    if not module_name:
        return root
    return logging.getLogger(f"{LOGGER_ROOT}.{module_name}")


def log_minor_error(module_name: str, function_name: str, message: str, exc: Exception | None = None) -> None:
    logger = get_logger(module_name)
    if exc is None:
        logger.warning("%s.%s | %s", module_name, function_name, message)
        return
    logger.warning("%s.%s | %s | %s", module_name, function_name, message, exc)


def log_major_error(
    module_name: str,
    function_name: str,
    message: str,
    exc: Exception | None = None,
    error_code: str | None = None,
) -> None:
    logger = get_logger(module_name)
    prefix = f"{module_name}.{function_name}"
    if error_code:
        prefix = f"{prefix} [{error_code}]"
    if exc is None:
        logger.critical("%s | %s", prefix, message)
        return
    logger.critical("%s | %s | %s", prefix, message, exc, exc_info=exc)


def error_stack(exc: Exception) -> str:
    return "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))


def show_critical_error(
    parent,
    message: str,
    *,
    error_code: str | None = None,
    retry_callback: Callable[[], object] | None = None,
) -> bool:
    from PyQt6.QtWidgets import QMessageBox

    dialog = QMessageBox(parent)
    dialog.setIcon(QMessageBox.Icon.Critical)
    dialog.setWindowTitle("Critical Error")
    detail = message if not error_code else f"{message}\n\nError Code: {error_code}"
    dialog.setText(detail)
    retry_button = dialog.addButton("Retry", QMessageBox.ButtonRole.AcceptRole)
    close_button = dialog.addButton("Close", QMessageBox.ButtonRole.RejectRole)
    dialog.setDefaultButton(retry_button)
    dialog.exec()
    if dialog.clickedButton() is retry_button and retry_callback is not None:
        retry_callback()
        return True
    return dialog.clickedButton() is retry_button
