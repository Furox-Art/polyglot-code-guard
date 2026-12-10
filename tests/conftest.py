"""Repository-wide pytest policy: no test may be skipped or xfailed.

Counts this session's own reports (skipped outcomes and xfails, matching
what CI gates treat as hidden tests) and fails even when no terminal
reporter is attached instead of silently returning.
"""

from __future__ import annotations

import sys

import pytest

_SKIPPED: list[str] = []


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    wasxfail = getattr(report, "wasxfail", None)
    if report.skipped or wasxfail:
        _SKIPPED.append(report.nodeid)


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    if not _SKIPPED:
        return
    message = f"ERROR: {len(_SKIPPED)} test(s) were skipped or xfailed; skipping is forbidden."
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if reporter is not None:
        reporter.write_sep("!", message)
        for nodeid in _SKIPPED:
            reporter.write_line(f"  skipped/xfailed: {nodeid}")
    else:
        print(message, file=sys.stderr)
        for nodeid in _SKIPPED:
            print(f"  skipped/xfailed: {nodeid}", file=sys.stderr)
    session.exitstatus = pytest.ExitCode.TESTS_FAILED
