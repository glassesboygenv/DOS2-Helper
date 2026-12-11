"""Settings and data folder for DOS2 Helper."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_MODEL = "claude-sonnet-5-5"


def data_dir() -> Path:
    base = os.environ.get("APPDATA")
    path = Path(base) / "DOS2Helper" if base else Path.home() / ".dos2helper"
    path.mkdir(parents=True, exist_ok=True)
    return path


@dataclass
class Config:
    api_key: str = ""
    model: str = DEFAULT_MODEL


def load_config(path: Path) -> Config:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Config()
    if not isinstance(raw, dict):
        return Config()
    return Config(
        api_key=str(raw.get("api_key", "")),
        model=str(raw.get("model") or DEFAULT_MODEL),
    )


def save_config(cfg: Config, path: Path) -> None:
    Path(path).write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
