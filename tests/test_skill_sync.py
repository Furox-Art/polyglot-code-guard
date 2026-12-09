"""The two shipped SKILL.md copies must stay byte-identical."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_skill_md_copies_are_identical() -> None:
    root_copy = (ROOT / "SKILL.md").read_bytes()
    package_copy = (ROOT / "src" / "polyguard" / "SKILL.md").read_bytes()
    assert root_copy == package_copy
