from types import SimpleNamespace

import anthropic
import pytest

try:  # newer anthropic SDKs ship their HTTP client as httpx2
    import httpx2 as httpx
except ImportError:
    import httpx

from dos2helper.advisor import ALLOWED_DOMAINS, Advisor, AdvisorError


def text_block(t):
    return SimpleNamespace(type="text", text=t)


class FakeMessages:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def fake_client(*replies):
    return SimpleNamespace(messages=FakeMessages(replies))


def msg(blocks, stop="end_turn"):
    return SimpleNamespace(content=blocks, stop_reason=stop)


def test_advise_sends_image_party_and_web_search():
    client = fake_client(msg([text_block("✅ ข้อ 2"), text_block("\n❓ ความมั่นใจ: สูง")]))
    out = Advisor(client, "m").advise(b"jpegbytes", "- Lohse ...")
    assert out == "✅ ข้อ 2\n❓ ความมั่นใจ: สูง"
    call = client.messages.calls[0]
    assert call["model"] == "m"
    content = call["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert content[0]["source"]["media_type"] == "image/jpeg"
    assert any("- Lohse ..." in c.get("text", "") for c in content)
    tool = call["tools"][0]
    assert tool["type"] == "web_search_20250305"
    assert tool["allowed_domains"] == ALLOWED_DOMAINS
    assert ALLOWED_DOMAINS == ["divinityoriginalsin2.wiki.fextralife.com", "gamepressure.com"]


def test_pause_turn_continues():
    first = msg([SimpleNamespace(type="server_tool_use", text=None)], stop="pause_turn")
    client = fake_client(first, msg([text_block("done")]))
    assert Advisor(client, "m").advise(b"x", "") == "done"
    second = client.messages.calls[1]["messages"]
    assert second[-1]["role"] == "assistant"


def test_read_party_parses_json_in_prose():
    reply = 'นี่คือข้อมูล:\n```json\n[{"name": "Lohse", "civil": {"Persuasion": 5}}]\n```'
    out = Advisor(fake_client(msg([text_block(reply)])), "m").read_party(b"x")
    assert out == [{"name": "Lohse", "civil": {"Persuasion": 5}}]


def test_read_party_not_a_sheet_returns_empty():
    out = Advisor(fake_client(msg([text_block("[]")])), "m").read_party(b"x")
    assert out == []
    out = Advisor(fake_client(msg([text_block("ไม่ใช่หน้า character sheet")])), "m").read_party(b"x")
    assert out == []


def test_auth_error_becomes_thai_message():
    resp = httpx.Response(401, request=httpx.Request("POST", "https://api.anthropic.com"))
    err = anthropic.AuthenticationError("bad key", response=resp, body=None)
    with pytest.raises(AdvisorError) as e:
        Advisor(fake_client(err), "m").advise(b"x", "")
    assert "API key" in str(e.value)


def test_connection_error_becomes_thai_message():
    err = anthropic.APIConnectionError(request=httpx.Request("POST", "https://api.anthropic.com"))
    with pytest.raises(AdvisorError) as e:
        Advisor(fake_client(err), "m").advise(b"x", "")
    assert "อินเทอร์เน็ต" in str(e.value)
