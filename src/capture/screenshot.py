"""
capture/screenshot.py
~~~~~~~~~~~~~~~~~~~~~
All logic related to taking a screenshot, naming the output file,
saving it to disk, and copying it to the clipboard.
"""

import os
import re
from datetime import datetime
from typing import Optional

from PyQt5.QtCore import QRect
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import QApplication

from utils.logger import get_logger

logger = get_logger(__name__)

# Maps our setting names to Qt format strings and file extensions
_FORMAT_MAP = {
    "png":  ("PNG",  ".png"),
    "jpeg": ("JPEG", ".jpg"),
    "webp": ("WEBP", ".webp"),
}


_IMAGE_EXTS = tuple(ext for _, ext in _FORMAT_MAP.values())

# Path of the most recent screenshot saved during this session (or None).
_last_saved_path: Optional[str] = None


def get_last_saved_path() -> Optional[str]:
    """Return the path of the most recently saved screenshot, if any."""
    return _last_saved_path


def clear_last_saved_path() -> None:
    global _last_saved_path
    _last_saved_path = None


def find_latest_screenshot(save_dir: str) -> Optional[str]:
    """Return the newest image file (by modified time) in save_dir, or None."""
    try:
        candidates = [
            os.path.join(save_dir, f)
            for f in os.listdir(save_dir)
            if f.lower().endswith(_IMAGE_EXTS)
        ]
        candidates = [p for p in candidates if os.path.isfile(p)]
        return max(candidates, key=os.path.getmtime) if candidates else None
    except Exception:
        return None


def delete_last_screenshot() -> Optional[str]:
    """
    Delete the most recently saved screenshot.
    Returns the deleted path, or None if there was nothing to delete.
    Raises OSError if the file exists but cannot be removed.
    """
    global _last_saved_path
    path = _last_saved_path
    if not path:
        return None
    if os.path.isfile(path):
        os.remove(path)
        logger.info(f"Screenshot deleted: {path}")
    else:
        logger.warning(f"Last screenshot already gone: {path}")
    _last_saved_path = None
    return path


def get_next_sequence_number(save_dir: str, prefix: str, ext: str) -> int:
    """Scan save_dir for <prefix><number><ext> and return the next integer."""
    if not os.path.exists(save_dir):
        return 1
    pattern = re.compile(
        rf"^{re.escape(prefix)}(\d+){re.escape(ext)}$", re.IGNORECASE
    )
    max_number = 0
    try:
        for filename in os.listdir(save_dir):
            m = pattern.match(filename)
            if m:
                max_number = max(max_number, int(m.group(1)))
    except Exception as exc:
        logger.warning(f"Error scanning directory for sequence numbers: {exc}")
    return max_number + 1


def build_filename(save_dir: str, prefix: str, ext: str) -> str:
    """Return a full file path for the next screenshot."""
    prefix = prefix.strip()
    if not prefix:
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"Portrait_{timestamp}{ext}"
    else:
        seq = get_next_sequence_number(save_dir, prefix, ext)
        filename = f"{prefix}{seq}{ext}"
    logger.debug(f"Filename: {filename}")
    return os.path.join(save_dir, filename)


def save_screenshot(pixmap: QPixmap, rect: QRect, settings: dict) -> str:
    """
    Crop pixmap to rect, save to disk in the configured format,
    and optionally copy to clipboard.  Returns the saved file path.
    """
    save_dir = settings.get(
        "save_location", os.path.join(os.path.expanduser("~"), "Screenshots")
    )
    os.makedirs(save_dir, exist_ok=True)

    fmt_key = settings.get("output_format", "png")
    if fmt_key not in _FORMAT_MAP:
        fmt_key = "png"
    qt_fmt, ext = _FORMAT_MAP[fmt_key]

    prefix   = settings.get("file_prefix", "")
    filepath = build_filename(save_dir, prefix, ext)

    cropped: QPixmap = pixmap.copy(rect)
    logger.debug(f"Cropped: {cropped.width()}x{cropped.height()}  fmt={qt_fmt}  path={filepath}")

    if fmt_key == "jpeg":
        quality = int(settings.get("jpeg_quality", 90))
        ok = cropped.save(filepath, qt_fmt, quality)
    else:
        ok = cropped.save(filepath, qt_fmt)

    if not ok:
        raise IOError(f"QPixmap.save() failed for: {filepath}")

    global _last_saved_path
    _last_saved_path = filepath
    logger.info(f"Screenshot saved: {filepath}")

    if settings.get("copy_to_clipboard", True):
        copy_to_clipboard(cropped)

    return filepath


def copy_to_clipboard(pixmap: QPixmap) -> None:
    try:
        QApplication.clipboard().setPixmap(pixmap)
        logger.info("Screenshot copied to clipboard")
    except Exception as exc:
        logger.error(f"Error copying to clipboard: {exc}")
