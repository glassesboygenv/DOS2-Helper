"""Party data: who is in the team and what they can do in conversations."""
from __future__ import annotations

import copy
import json
from pathlib import Path

ATTRS = ("Str", "Fin", "Int", "Con", "Mem", "Wits")


def _char(name, race, origin, values, notes):
    return {
        "name": name,
        "race": race,
        "origin": origin,
        "level": 17,
        "attributes": dict(zip(ATTRS, values)),
        "civil": {},
        "tags": [],
        "notes": notes,
    }


# From the user's character-sheet screenshots, 2026-12-11.
DEFAULT_PARTY: dict[str, dict] = {
    c["name"]: c
    for c in (
        _char("Radis", "Human", "Custom (main character)", (14, 22, 10, 12, 41, 20),
              "Scoundrel 5, Necromancer 4, Polymorph 3, Leadership 2"),
        _char("The Red Prince", "Lizard", "The Red Prince", (26, 24, 15, 18, 22, 13),
              "Retribution 3, tank"),
        _char("Lohse", "Human", "Lohse", (17, 10, 26, 14, 30, 19),
              "Hydrosophist 5, Occultist 5, Aerotheurge 4"),
        _char("Sebille", "Elf", "Sebille", (14, 23, 14, 12, 20, 26),
              "Warfare 4, Huntsman 4, Hydrosophist 4, Pyrokinetic 4, ranged"),
    )
}


def load_party(path: Path) -> dict[str, dict]:
    path = Path(path)
    if not path.exists():
        return copy.deepcopy(DEFAULT_PARTY)
    text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("party.json must be an object")
        return data
    except ValueError:
        path.with_name(path.name + ".bak").write_text(text, encoding="utf-8")
        return {}


def save_party(party: dict[str, dict], path: Path) -> None:
    Path(path).write_text(json.dumps(party, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_party(party: dict[str, dict], updates: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """Apply updates read from a screenshot. Only non-empty fields overwrite."""
    new = copy.deepcopy(party)
    changed: list[str] = []
    for upd in updates:
        if not isinstance(upd, dict) or not upd.get("name"):
            continue
        name = str(upd["name"]).strip()
        key = next((k for k in new if k.lower() == name.lower()), name)
        char = new.setdefault(key, {"name": key, "attributes": {}, "civil": {}, "tags": []})
        for field, value in upd.items():
            if field == "name" or value is None:
                continue
            if isinstance(value, dict):
                char.setdefault(field, {}).update({k: v for k, v in value.items() if v is not None})
            else:
                char[field] = value
        if key not in changed:
            changed.append(key)
    return new, changed


def party_summary(party: dict[str, dict]) -> str:
    if not party:
        return "(ยังไม่มีข้อมูลปาร์ตี้)"
    lines = []
    for c in party.values():
        attrs = ", ".join(f"{k} {v}" for k, v in (c.get("attributes") or {}).items())
        civil = ", ".join(f"{k} {v}" for k, v in (c.get("civil") or {}).items()) or "ไม่ทราบ"
        tags = ", ".join(c.get("tags") or []) or "ไม่ทราบ"
        lines.append(
            f"- {c.get('name')} ({c.get('race', '?')}, origin: {c.get('origin', '?')}, lv {c.get('level', '?')}): "
            f"{attrs}; Civil: {civil}; Tags: {tags}; {c.get('notes', '')}".rstrip("; ")
        )
    return "\n".join(lines)
