# Contributing

Thanks for helping improve Polyguard. This project verifies that tests actually ran, so
contributions are held to the same standard: no test may be skipped or weakened.

## Development setup

Requires Python 3.11 or newer (CI runs 3.11 through 3.13).

```bash
python -m pip install -e ".[test]"
```

The integration suite executes real compilers and test runners. It fails rather than
skips when a toolchain is unavailable, so install the ones you intend to exercise:

| Language | Toolchain |
| --- | --- |
| Python | `python` / `python3` |
| Rust | `cargo`, `rustc` |
| Go | `go` |
| JavaScript / TypeScript | `node`, `npm` |
| Java | JDK (`java`, `javac`), `mvn` |
| C# | `dotnet` |
| PHP | `php` with `mbstring`/`xml`/`dom`, `composer` |
| Ruby | `ruby` |
| Swift | Swift 6.2 toolchain |
| C / C++ | CMake, CTest, plus a C/C++ compiler |

## Running tests

```bash
# Full suite
python -m pytest -q

# One module
python -m pytest -q tests/test_runner.py

# Integration fixtures only
python -m pytest -q tests/integration/test_toolchain_fixtures.py
```

`tests/conftest.py` fails the whole session if any test is skipped.

## Coverage gate

CI enforces 100% line and branch coverage of Polyguard's own Python code
(`.github/workflows/tests.yml`). Reproduce the gate locally:

```bash
python -m pytest -q --cov=polyguard --cov-branch --cov-report=term-missing --cov-fail-under=100
```

`fail_under = 100` is also set in `pyproject.toml` under `[tool.coverage.report]`. New
branches need tests; do not lower the gate.

Other CI gates in `.github/workflows/tests.yml` and friends: `platform-smoke`
(non-Linux unit smoke), `swift-macos`, and `native-integration` (real
toolchain fixtures), plus CodeQL analysis (`.github/workflows/codeql.yml`)
and the documentation site build (`.github/workflows/docs.yml`).

## Packaging checks

CI builds and validates the distributions on every push:

```bash
python -m pip install build twine
python -m build
python -m twine check dist/*
```

## Linting and local hooks

Optional git hooks are provided in `.pre-commit-config.yaml` (trailing whitespace, end of
file, YAML/TOML/JSON syntax, large files, merge conflicts, case conflicts, line endings,
and Ruff lint/format).

```bash
python -m pip install pre-commit
pre-commit install
pre-commit run --all-files
```

CI enforces these tools in the `lint` job of `.github/workflows/tests.yml` ("Static analysis
(ruff + mypy)"): `ruff check .`, `ruff format --check .` and `mypy src/polyguard`, run with
pinned `ruff==0.17.6` and `mypy==2.4.1` on every push and pull request. The local hooks pin
an older Ruff revision (v0.15.17), so a hook run can differ from CI; run the CI commands
before pushing.

## Pull request expectations

1. Add or update tests for behavior changes; keep the 100% coverage gate green.
2. Do not delete, skip, weaken, or rewrite a valid test to obtain PASS.
3. If your change affects verdict semantics, evidence parsing, or discovery, state the
   fail-closed behavior explicitly in the PR description.
4. Keep exit-code semantics: `0` only for PASS, `1` for FAIL.

## Reporting security issues

Do not open a public issue for a vulnerability; see [SECURITY.md](SECURITY.md).
