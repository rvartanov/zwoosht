from pathlib import Path

import pytest

from zwoosht.profiles import BUTTONS, PROFILES, known, load


def test_the_built_in_profiles_are_valid() -> None:
    for actions in PROFILES.values():
        assert set(actions) <= BUTTONS
        assert all(known(action) for action in actions.values())


def test_a_file_changes_only_what_it_names(tmp_path: Path) -> None:
    path = tmp_path / "profiles.toml"
    path.write_text('[media]\ny = "media next"\nz = "none"\n')
    profiles = load(path)
    assert profiles["media"]["y"] == "media next"
    assert "z" not in profiles["media"]
    assert profiles["media"]["a"] == PROFILES["media"]["a"]
    assert profiles["mywhoosh"] == PROFILES["mywhoosh"]
    assert "z" in PROFILES["media"]


@pytest.mark.parametrize(
    "text",
    ['[other]\ny = "none"', '[media]\nq = "none"', '[media]\ny = "key up up"', "[media]\ny = 1"],
)
def test_a_mistake_is_named(tmp_path: Path, text: str) -> None:
    path = tmp_path / "profiles.toml"
    path.write_text(text)
    with pytest.raises(ValueError, match="unknown"):
        load(path)


def test_the_example_loads() -> None:
    load(Path(__file__).parent.parent / "deploy" / "profiles.example.toml")
