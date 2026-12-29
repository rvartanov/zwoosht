"""What each button does, per profile."""

import tomllib
from pathlib import Path

from zwoosht.handlebar import MASKS, PADDLES

type Profiles = dict[str, dict[str, str]]

BUTTONS = {*MASKS, *PADDLES.values()}
MYWHOOSH = {
    "harder", "easier", "steer_left", "steer_right", "camera", "uturn", "tuck", "emote",
}  # fmt: skip
KEYS = {
    "enter": 0x28, "escape": 0x29, "backspace": 0x2A, "tab": 0x2B, "space": 0x2C,
    "right": 0x4F, "left": 0x50, "down": 0x51, "up": 0x52,
    **{chr(97 + n): 0x04 + n for n in range(26)},
    **{str((n + 1) % 10): 0x1E + n for n in range(10)},
}  # fmt: skip
MEDIA = {
    "play": 0xCD, "next": 0xB5, "previous": 0xB6, "louder": 0xE9, "softer": 0xEA, "mute": 0xE2,
    "home": 0x223,
}  # fmt: skip

PROFILES: Profiles = {
    "mywhoosh": {
        "shift_up_r": "harder", "shift_dn_r": "harder",
        "shift_up_l": "easier", "shift_dn_l": "easier",
        "left": "steer_left", "right": "steer_right",
        "paddle_l": "steer_left", "paddle_r": "steer_right",
        "up": "key up", "down": "key down", "a": "key enter", "b": "key escape",
        "y": "camera", "z": "uturn", "powerup_l": "tuck", "powerup_r": "emote",
    },
    "media": {
        "shift_up_r": "media louder", "shift_dn_r": "media softer",
        "shift_up_l": "media next", "shift_dn_l": "media previous",
        "left": "key left", "right": "key right", "up": "key up", "down": "key down",
        "a": "key enter", "b": "key escape", "y": "media play", "z": "key space",
        "powerup_l": "media mute", "powerup_r": "media play",
    },
}  # fmt: skip


def known(action: str) -> bool:
    kind, _, name = action.partition(" ")
    if name:
        return name in {"key": KEYS, "media": MEDIA}.get(kind, {})
    return action in MYWHOOSH or action == "none"


def load(path: Path) -> Profiles:
    """The built-in profiles with the changes in a TOML file: a table per profile."""
    changes = tomllib.loads(path.read_text(encoding="utf-8"))
    profiles = {name: dict(actions) for name, actions in PROFILES.items()}
    for name, actions in changes.items():
        if name not in profiles or not isinstance(actions, dict):
            raise ValueError(f"unknown profile: {name}")
        for button, action in actions.items():
            if button not in BUTTONS:
                raise ValueError(f"unknown button in {name}: {button}")
            if not isinstance(action, str) or not known(action):
                raise ValueError(f"unknown action for {name}.{button}: {action}")
            if action == "none":
                profiles[name].pop(button, None)
            else:
                profiles[name][button] = action
    return profiles
