"""Start-up: ask for the API key once, then sit in the tray waiting for F9 / F10."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QInputDialog, QLineEdit, QMenu, QSystemTrayIcon

from .advisor import Advisor
from .capture import capture_game
from .config import data_dir, load_config, save_config
from .controller import Controller
from .hotkeys import HotkeyBridge
from .overlay import Overlay
from .party import load_party, save_party

READY = ("🟢 DOS2 Helper พร้อมแล้ว\n\n"
         "F9 — ขอคำแนะนำจากหน้าจอตอนนี้ (กดซ้ำเพื่อซ่อน)\n"
         "F10 — อัปเดตข้อมูลตัวละคร (เปิด Character Sheet ก่อน)\n\n"
         "ปิดโปรแกรม: คลิกขวาที่ไอคอนมุมขวาล่างของ Windows")


def _icon() -> QIcon:
    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor("#c9a25a"))
    p.setPen(Qt.NoPen)
    p.drawEllipse(4, 4, 56, 56)
    p.setPen(QColor("#1a1410"))
    font = p.font()
    font.setPointSize(26)
    font.setBold(True)
    p.setFont(font)
    p.drawText(pix.rect(), Qt.AlignCenter, "D")
    p.end()
    return QIcon(pix)


def ask_api_key() -> str:
    key, ok = QInputDialog.getText(
        None, "DOS2 Helper",
        "ใส่ Anthropic API key (ขึ้นต้นด้วย sk-ant-)\nหาได้ที่ console.anthropic.com → API Keys",
        QLineEdit.Password)
    return key.strip() if ok else ""


def main() -> int:
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    folder = data_dir()
    config_path, party_path = folder / "config.json", folder / "party.json"
    cfg = load_config(config_path)
    if not cfg.api_key:
        cfg.api_key = ask_api_key()
        if not cfg.api_key:
            return 1
        save_config(cfg, config_path)
    if not party_path.exists():
        save_party(load_party(party_path), party_path)

    import anthropic

    client = anthropic.Anthropic(api_key=cfg.api_key, timeout=120, max_retries=2)
    overlay = Overlay()
    controller = Controller(overlay, Advisor(client, cfg.model), capture_game, party_path, folder / "logs")

    hotkeys = HotkeyBridge()
    hotkeys.advise.connect(controller.on_advise)
    hotkeys.party.connect(controller.on_party)
    hotkeys.start()

    tray = QSystemTrayIcon(_icon(), app)
    tray.setToolTip("DOS2 Helper — F9 ขอคำแนะนำ, F10 อัปเดตปาร์ตี้")
    menu = QMenu()
    menu.addAction("เปิดโฟลเดอร์ข้อมูล (party.json, logs)",
                   lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(os.fspath(folder))))
    menu.addAction("ออกจากโปรแกรม", app.quit)
    tray.setContextMenu(menu)
    tray.show()

    overlay.show_message(READY, autohide_ms=6000)
    code = app.exec()
    hotkeys.stop()
    return code
