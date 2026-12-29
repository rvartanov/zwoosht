import json
from pathlib import Path

import pytest

from zwoosht.profiles import PROFILES
from zwoosht.settings import Settings


def test_a_change_survives_a_restart_and_only_the_change_is_kept(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    settings = Settings(path)
    settings.map("media", {"y": "media next", "z": "none"})
    settings.choose("media")
    settings.allow_link(False)
    assert json.loads(path.read_text())["buttons"] == {"media": {"y": "media next", "z": "none"}}

    again = Settings(path)
    assert (again.choice, again.link) == ("media", False)
    assert again.profiles["media"]["y"] == "media next"
    assert "z" not in again.profiles["media"]
    assert again.profiles["mywhoosh"] == PROFILES["mywhoosh"]
    assert "z" in PROFILES["media"]


def test_back_to_the_built_in_action_leaves_nothing_behind(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    settings = Settings(path)
    settings.map("media", {"y": "none"})
    settings.map("media", {"y": PROFILES["media"]["y"]})
    assert json.loads(path.read_text())["buttons"] == {}


@pytest.mark.parametrize(
    "text",
    [
        "{",
        "[]",
        "{}",
        '{"choice": "other", "link": true, "buttons": {}}',
        '{"choice": "media", "link": true, "buttons": {"media": {"y": "key f", "q": "none"}}}',
    ],
)
def test_a_broken_file_gives_the_built_in_settings(tmp_path: Path, text: str) -> None:
    path = tmp_path / "settings.json"
    path.write_text(text)
    settings = Settings(path)
    assert settings.choice == "auto"
    assert settings.profiles == PROFILES


@pytest.mark.parametrize(
    ("profile", "changes"),
    [("other", {"y": "none"}), (["media"], {}), ("media", {}), ("media", {"y": 1})],
)
def test_a_wrong_change_is_refused(profile: object, changes: object) -> None:
    settings = Settings()
    with pytest.raises(ValueError, match=r"unknown|no buttons"):
        settings.map(profile, changes)
    assert settings.profiles == PROFILES
