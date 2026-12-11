from dos2helper.party import (
    DEFAULT_PARTY, load_party, merge_party, party_summary, save_party,
)


def test_merge_updates_only_given_fields():
    party = {"Lohse": {"name": "Lohse", "attributes": {"Int": 26}, "civil": {"Persuasion": 1}, "tags": ["Jester"]}}
    new, changed = merge_party(party, [{"name": "Lohse", "civil": {"Persuasion": 5}, "attributes": None}])
    assert new["Lohse"]["civil"]["Persuasion"] == 5
    assert new["Lohse"]["attributes"]["Int"] == 26
    assert new["Lohse"]["tags"] == ["Jester"]
    assert changed == ["Lohse"]
    assert party["Lohse"]["civil"]["Persuasion"] == 1  # original untouched


def test_merge_tags_replace_and_unknown_adds():
    new, changed = merge_party({}, [{"name": "Fane", "tags": ["Undead", "Scholar"]}])
    assert new["Fane"]["tags"] == ["Undead", "Scholar"]
    assert changed == ["Fane"]


def test_merge_matches_name_case_insensitively():
    party = {"Sebille": {"name": "Sebille", "civil": {}}}
    new, _ = merge_party(party, [{"name": "SEBILLE", "civil": {"Sneaking": 3}}])
    assert list(new) == ["Sebille"]
    assert new["Sebille"]["civil"]["Sneaking"] == 3


def test_round_trip_and_corrupt_file(tmp_path):
    p = tmp_path / "party.json"
    save_party(DEFAULT_PARTY, p)
    assert load_party(p) == DEFAULT_PARTY
    p.write_text("[[broken", encoding="utf-8")
    assert load_party(p) == {}
    assert (tmp_path / "party.json.bak").read_text(encoding="utf-8") == "[[broken"


def test_missing_file_returns_default(tmp_path):
    assert load_party(tmp_path / "none.json") == DEFAULT_PARTY


def test_summary_lists_everyone():
    text = party_summary(DEFAULT_PARTY)
    for name in ("Radis", "The Red Prince", "Lohse", "Sebille"):
        assert name in text
