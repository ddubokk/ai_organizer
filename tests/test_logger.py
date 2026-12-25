"""Unit tests for logger module."""

import logging
from pathlib import Path

from ai_organizer import logger as logger_module


def test_get_logger(tmp_path: Path, monkeypatch):
    test_logs_dir = tmp_path / "logs"
    test_log_file = test_logs_dir / "ai_organizer.log"

    monkeypatch.setattr(logger_module, "LOGS_DIR", test_logs_dir)
    monkeypatch.setattr(logger_module, "LOG_FILE", test_log_file)

    logger_name = "test_ai_organizer_logger"
    # Reset logger handlers if any
    test_logger = logging.getLogger(logger_name)
    test_logger.handlers.clear()

    logger = logger_module.get_logger(logger_name)

    assert test_logs_dir.exists()
    logger.info("Test log message 123")

    for handler in logger.handlers:
        handler.flush()

    assert test_log_file.exists()
    content = test_log_file.read_text(encoding="utf-8")
    assert "INFO" in content
    assert logger_name in content
    assert "Test log message 123" in content

    # Verify StreamHandler presence and no duplication on multiple calls
    stream_handlers_before = [
        h
        for h in logger.handlers
        if isinstance(h, logging.StreamHandler) and not isinstance(h, logger_module.RotatingFileHandler)
    ]
    assert len(stream_handlers_before) == 1
    assert stream_handlers_before[0].level == logging.INFO
    formatter = stream_handlers_before[0].formatter
    assert formatter is not None
    assert formatter._fmt == "%(asctime)s | %(levelname)s | %(message)s"

    # Call get_logger again to verify no duplicate handlers are created
    logger_again = logger_module.get_logger(logger_name)
    stream_handlers_after = [
        h
        for h in logger_again.handlers
        if isinstance(h, logging.StreamHandler) and not isinstance(h, logger_module.RotatingFileHandler)
    ]
    assert len(stream_handlers_after) == 1
