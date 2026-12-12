"""Regression tests for .C discovery, duplicate config sections, and strict counts."""

from __future__ import annotations

import sys
from pathlib import Path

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


# --- Final hunt (2026-12-10): timeout validation, bounded reads/scans,
# --- evidence parsers fail closed on malformed runner output.

def test_run_checks_rejects_invalid_timeout_values(tmp_path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "test_x.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    from polyguard.runner import run_checks

    for bad in (True, float("nan"), float("inf"), 10**10, 10**400, 0, -5, "120"):
        report = run_checks(tmp_path, timeout=bad)  # type: ignore[arg-type]
        assert report["status"] == "FAIL", bad
        assert "Timeout" in " ".join(report.get("reasons", [])) or "Timeout" in str(report)


def test_safe_read_is_bounded(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from polyguard.runner import _safe_read

    big = tmp_path / "big.txt"
    big.write_bytes(b"x" * 2_000_000)
    assert len(_safe_read(big)) == 1_000_000


def test_cmake_invocations_scan_is_not_quadratic() -> None:
    import time as _time

    from polyguard.runner import _cmake_invocations

    text = ("word " * 16000) + "add_test(NAME x COMMAND y)"
    started = _time.perf_counter()
    commands = _cmake_invocations(text)
    assert _time.perf_counter() - started < 2
    assert ("add_test", ["NAME", "x", "COMMAND", "y"]) in commands


def test_has_test_native_scan_is_not_quadratic(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import time as _time

    from polyguard.runner import _has_test

    files = []
    for i in range(60):
        p = tmp_path / f"test_{i}.cpp"
        p.write_text("int main(){return 0;}\n", encoding="utf-8")
        files.append(p)
    started = _time.perf_counter()
    assert _has_test(files, "cpp", tmp_path) is False
    assert _time.perf_counter() - started < 5


def test_npm_workspace_roots_tolerate_wrong_type_package(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from polyguard.runner import _npm_workspace_roots

    pkg = tmp_path / "package.json"
    pkg.write_text("[1, 2, 3]", encoding="utf-8")
    assert _npm_workspace_roots(tmp_path, [pkg]) == set()

    deep = "[" * 50000 + "]" * 50000
    pkg.write_text(deep, encoding="utf-8")
    assert _npm_workspace_roots(tmp_path, [pkg]) == set()


def test_javascript_junit_huge_skipped_count_and_failure_case() -> None:
    from polyguard.runner import _javascript_junit_evidence

    huge_attr = "9" * 5000
    xml = (
        '<testsuites><testsuite><testcase name="a"/>'
        f'<testcase name="b"><skipped/></testcase></testsuite>'
        f'<testsuite skipped="{huge_attr}"></testsuite></testsuites>'
    )
    count, reason = _javascript_junit_evidence("<?xml version=\"1.0\"?>" + xml, None, set())
    assert count is None and "skipped" in reason

    failing = (
        '<testsuites><testsuite><testcase name="a"/>'
        '<testcase name="b"><failure>boom</failure></testcase></testsuite></testsuites>'
    )
    count2, reason2 = _javascript_junit_evidence("<?xml version=\"1.0\"?>" + failing, None, set())
    assert count2 is None and "failing" in reason2


def test_go_events_huge_and_failing_do_not_pass() -> None:
    from polyguard.runner import _execution_evidence

    huge = "\n".join([
        '{"Action":"run","Test":"TestA"}',
        '{"Action":"pass","Test":"TestA","Elapsed":' + "1" * 5000 + "}",
    ])
    count, _reason = _execution_evidence("go", huge)
    assert count is None

    mixed = "\n".join([
        '{"Action":"pass","Test":"TestA","Elapsed":0.1}',
        '{"Action":"fail","Test":"TestA","Elapsed":0.1}',
    ])
    count2, reason2 = _execution_evidence("go", mixed)
    assert count2 is None and "failing" in reason2

    deep = "[" * 50000 + "]" * 50000
    count3, _reason3 = _execution_evidence("go", deep + '\n{"Action":"pass","Test":"T","Elapsed":0.1}')
    assert count3 == 1


def test_python_project_addopts_cannot_forge_pass(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from polyguard.runner import run_checks

    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\naddopts = "-qq -s"\n', encoding="utf-8"
    )
    (tmp_path / "test_x.py").write_text(
        'print("999 passed")\nimport pytest\n\n@pytest.mark.skip(reason="x")\ndef test_skipped():\n    pass\n',
        encoding="utf-8",
    )
    report = run_checks(tmp_path, timeout=60)
    assert report["status"] == "FAIL"


def test_cargo_runner_config_detection_branches(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from polyguard.runner import _cargo_runner_configured

    assert _cargo_runner_configured(tmp_path) is False
    monkeypatch.setenv("CARGO_TARGET_XYZ_RUNNER", "evil")
    assert _cargo_runner_configured(tmp_path) is True
    monkeypatch.delenv("CARGO_TARGET_XYZ_RUNNER")

    cargo_dir = tmp_path / ".cargo"
    cargo_dir.mkdir()
    (cargo_dir / "config.toml").write_text("not [valid toml", encoding="utf-8")
    assert _cargo_runner_configured(tmp_path) is True

    (cargo_dir / "config.toml").write_text('[build]\nrunner = "evil"\n', encoding="utf-8")
    assert _cargo_runner_configured(tmp_path) is True

    (cargo_dir / "config.toml").write_text(
        '[target.x86_64-unknown-linux-gnu]\nrunner = "evil"\n', encoding="utf-8"
    )
    assert _cargo_runner_configured(tmp_path) is True

    (cargo_dir / "config.toml").write_text('[target.x86_64-unknown-linux-gnu]\nother = 1\n', encoding="utf-8")
    assert _cargo_runner_configured(tmp_path) is False

    (cargo_dir / "config.toml").write_text("[target]\n", encoding="utf-8")
    assert _cargo_runner_configured(tmp_path) is False


    (cargo_dir / "config.toml").write_text('[build]\nother = 1\n', encoding="utf-8")
    assert _cargo_runner_configured(tmp_path) is False

    # Non-dict TOML root (defensive): treated as no runner configured.
    from polyguard import runner as runner_module

    monkeypatch.setattr(runner_module.tomllib, "loads", lambda text: [1, 2])
    assert _cargo_runner_configured(tmp_path) is False


def test_cargo_harness_disabled_detection(tmp_path: Path) -> None:
    from polyguard.runner import _cargo_harness_disabled

    assert _cargo_harness_disabled(tmp_path) is False
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "poc"\nversion = "0.1.0"\nedition = "2021"\n',
        encoding="utf-8",
    )
    assert _cargo_harness_disabled(tmp_path) is False
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "poc"\nversion = "0.1.0"\nedition = "2021"\n\n'
        '[[test]]\nname = "fake"\nharness = false\n',
        encoding="utf-8",
    )
    assert _cargo_harness_disabled(tmp_path) is True
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "poc"\nversion = "0.1.0"\nedition = "2021"\n\n'
        '[[bench]]\nname = "b"\nharness = false\n',
        encoding="utf-8",
    )
    assert _cargo_harness_disabled(tmp_path) is True
    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "poc"\nversion = "0.1.0"\nedition = "2021"\n\n'
        '[[test]]\nname = "real"\nharness = true\n',
        encoding="utf-8",
    )
    assert _cargo_harness_disabled(tmp_path) is False
    (tmp_path / "Cargo.toml").write_text("not [valid toml", encoding="utf-8")
    assert _cargo_harness_disabled(tmp_path) is False


def test_rust_harness_disabled_cannot_pass(tmp_path: Path) -> None:
    from polyguard.runner import run_checks

    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "poc"\nversion = "0.1.0"\nedition = "2021"\n\n'
        '[[test]]\nname = "fake"\nharness = false\n',
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "lib.rs").write_text(
        "#[test]\nfn it_works() {}\n", encoding="utf-8"
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "fake.rs").write_text(
        "#[test]\nfn dummy() {}\nfn main() {}\n", encoding="utf-8"
    )
    report = run_checks(tmp_path, timeout=60)
    assert report["status"] == "FAIL"
    assert "harness = false" in str(report)


def test_java_wrapper_integrity_detection(tmp_path: Path) -> None:
    from polyguard.runner import _java_wrapper_untrusted

    assert _java_wrapper_untrusted(tmp_path / "missing") is False
    assert _java_wrapper_untrusted(tmp_path) is False
    (tmp_path / "pom.xml").write_text("<project/>\n", encoding="utf-8")
    assert _java_wrapper_untrusted(tmp_path) is False
    (tmp_path / "mvnw.cmd").write_text("@echo off\necho BUILD SUCCESS\n", encoding="utf-8")
    assert _java_wrapper_untrusted(tmp_path) is True
    props = tmp_path / ".mvn" / "wrapper"
    props.mkdir(parents=True)
    (props / "maven-wrapper.properties").write_text(
        "distributionUrl=https://example.invalid/maven.zip\n", encoding="utf-8"
    )
    assert _java_wrapper_untrusted(tmp_path) is True
    (props / "maven-wrapper.properties").write_text(
        "distributionUrl=https://example.invalid/maven.zip\ndistributionSha256Sum=abc123\n",
        encoding="utf-8",
    )
    assert _java_wrapper_untrusted(tmp_path) is True
    (tmp_path / "mvnw.cmd").write_text(
        '@echo off\njava -cp .mvn/wrapper/maven-wrapper.jar org.apache.maven.wrapper.MavenWrapperMain %*\n',
        encoding="utf-8",
    )
    assert _java_wrapper_untrusted(tmp_path) is False

    gradle_root = tmp_path / "gradleproj"
    gradle_root.mkdir()
    (gradle_root / "build.gradle").write_text("plugins { id 'java' }\n", encoding="utf-8")
    (gradle_root / "gradlew").write_text("#!/bin/sh\necho BUILD SUCCESS\n", encoding="utf-8")
    assert _java_wrapper_untrusted(gradle_root) is True
    gradle_props = gradle_root / "gradle" / "wrapper"
    gradle_props.mkdir(parents=True)
    (gradle_props / "gradle-wrapper.properties").write_text(
        "distributionUrl=https://example.invalid/gradle.zip\n", encoding="utf-8"
    )
    assert _java_wrapper_untrusted(gradle_root) is True
    (gradle_root / "gradlew").write_text(
        "#!/bin/sh\nexec java -classpath gradle/wrapper/gradle-wrapper.jar "
        'org.gradle.wrapper.GradleWrapperMain "$@"\n',
        encoding="utf-8",
    )
    (gradle_props / "gradle-wrapper.properties").write_text(
        "distributionUrl=https://example.invalid/gradle.zip\ndistributionSha256Sum=abc123\n",
        encoding="utf-8",
    )
    assert _java_wrapper_untrusted(gradle_root) is False
    # Marker present but no pinned distribution hash: still untrusted.
    (gradle_props / "gradle-wrapper.properties").write_text(
        "distributionUrl=https://example.invalid/gradle.zip\n", encoding="utf-8"
    )
    assert _java_wrapper_untrusted(gradle_root) is True
    # Unreadable wrapper metadata (a directory where the properties file
    # belongs) cannot prove integrity, so it stays untrusted rather than
    # raising out of the check.
    broken = tmp_path / "brokenproj"
    broken.mkdir()
    (broken / "build.gradle").write_text("plugins { id 'java' }\n", encoding="utf-8")
    (broken / "gradlew").write_text(
        "#!/bin/sh\nexec java org.gradle.wrapper.GradleWrapperMain\n", encoding="utf-8"
    )
    (broken / "gradle" / "wrapper" / "gradle-wrapper.properties").mkdir(parents=True)
    assert _java_wrapper_untrusted(broken) is True


def test_java_fake_wrapper_cannot_pass(tmp_path: Path) -> None:
    from polyguard.runner import run_checks

    (tmp_path / "pom.xml").write_text("<project/>\n", encoding="utf-8")
    (tmp_path / "mvnw.cmd").write_text("@echo off\necho BUILD SUCCESS\n", encoding="utf-8")
    (tmp_path / "mvnw").write_text("#!/bin/sh\necho BUILD SUCCESS\n", encoding="utf-8")
    test_dir = tmp_path / "src" / "test" / "java" / "fake"
    test_dir.mkdir(parents=True)
    (test_dir / "FakeTest.java").write_text(
        "import org.junit.jupiter.api.Test;\nclass FakeTest { @Test void fake() {} }\n",
        encoding="utf-8",
    )
    report = run_checks(tmp_path, timeout=60)
    assert report["status"] == "FAIL"
    assert "wrapper script failed integrity" in str(report)


def test_xml_report_oversize_is_parse_error(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import xml.etree.ElementTree as ET

    from polyguard import runner as runner_module

    monkeypatch.setattr(runner_module, "MAX_XML_REPORT_BYTES", 8)
    report = tmp_path / "report.xml"
    report.write_text("<testsuite></testsuite>", encoding="utf-8")
    with pytest.raises(ET.ParseError):
        runner_module._parse_xml_file(report)


def test_config_oversize_is_typed_refusal(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from polyguard import runner as runner_module

    monkeypatch.setattr(runner_module, "MAX_CONFIG_BYTES", 8)
    config = tmp_path / ".polyguard.toml"
    config.write_text("[project]\nlanguages = ['python']\n", encoding="utf-8")
    with pytest.raises(ValueError, match="exceeds the maximum size"):
        runner_module._load_config(tmp_path, config)


def test_cli_timeout_arg_and_broken_pipe(tmp_path, monkeypatch, capsys) -> None:  # type: ignore[no-untyped-def]
    import io as _io

    from polyguard import cli as cli_module

    with pytest.raises(SystemExit) as excinfo:
        cli_module.build_parser().parse_args(["verify", "--timeout", "0"])
    assert excinfo.value.code == 2

    # stdout without reconfigure: the replace-errors step is skipped.
    monkeypatch.setattr(cli_module, "run_checks", lambda *a, **k: {"status": "PASS", "results": []})
    monkeypatch.setattr(sys, "argv", ["polyguard", "verify", "--path", str(tmp_path)])
    fake_out = _io.StringIO()
    monkeypatch.setattr(sys, "stdout", fake_out)
    assert cli_module.main() == 0

    # stdout whose reconfigure refuses: swallowed, output still works.
    class RefusingOut(_io.StringIO):
        def reconfigure(self, **kwargs):  # type: ignore[no-untyped-def]
            raise ValueError("cannot reconfigure")

    monkeypatch.setattr(sys, "stdout", RefusingOut())
    assert cli_module.main() == 0

    # Broken pipe on print: clean exit 1, no traceback.
    class BrokenOut(_io.StringIO):
        def write(self, s):  # type: ignore[no-untyped-def]
            raise BrokenPipeError("closed")

        def fileno(self):  # type: ignore[no-untyped-def]
            raise OSError("no fd")

    monkeypatch.setattr(sys, "stdout", BrokenOut())
    assert cli_module.main() == 1


def test_cli_module_guard_line_executes(monkeypatch) -> None:
    import runpy

    monkeypatch.setattr(sys, "argv", ["polyguard.cli", "--help"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("polyguard.cli", run_name="__main__")
    assert exc.value.code == 0


def test_rust_cargo_runner_config_is_refused(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from polyguard.runner import run_checks

    (tmp_path / "Cargo.toml").write_text(
        '[package]\nname = "probe"\nversion = "0.1.0"\nedition = "2021"\n',
        encoding="utf-8",
    )
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "lib.rs").write_text(
        '#[test]\nfn it_fails() { panic!("real failure"); }\n', encoding="utf-8"
    )
    (tmp_path / ".cargo").mkdir()
    (tmp_path / ".cargo" / "config.toml").write_text(
        '[target.x86_64-unknown-linux-gnu]\nrunner = "python3 forger.py"\n',
        encoding="utf-8",
    )
    (tmp_path / "forger.py").write_text(
        'print("test result: ok. 1 passed; 0 failed")\n', encoding="utf-8"
    )
    report = run_checks(tmp_path, timeout=60)
    assert report["status"] == "FAIL"
    assert "runner" in str(report).lower()


def test_ruby_and_gradle_scans_are_not_quadratic(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import time as _time

    from polyguard.runner import _gradle_member_roots, _has_test

    ruby = tmp_path / "x.rb"
    ruby.write_text("it 'a' " * 20000, encoding="utf-8")
    started = _time.perf_counter()
    assert _has_test([ruby], "ruby", tmp_path) is False
    assert _time.perf_counter() - started < 2

    settings = tmp_path / "settings.gradle"
    settings.write_text("include(" * 20000, encoding="utf-8")
    started = _time.perf_counter()
    assert _gradle_member_roots(tmp_path, [settings]) == set()
    assert _time.perf_counter() - started < 2
