import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtWidgets import QApplication

from dos2helper.advisor import AdvisorError
from dos2helper.controller import BUSY, NO_SHEET, Controller
from dos2helper import controller as controller_mod
from dos2helper.hotkeys import HotkeyBridge
from dos2helper.overlay import Overlay, overlay_rect
from dos2helper.party import load_party


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def no_delay(monkeypatch):
    monkeypatch.setattr(controller_mod, "CAPTURE_DELAY", 0)


class SyncRunner:
    def __init__(self):
        self.started = 0

    def run(self, job, on_done):
        self.started += 1
        try:
            value = job()
        except Exception as err:
            value = err
        on_done(value)


class HoldRunner(SyncRunner):
    """Starts jobs but never finishes them (request still in flight)."""

    def run(self, job, on_done):
        self.started += 1


class FakeAdvisor:
    def __init__(self, advice="✅ ข้อ 1", party=None, error=None):
        self.advice, self.party, self.error = advice, party or [], error

    def advise(self, image, party_text):
        if self.error:
            raise self.error
        assert "Lohse" in party_text
        return self.advice

    def read_party(self, image):
        return self.party


def make(tmp_path, advisor, runner=None):
    return Controller(Overlay(), advisor, lambda: b"img", tmp_path / "party.json",
                      tmp_path / "logs", runner=runner or SyncRunner())


def test_overlay_rect_top_right_30_percent():
    r = overlay_rect(QRect(0, 0, 1920, 1080), 300)
    assert r.width() == 576
    assert r.right() == 1920 - 20 - 1
    assert r.top() == 20
    assert overlay_rect(QRect(0, 0, 1920, 1080), 5000).height() == int(1080 * 0.65)


def test_overlay_never_takes_focus(qapp):
    flags = Overlay().windowFlags()
    for f in (Qt.FramelessWindowHint, Qt.WindowStaysOnTopHint, Qt.WindowDoesNotAcceptFocus):
        assert flags & f


def test_advise_shows_result_and_logs(qapp, tmp_path):
    c = make(tmp_path, FakeAdvisor())
    c.on_advise()
    assert c.overlay.text.toPlainText() == "✅ ข้อ 1"
    assert c.overlay.isVisible() and not c.busy
    assert "✅ ข้อ 1" in next((tmp_path / "logs").iterdir()).read_text(encoding="utf-8")
    c.on_advise()  # second press hides
    assert not c.overlay.isVisible()


def test_second_press_while_busy_does_not_start_again(qapp, tmp_path):
    runner = HoldRunner()
    c = make(tmp_path, FakeAdvisor(), runner)
    c.on_advise()
    c.on_advise()
    c.on_party()
    assert runner.started == 1
    assert c.overlay.text.toPlainText() == BUSY


def test_error_shown_and_busy_cleared(qapp, tmp_path):
    c = make(tmp_path, FakeAdvisor(error=AdvisorError("ต่ออินเทอร์เน็ตไม่ได้")))
    c.on_advise()
    assert "ต่ออินเทอร์เน็ตไม่ได้" in c.overlay.text.toPlainText()
    assert not c.busy


def test_capture_crash_is_reported(qapp, tmp_path):
    c = Controller(Overlay(), FakeAdvisor(), lambda: 1 / 0, tmp_path / "p.json", tmp_path / "l",
                   runner=SyncRunner())
    c.on_advise()
    assert "⚠️" in c.overlay.text.toPlainText()
    assert not c.busy


def test_party_update_saves(qapp, tmp_path):
    c = make(tmp_path, FakeAdvisor(party=[{"name": "Lohse", "civil": {"Persuasion": 5}}]))
    c.on_party()
    assert load_party(tmp_path / "party.json")["Lohse"]["civil"]["Persuasion"] == 5
    assert "Lohse" in c.overlay.text.toPlainText()


def test_party_not_a_sheet_leaves_file_alone(qapp, tmp_path):
    c = make(tmp_path, FakeAdvisor(party=[]))
    c.on_party()
    assert not (tmp_path / "party.json").exists()
    assert c.overlay.text.toPlainText() == NO_SHEET


def test_hotkey_bridge_routes_keys(qapp):
    hits = []
    b = HotkeyBridge()
    b.advise.connect(lambda: hits.append("a"))
    b.party.connect(lambda: hits.append("p"))
    for k in ("f9", "f10", "esc", "f5"):
        b.handle(k)
    assert hits == ["a", "p"]


class FakeScreen:
    def __init__(self, name):
        self._name = name

    def name(self):
        return self._name


def test_pick_screen_matches_game_monitor():
    from dos2helper.overlay import pick_screen

    a, b = FakeScreen(r"\\.\DISPLAY1"), FakeScreen(r"\\.\DISPLAY2")
    assert pick_screen([a, b], r"\\.\DISPLAY2", a) is b
    assert pick_screen([a, b], None, a) is a
    assert pick_screen([a, b], r"\\.\DISPLAY9", a) is a


def test_controller_points_overlay_at_game_monitor(qapp, tmp_path):
    from dos2helper.capture import Shot

    c = Controller(Overlay(), FakeAdvisor(), lambda: Shot(b"img", r"\\.\DISPLAY2"),
                   tmp_path / "p.json", tmp_path / "l", runner=SyncRunner())
    c.on_advise()
    assert c.overlay.target_screen == r"\\.\DISPLAY2"
    assert c.overlay.text.toPlainText() == "✅ ข้อ 1"
