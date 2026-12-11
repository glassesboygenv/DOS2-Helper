"""The advice box that floats over the game."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QTextBrowser, QVBoxLayout, QWidget

WIDTH_RATIO = 0.30
MAX_HEIGHT_RATIO = 0.65
MARGIN = 20

STYLE = """
QTextBrowser {
    background-color: rgba(18, 16, 14, 225);
    color: #f2ead8;
    border: 1px solid rgba(201, 162, 90, 200);
    border-radius: 10px;
    padding: 12px;
}
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: rgba(201, 162, 90, 160); border-radius: 4px; }
"""


def pick_screen(screens, name: str | None, primary):
    """The screen whose name matches the game's monitor (e.g. \\\\.\\DISPLAY2), else primary."""
    if name:
        for s in screens:
            if s.name().lower() == name.lower():
                return s
    return primary


def overlay_rect(screen: QRect, content_height: int) -> QRect:
    width = int(screen.width() * WIDTH_RATIO)
    height = max(80, min(content_height, int(screen.height() * MAX_HEIGHT_RATIO)))
    x = screen.x() + screen.width() - width - MARGIN
    y = screen.y() + MARGIN
    return QRect(x, y, width, height)


class Overlay(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
                         | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("DOS2 Helper")
        self.text = QTextBrowser(self)
        self.text.setFocusPolicy(Qt.NoFocus)
        self.text.setOpenExternalLinks(False)
        self.text.setStyleSheet(STYLE)
        font = QFont()
        font.setFamilies(["Leelawadee UI", "Tahoma", "Segoe UI Emoji", "Noto Sans Thai"])
        font.setPointSize(12)
        self.text.setFont(font)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.text)
        self._autohide = QTimer(self)
        self._autohide.setSingleShot(True)
        self._autohide.timeout.connect(self.hide)
        self.target_screen: str | None = None  # monitor the game is on; None = primary

    def show_message(self, text: str, autohide_ms: int = 0) -> None:
        self._autohide.stop()
        self.text.setPlainText(text)
        screen = pick_screen(QGuiApplication.screens(), self.target_screen,
                             QGuiApplication.primaryScreen()).availableGeometry()
        # Lay out at full height first so the document wraps at the real width, then shrink to fit.
        self.setGeometry(overlay_rect(screen, screen.height()))
        self.layout().activate()
        doc = self.text.document()
        doc.setTextWidth(self.text.viewport().width())
        frame = self.text.height() - self.text.viewport().height()
        self.setGeometry(overlay_rect(screen, int(doc.size().height()) + frame + 4))
        self.show()
        self.raise_()
        if autohide_ms:
            self._autohide.start(autohide_ms)

    def toggle(self) -> None:
        self.setVisible(not self.isVisible())
