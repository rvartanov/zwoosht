from zwoosht.profiles import BUTTONS, PROFILES, known


def test_the_built_in_profiles_are_valid() -> None:
    for actions in PROFILES.values():
        assert set(actions) <= BUTTONS
        assert all(known(action) for action in actions.values())


def test_an_action_is_one_known_word() -> None:
    assert known("switch") and known("none") and known("key up") and known("camera")
    assert not any(known(a) for a in ("", "key", "key ", "key up up", "media up", "keys up"))
