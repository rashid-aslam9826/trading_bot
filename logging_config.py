"""
Logging configuration for the trading bot.
Sets up both file and console handlers with structured formatting.
"""

import logging
import os
from datetime import datetime


def setup_logging(log_dir: str = "logs", log_level: int = logging.DEBUG) -> logging.Logger:
    """
    Configure and return the root logger for the trading bot.

    Uses two handlers:
      - FileHandler  → logs/trading_bot_YYYYMMDD.log  (DEBUG and above)
      - StreamHandler → console                         (INFO and above)

    Args:
        log_dir:   Directory where log files are stored.
        log_level: Minimum level captured by the file handler.

    Returns:
        Configured logger instance.
    """
    os.makedirs(log_dir, exist_ok=True)

    log_filename = os.path.join(
        log_dir,
        f"trading_bot_{datetime.now().strftime('%Y%m%d')}.log",
    )

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # --- file handler (verbose) ---
    file_handler = logging.FileHandler(log_filename, encoding="utf-8")
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)

    # --- console handler (less verbose) ---
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter("%(levelname)-8s %(message)s")
    )

    root_logger = logging.getLogger("trading_bot")
    root_logger.setLevel(log_level)

    # Avoid duplicate handlers when module is reloaded
    if not root_logger.handlers:
        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)

    root_logger.info("Logger initialised → %s", log_filename)
    return root_logger
