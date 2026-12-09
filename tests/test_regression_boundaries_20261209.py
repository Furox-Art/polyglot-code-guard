"""Regression tests for .C discovery, duplicate config sections, and strict counts."""

from __future__ import annotations

import pytest

from polyguard.runner import (
    _as_nonnegative_int,
    _default_plans,
    _javascript_junit_evidence,
    _load_config,
    _parse_trx,
    discover,
)


def test_uppercase_c_extension_is_cpp_unit_and_plan(tmp_path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "CMakeLists.txt").write_text(
        "enable_testing()\n"
        "add_executable(math_tests tests/test_math.C)\n"
        "add_test(NAME math COMMAND math_tests)\n",
        encoding="utf-8",
    )
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_math.C").write_text(
        "#include <cassert>\nint main() { assert(1); }\n", encoding="utf-8")
    languages = [language for language, _commands in discover(tmp_path)]
    assert languages == ["cpp"]


def test_default_plans_c_and_cpp_do_not_share_list() -> None:
    from pathlib import Path

    root = Path(".")
    files = [root / "CMakeLists.txt", root / "a.c", root / "b.cpp"]
    plans = _default_plans(root, files)
    assert plans["c"] is not plans["cpp"]
    plans["c"].append(["mutated"])
    assert ["mutated"] not in plans["cpp"]


def test_duplicate_aliased_checks_sections_rejected(tmp_path) -> None:  # type: ignore[no-untyped-def]
    config = tmp_path / "polyguard.toml"
    config.write_text(
        "[checks.py]\n"
        "commands = [[\"python\", \"-m\", \"unittest\"]]\n"
        "test_patterns = [\"test_*.py\"]\n"
        "[checks.python]\n"
        "commands = [[\"python\", \"-m\", \"pytest\"]]\n"
        "test_patterns = [\"test_*.py\"]\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate"):
        _load_config(tmp_path, config)


@pytest.mark.parametrize("raw", ["-1", "+1", " 1", "²", "1.0", ""])
def test_javascript_junit_rejects_non_ascii_or_signed_skipped(raw: str) -> None:
    output = (
        '<?xml version="1.0"?><testsuites tests="1" skipped="' + raw + '">'
        '<testsuite name="s" tests="1" skipped="' + raw + '">'
        '<testcase name="a.test.js"/></testsuite></testsuites>'
    )
    passed, _evidence = _javascript_junit_evidence(output, None, set())
    assert passed is None


def test_trx_rejects_non_ascii_counter(tmp_path) -> None:  # type: ignore[no-untyped-def]
    report = tmp_path / "results.trx"
    report.write_text(
        '<TestRun><ResultSummary><Counters total="1" executed="1" passed="1" '
        'failed="²" error="0" aborted="0" timeout="0" notExecuted="0" '
        'inconclusive="0" notRunnable="0"/></ResultSummary>'
        '<Results><UnitTestResult outcome="Passed"/></Results></TestRun>',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        _parse_trx(report)


@pytest.mark.parametrize("raw", ["-5", "²", "1.0", "abc"])
def test_as_nonnegative_int_is_strict(raw: str) -> None:
    with pytest.raises(ValueError):
        _as_nonnegative_int(raw)


def test_peer_dependencies_select_js_runner(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import json as _json

    package = tmp_path / "package.json"
    package.write_text(_json.dumps({
        "name": "x",
        "peerDependencies": {"vitest": "^1.0.0"},
    }), encoding="utf-8")
    test_file = tmp_path / "x.test.ts"
    test_file.write_text("import {test} from 'vitest'\n", encoding="utf-8")
    plans = _default_plans(tmp_path, [package, test_file])
    assert plans["javascript"][0] == ["npx", "--no-install", "vitest", "run"]
