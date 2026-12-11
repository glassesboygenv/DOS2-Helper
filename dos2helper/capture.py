"""Screenshot the game window (or the whole screen if the game isn't found)."""
from __future__ import annotations

import io
import sys

from PIL import Image

MAX_SIDE = 1568
GAME_TITLE_HINT = "divinity"


def encode_image(img: Image.Image) -> bytes:
    img = img.convert("RGB")
    longest = max(img.size)
    if longest > MAX_SIDE:
        scale = MAX_SIDE / longest
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def _game_rect() -> dict | None:
    """Return {left, top, width, height} of the DOS2 window on Windows, else None."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def callback(hwnd, _):
            if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
                length = user32.GetWindowTextLengthW(hwnd)
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                if GAME_TITLE_HINT in buf.value.lower() and "dos2 helper" not in buf.value.lower():
                    found.append(hwnd)
            return True

        user32.EnumWindows(callback, 0)
        if not found:
            return None
        rect = wintypes.RECT()
        user32.GetWindowRect(found[0], ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        if w < 200 or h < 200:
            return None
        return {"left": rect.left, "top": rect.top, "width": w, "height": h}
    except Exception:
        return None


def capture_game() -> bytes:
    import mss

    with mss.mss() as sct:
        region = _game_rect() or sct.monitors[1]
        shot = sct.grab(region)
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    return encode_image(img)
