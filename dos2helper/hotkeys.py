"""Global hotkeys (work while the game has focus)."""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

ADVISE_KEY = "f9"
PARTY_KEY = "f10"


class HotkeyBridge(QObject):
    """Emits Qt signals from the keyboard-hook thread; Qt queues them onto the GUI thread."""

    advise = Signal()
    party = Signal()

    def __init__(self):
        super().__init__()
        self._listener = None

    def handle(self, key_name: str) -> None:
        if key_name == ADVISE_KEY:
            self.advise.emit()
        elif key_name == PARTY_KEY:
            self.party.emit()

    def start(self) -> None:
        from pynput import keyboard

        def on_press(key):
            name = getattr(key, "name", None)
            if name:
                self.handle(name)

        self._listener = keyboard.Listener(on_press=on_press)
        self._listener.daemon = True
        self._listener.start()

    def stop(self) -> None:
        if self._listener:
            self._listener.stop()
