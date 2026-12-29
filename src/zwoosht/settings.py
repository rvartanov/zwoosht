"""What a person chose on the page, kept in one JSON file."""

import json
import logging
import os
from pathlib import Path

from zwoosht.profiles import BUTTONS, NONE, PROFILES, Profiles, known

log = logging.getLogger(__name__)

CHOICES = ("auto", *PROFILES)


class Settings:
    """The file holds only what differs from the built-in profiles."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path
        self.choice = "auto"
        self.link = True
        self.profiles: Profiles = {name: dict(actions) for name, actions in PROFILES.items()}
        if path and path.exists():
            try:
                self.read(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError, LookupError, TypeError) as problem:
                log.error("settings: %s; the built-in ones are used", problem)

    def read(self, data: dict[str, object]) -> None:
        # Check everything before the first change: a broken file changes nothing.
        choice, link, buttons = data["choice"], data["link"], data["buttons"]
        if choice not in CHOICES or not isinstance(link, bool) or not isinstance(buttons, dict):
            raise ValueError("unknown value in the file")
        for profile, changes in buttons.items():
            self.check(profile, changes)
        self.choice, self.link = str(choice), link
        for profile, changes in buttons.items():
            self.put(profile, changes)

    @staticmethod
    def check(profile: object, changes: object) -> None:
        if not isinstance(profile, str) or profile not in PROFILES:
            raise ValueError("unknown profile")
        if not isinstance(changes, dict) or not changes:
            raise ValueError("no buttons")
        for button, action in changes.items():
            if button not in BUTTONS or not isinstance(action, str) or not known(action):
                raise ValueError("unknown button or action")

    def put(self, profile: str, changes: dict[str, str]) -> None:
        for button, action in changes.items():
            if action == NONE:
                self.profiles[profile].pop(button, None)
            else:
                self.profiles[profile][button] = action

    def map(self, profile: object, changes: object) -> None:
        self.check(profile, changes)
        assert isinstance(profile, str) and isinstance(changes, dict)  # noqa: S101
        self.put(profile, changes)
        self.save()

    def choose(self, choice: object) -> None:
        if choice not in CHOICES:
            raise ValueError("unknown profile")
        self.choice = str(choice)
        self.save()

    def allow_link(self, on: object) -> None:
        if not isinstance(on, bool):
            raise ValueError("on must be true or false")
        self.link = on
        self.save()

    def shown(self) -> dict[str, object]:
        return {
            "choice": self.choice,
            "link": self.link,
            "buttons": {name: full(actions) for name, actions in self.profiles.items()},
        }

    def save(self) -> None:
        if self.path is None:
            return
        changes: Profiles = {}
        for name, actions in self.profiles.items():
            built_in = full(PROFILES[name])
            if different := {b: a for b, a in full(actions).items() if built_in[b] != a}:
                changes[name] = different
        data = {"choice": self.choice, "link": self.link, "buttons": changes}
        new = self.path.with_suffix(".new")
        with new.open("w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        new.replace(self.path)


def full(actions: dict[str, str]) -> dict[str, str]:
    """Every button, also the ones that do nothing."""
    return {button: actions.get(button, NONE) for button in sorted(BUTTONS)}
