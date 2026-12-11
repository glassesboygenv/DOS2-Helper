from dos2helper.config import Config, load_config, save_config


def test_round_trip(tmp_path):
    p = tmp_path / "config.json"
    save_config(Config(api_key="sk-test", model="m1"), p)
    cfg = load_config(p)
    assert cfg.api_key == "sk-test"
    assert cfg.model == "m1"


def test_missing_file_gives_defaults(tmp_path):
    cfg = load_config(tmp_path / "nope.json")
    assert cfg.api_key == ""
    assert cfg.model == "claude-sonnet-5-5"


def test_corrupt_file_gives_defaults(tmp_path):
    p = tmp_path / "config.json"
    p.write_text("{not json", encoding="utf-8")
    assert load_config(p).api_key == ""
