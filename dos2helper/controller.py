"""What happens when the player presses F9 / F10."""
from __future__ import annotations

import datetime as dt
import threading
import time
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, Signal

from .advisor import AdvisorError
from .party import load_party, merge_party, party_summary, save_party

LOOKING = "🔍 กำลังดูหน้าจอและค้นข้อมูล… (ประมาณ 10–20 วินาที)"
READING_PARTY = "📋 กำลังอ่านข้อมูลตัวละคร…"
BUSY = "⏳ ยังทำงานอยู่ รอสักครู่นะ"
NO_SHEET = "ไม่เจอข้อมูลตัวละครบนจอ เปิดหน้า Character Sheet (แท็บ Civil หรือ Tags) แล้วกด F10 ใหม่"
CAPTURE_DELAY = 0.2  # let the overlay disappear before the screenshot


class ThreadRunner(QObject):
    """Runs a job on a background thread and delivers the result on the GUI thread."""

    _done = Signal(object, object)

    def __init__(self):
        super().__init__()
        self._done.connect(lambda cb, value: cb(value))

    def run(self, job: Callable[[], object], on_done: Callable[[object], None]) -> None:
        def work():
            try:
                value = job()
            except Exception as err:  # delivered to on_done, which handles errors
                value = err
            self._done.emit(on_done, value)

        threading.Thread(target=work, daemon=True).start()


class Controller(QObject):
    _status = Signal(str)

    def __init__(self, overlay, advisor, capture: Callable[[], object], party_path: Path,
                 log_dir: Path, runner=None):
        super().__init__()
        self.overlay = overlay
        self.advisor = advisor
        self.capture = capture
        self.party_path = Path(party_path)
        self.log_dir = Path(log_dir)
        self.runner = runner or ThreadRunner()
        self.busy = False
        self._status.connect(self.overlay.show_message)

    # --- F9 -------------------------------------------------------------
    def on_advise(self) -> None:
        if self.busy:
            self.overlay.show_message(BUSY)
            return
        if self.overlay.isVisible():
            self.overlay.hide()
            return
        self.busy = True

        def job():
            time.sleep(CAPTURE_DELAY)
            image = self._grab()
            self._status.emit(LOOKING)
            party = party_summary(load_party(self.party_path))
            return self.advisor.advise(image, party)

        self.runner.run(job, self._advice_done)

    def _advice_done(self, result) -> None:
        self.busy = False
        if isinstance(result, Exception):
            self.overlay.show_message(self._error_text(result))
            return
        self.overlay.show_message(result)
        self._log(result)

    # --- F10 ------------------------------------------------------------
    def on_party(self) -> None:
        if self.busy:
            self.overlay.show_message(BUSY)
            return
        self.busy = True
        self.overlay.hide()

        def job():
            time.sleep(CAPTURE_DELAY)
            image = self._grab()
            self._status.emit(READING_PARTY)
            return self.advisor.read_party(image)

        self.runner.run(job, self._party_done)

    def _party_done(self, result) -> None:
        self.busy = False
        if isinstance(result, Exception):
            self.overlay.show_message(self._error_text(result))
            return
        if not result:
            self.overlay.show_message(NO_SHEET, autohide_ms=6000)
            return
        party, changed = merge_party(load_party(self.party_path), result)
        save_party(party, self.party_path)
        lines = [f"✅ อัปเดตข้อมูลแล้ว: {', '.join(changed)}", ""]
        lines += [line for line in party_summary(party).splitlines()
                  if any(line.startswith(f"- {n} ") for n in changed)]
        self.overlay.show_message("\n".join(lines), autohide_ms=8000)

    # --- helpers --------------------------------------------------------
    def _grab(self) -> bytes:
        """Screenshot the game and point the overlay at the game's monitor."""
        shot = self.capture()
        jpeg = getattr(shot, "jpeg", shot)
        self.overlay.target_screen = getattr(shot, "monitor", None)
        return jpeg

    @staticmethod
    def _error_text(err: Exception) -> str:
        if isinstance(err, AdvisorError):
            return f"⚠️ {err}"
        return f"⚠️ เกิดข้อผิดพลาด: {err}"

    def _log(self, text: str) -> None:
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
            now = dt.datetime.now()
            path = self.log_dir / f"{now:%Y-%m-%d}.md"
            with path.open("a", encoding="utf-8") as f:
                f.write(f"## {now:%H:%M:%S}\n\n{text}\n\n")
        except OSError:
            pass
