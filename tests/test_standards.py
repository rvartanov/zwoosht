"""The standards page stays true to the repository."""

import re
from pathlib import Path

ROOT = Path(__file__).parent.parent
PAGE = (ROOT / "docs" / "standards.md").read_text(encoding="utf-8")


def test_applied_versions_are_recorded_for_the_check_from_outside() -> None:
    # The check in the repository of the standards reads this format.
    rows = re.findall(
        r"^\|\s*`((?:docs|templates)/[\w.-]+\.md)`\s*\|\s*`([0-9a-f]{64})`\s*\|", PAGE, re.M
    )
    assert "templates/CHANGELOG.md" in [path for path, _ in rows]


def test_one_rules_file_that_points_to_the_standards() -> None:
    assert (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
    for name in ("AGENTS.md", "SECURITY.md"):
        assert "docs/standards.md" in (ROOT / name).read_text(encoding="utf-8")


def test_nothing_of_the_template_is_left_to_fill_in() -> None:
    for name in ("AGENTS.md", "README.md", "README.nl.md", "SECURITY.md", "docs/standards.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not re.search(r"__[A-Z_]+__", text), name


def test_actions_are_pinned_to_a_commit() -> None:
    for path in (ROOT / ".github" / "workflows").glob("*.yml"):
        for used in re.findall(r"uses:\s*(\S+)", path.read_text(encoding="utf-8")):
            assert used.startswith("./") or re.search(r"@[0-9a-f]{40}$", used), f"{path}: {used}"
