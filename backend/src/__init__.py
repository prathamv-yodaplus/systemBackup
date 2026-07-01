import logging
from pathlib import Path

_LOG_DIR = Path(__file__).parent.parent / "logs"
_LOG_DIR.mkdir(exist_ok=True)

_fmt = logging.Formatter(
    "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%H:%M:%S",
)

logger = logging.getLogger("ocr")
logger.setLevel(logging.DEBUG)
logger.propagate = False

# Clear any stale handlers (e.g. from a previous reload) before adding fresh ones
if logger.handlers:
    logger.handlers.clear()

_file_handler = logging.FileHandler(_LOG_DIR / "latest.log", mode="a", encoding="utf-8")
_file_handler.setLevel(logging.DEBUG)
_file_handler.setFormatter(_fmt)
logger.addHandler(_file_handler)

_console_handler = logging.StreamHandler()
_console_handler.setLevel(logging.WARNING)
_console_handler.setFormatter(_fmt)
logger.addHandler(_console_handler)

logger.info("=" * 60)
logger.info("OCR server starting")
