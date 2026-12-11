"""Talks to Claude: advice for a screenshot, and reading the party from a character sheet."""
from __future__ import annotations

import base64
import json
import re

import anthropic

from .prompts import ADVICE_SYSTEM, PARTY_SYSTEM

ALLOWED_DOMAINS = ["divinityoriginalsin2.wiki.fextralife.com", "gamepressure.com"]
MAX_CONTINUATIONS = 4


class AdvisorError(Exception):
    """Error with a Thai message that can be shown to the player."""


def _image_block(jpeg: bytes) -> dict:
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()},
    }


def _text(message) -> str:
    return "".join(b.text for b in message.content if getattr(b, "type", None) == "text" and b.text).strip()


def _friendly(err: Exception) -> AdvisorError:
    if isinstance(err, anthropic.AuthenticationError):
        return AdvisorError("API key ไม่ถูกต้อง ลบไฟล์ config.json ในโฟลเดอร์ DOS2Helper แล้วเปิดโปรแกรมใหม่เพื่อใส่ key ใหม่")
    if isinstance(err, anthropic.PermissionDeniedError):
        return AdvisorError("บัญชี API ใช้งานไม่ได้ (อาจไม่มีเครดิต) ลองเช็กที่ console.anthropic.com")
    if isinstance(err, anthropic.RateLimitError):
        return AdvisorError("เรียกถี่เกินไป รอสักครู่แล้วกด F9 ใหม่")
    if isinstance(err, anthropic.APIConnectionError):
        return AdvisorError("ต่ออินเทอร์เน็ตไม่ได้ เช็กเน็ตแล้วกด F9 ใหม่")
    if isinstance(err, anthropic.APIStatusError):
        msg = str(getattr(err, "message", err))
        if "credit" in msg.lower() or "billing" in msg.lower():
            return AdvisorError("เครดิต API หมด เติมได้ที่ console.anthropic.com")
        return AdvisorError(f"Claude ตอบกลับผิดพลาด ({err.status_code}) ลองใหม่อีกครั้ง")
    return AdvisorError(f"เกิดข้อผิดพลาด: {err}")


class Advisor:
    def __init__(self, client, model: str):
        self.client = client
        self.model = model

    def _call(self, **kwargs):
        try:
            return self.client.messages.create(**kwargs)
        except anthropic.AnthropicError as err:
            raise _friendly(err) from err

    def advise(self, image_jpeg: bytes, party_text: str) -> str:
        messages = [{
            "role": "user",
            "content": [
                _image_block(image_jpeg),
                {"type": "text", "text": f"ข้อมูลปาร์ตี้ของผู้เล่น:\n{party_text}\n\nช่วยแนะนำสำหรับหน้าจอนี้"},
            ],
        }]
        tools = [{
            "type": "web_search_20250305",
            "name": "web_search",
            "max_uses": 5,
            "allowed_domains": ALLOWED_DOMAINS,
        }]
        texts = []
        for _ in range(MAX_CONTINUATIONS + 1):
            reply = self._call(model=self.model, max_tokens=2000, system=ADVICE_SYSTEM,
                               messages=messages, tools=tools)
            texts.append(_text(reply))
            if reply.stop_reason != "pause_turn":
                break
            messages = messages + [{"role": "assistant", "content": reply.content}]
        out = "\n".join(t for t in texts if t).strip()
        return out or "Claude ไม่ได้ตอบอะไรกลับมา ลองกด F9 ใหม่"

    def read_party(self, image_jpeg: bytes) -> list[dict]:
        reply = self._call(
            model=self.model, max_tokens=1500, system=PARTY_SYSTEM,
            messages=[{"role": "user", "content": [_image_block(image_jpeg), {"type": "text", "text": "Read this screen."}]}],
        )
        match = re.search(r"\[.*\]", _text(reply), re.S)
        if not match:
            return []
        try:
            data = json.loads(match.group(0))
        except ValueError:
            return []
        return [d for d in data if isinstance(d, dict) and d.get("name")] if isinstance(data, list) else []
