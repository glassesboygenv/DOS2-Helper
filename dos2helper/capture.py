"""Screenshot the game window, on whichever monitor it is."""
from __future__ import annotations

import io
import sys
from dataclasses import dataclass

from PIL import Image

MAX_SIDE = 1568
GAME_EXES = ("eocapp.exe",)  # DOS2 / DOS2 Definitive Edition executable


@dataclass
class Shot:
    jpeg: bytes
    monitor: str | None = None  # Windows device name, e.g. "\\\\.\\DISPLAY2"


def encode_image(img: Image.Image) -> bytes:
    img = img.convert("RGB")
    longest = max(img.size)
    if longest > MAX_SIDE:
        scale = MAX_SIDE / longest
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()


def is_game_exe(path: str) -> bool:
    name = path.replace("/", "\\").rsplit("\\", 1)[-1].lower()
    return name in GAME_EXES


# --- Windows helpers -------------------------------------------------------
def _win32():
    import ctypes
    from ctypes import wintypes

    return ctypes, wintypes, ctypes.windll.user32, ctypes.windll.kernel32


def _exe_of(hwnd) -> str:
    ctypes, wintypes, user32, kernel32 = _win32()
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(handle)


def _find_game_window():
    """Prefer the focused window if it's the game, otherwise any visible game window."""
    ctypes, wintypes, user32, _ = _win32()
    fg = user32.GetForegroundWindow()
    if fg and is_game_exe(_exe_of(fg)):
        return fg
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def callback(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd) and is_game_exe(_exe_of(hwnd)):
            found.append(hwnd)
        return True

    user32.EnumWindows(callback, 0)
    return found[0] if found else None


def _monitor_of(hwnd) -> tuple[str, dict]:
    ctypes, wintypes, user32, _ = _win32()

    class MONITORINFOEXW(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                    ("szDevice", wintypes.WCHAR * 32)]

    hmon = user32.MonitorFromWindow(hwnd, 2)  # MONITOR_DEFAULTTONEAREST
    info = MONITORINFOEXW()
    info.cbSize = ctypes.sizeof(MONITORINFOEXW)
    user32.GetMonitorInfoW(hmon, ctypes.byref(info))
    r = info.rcMonitor
    return info.szDevice, {"left": r.left, "top": r.top, "width": r.right - r.left, "height": r.bottom - r.top}


def _window_rect(hwnd) -> dict | None:
    ctypes, wintypes, user32, _ = _win32()
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    w, h = rect.right - rect.left, rect.bottom - rect.top
    if w < 200 or h < 200:
        return None
    return {"left": rect.left, "top": rect.top, "width": w, "height": h}


def _locate() -> tuple[dict | None, str | None]:
    """(region to grab, monitor device name). Falls back to the focused window's monitor."""
    if sys.platform != "win32":
        return None, None
    try:
        _, _, user32, _ = _win32()
        game = _find_game_window()
        if game:
            monitor, mon_rect = _monitor_of(game)
            return _window_rect(game) or mon_rect, monitor
        fg = user32.GetForegroundWindow()
        if fg:
            monitor, mon_rect = _monitor_of(fg)
            return mon_rect, monitor
    except Exception:
        pass
    return None, None


def capture_game() -> Shot:
    import mss

    region, monitor = _locate()
    with mss.mss() as sct:
        shot = sct.grab(region or sct.monitors[1])
        img = Image.frombytes("RGB", shot.size, shot.bgra, "raw", "BGRX")
    return Shot(encode_image(img), monitor)
