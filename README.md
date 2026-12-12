# Polyguard

[![npm version](https://img.shields.io/npm/v/polyglot-code-guard.svg)](https://www.npmjs.com/package/polyglot-code-guard)
[![PyPI](https://img.shields.io/pypi/v/polyglot-code-guard.svg)](https://pypi.org/project/polyglot-code-guard/)

**Fail-closed verification for AI-generated code across multiple programming languages.**

Current release: **0.5.2**, published to PyPI and npm.

Polyguard discovers supported project types, checks for a test suite, runs the relevant build/test commands, and returns a one-word verdict by default. A passing command exit code is not enough: Polyguard also requires a positive test-success summary from a recognized runner output format.

## Install

Python CLI:

```bash
python -m pip install --upgrade polyglot-code-guard
```

npm wrapper (Node.js): the npm package is a thin wrapper that launches the Python CLI, so the matching `polyglot-code-guard` Python package is also required (Python 3.11+).

```bash
npm install -g polyglot-code-guard
```

If the wrapper cannot detect a suitable Python interpreter automatically, set `POLYGUARD_PYTHON` to the Python executable that has the matching package installed.

## Run

From the target repository:

```bash
polyguard verify
```

Default output:

```text
PASS
```

or:

```text
FAIL
```

Diagnostics and automation:

```bash
polyguard verify --details
polyguard verify --json
polyguard verify --path ./my-project --timeout 180
polyguard verify --config ./ci/polyguard.toml
polyguard --version
```

Exit code is **0** for PASS and **1** for FAIL. Missing tests, missing toolchains, invalid configuration, a build/test failure, timeout, or missing positive test-execution evidence returns FAIL. On timeout, Polyguard terminates the command's process group/tree to avoid leaving test-runner descendants behind. Captured output is streamed and limited to the final 256 KiB per command. `--timeout` defaults to 120 seconds per command. When `--json` and `--details` are combined, JSON output takes precedence.

## Built-in language support

| Language | Default build/test plan | Positive execution evidence |
| --- | --- | --- |
| Python | `compileall`, then `pytest -q` | Pytest passed-test summary |
| Rust | `cargo test --all-targets` | Cargo test-result summary |
| Go | `go test -json ./...` | Passing test events in JSON stream |
| JavaScript / TypeScript | Direct Vitest/Jest/Mocha/TAP CLI when declared, otherwise `node --test --test-reporter=junit <absolute discovered test-file paths>`; TypeScript also runs `tsc --noEmit` when configured | Node fallback: JUnit testcase records cross-checked against a pre-execution snapshot; only that explicit file list runs; a record with a missing or empty name fails closed, and records whose name equals a discovered test-file path (Node's file-level record for a file that executed no test case) are excluded from the passing count, so a run left without any other passing case fails; declared runners: recognized runner summary |
| Java | Maven `clean test` or Gradle `clean test` | Parsed Surefire/Gradle JUnit XML; at least one pass, zero failures |
| C# | dotnet test with a Polyguard TRX prefix | Parsed TRX counters; at least one pass, zero failures |
| PHP | PHPUnit with --log-junit | Parsed JUnit XML; at least one pass, zero failures |
| Ruby | RSpec, or Ruby's Minitest runner | RSpec/Minitest success summary |
| Swift | `swift test --parallel` | Recognized Swift Testing/XCTest runner summary with a positive passed-test count |
| C | CMake build and CTest | Counts per-test `Passed` records; aggregate pass percentages do not prove execution |
| C++ | CMake build and CTest | Counts per-test `Passed` records; aggregate pass percentages do not prove execution |

C and C++ are separate language identifiers in configuration. JavaScript and TypeScript share the same project plan; TypeScript type checking does not replace running tests. The Node built-in test-runner fallback uses its JUnit reporter and requires Node.js 18.15 or later (the published 0.5.2 package declares `>=18`; the tighter floor applies from the next release). Polyguard passes only the test-file paths found in its pre-execution snapshot, rather than allowing Node to recursively discover files in generated or pruned directories. TypeScript test files (`.ts`, `.cts`, and `.mts`) additionally require a Node release with built-in type stripping enabled by default (Node 22.18+ or 23.6+; earlier 22.x releases need `--experimental-strip-types`, which Polyguard does not pass). When a supported runner dependency is declared, Polyguard invokes that runner's CLI and parses its recognized success summary. Project-defined npm `test` scripts are never treated as test-execution evidence.

### Monorepos and workspaces

Polyguard recursively discovers independent package roots and runs each package in its own working directory. It also recognizes common aggregator manifests and delegates execution to the native workspace command once, avoiding duplicate child-package runs:

- Maven `<modules>` and Gradle `settings.gradle(.kts)`
- Cargo `[workspace].members`
- npm `workspaces`
- .NET solution (`.sln`) files

Only projects explicitly declared as Maven modules, Gradle includes, Cargo members, npm workspace packages, or .NET solution projects are coalesced under the aggregator root. Unlisted nested projects remain independent units. Each independently discovered project is reported separately. A failure or incomplete test report in any required project makes the overall result FAIL. For workspace aggregators, native package managers remain responsible for workspace dependency resolution and execution.

## Configure custom test commands

For non-standard project layouts or test runners, create `.polyguard.toml` in the project root or pass one with `--config`.

```toml
[project]
languages = ["python"]

[checks.python]
commands = [
  ["python3", "-m", "compileall", "-q", "src"],
  ["python3", "-m", "pytest", "-q"],
]
test_patterns = ["tests/test_*.py", "tests/**/*.py"]
```

Configuration fields:
- `commands`: non-empty argument arrays. Commands are launched without a shell.
- `test_patterns`: at least one matching file must exist inside the project root.

**Evidence boundary:** custom `success_patterns` are rejected. An arbitrary output regex can be satisfied by a dummy command and cannot establish that tests executed. Custom commands may execute for diagnostics, but they cannot establish PASS: their stdout and generated reports are not trusted execution evidence. PASS requires the exact built-in command plan for the detected language project. A custom command adapter is not currently supported.

## Test evidence and verdict rules

A language check returns PASS only when:
1. The project and required test suite are detected.
2. Every required command completes successfully.
3. The exact built-in command plan for the detected project ran (the table above is simplified; the runner adds flags such as pytest's `-o addopts= -p no:cacheprovider` and explicit test paths, Cargo `--workspace`, Maven/Gradle `-B`, and a C# `--results-directory`); custom commands cannot establish PASS.
4. A built-in runner summary or a freshly generated native structured test report proves that at least one test passed.
5. No command failure or timeout occurs.

A zero-test run, an all-skipped suite, an output with no recognized success summary, inconsistent report counters, a malformed or stale native report, or a non-zero exit code returns FAIL. Java and PHP require freshly generated JUnit XML; C# requires a fresh TRX report. Swift uses a positive test count from the SwiftPM runner summary because Swift Testing does not produce a usable xUnit report in this workflow. A successful command exit alone is insufficient. C# currently targets the VSTest TRX logger contract; Microsoft.Testing.Platform projects that do not emit this TRX report fail closed until an MTP-specific adapter is configured. JSON and detailed output include passed, failed, skipped, and total counts when the runner report exposes them.

## Integration tests

The repository includes disposable real-project fixtures for all eleven supported language identifiers, including real Java/JUnit, C#/.NET, PHP/PHPUnit, and SwiftPM/Swift Testing projects. The suite also covers mixed-language monorepos and a real Cargo workspace fixture (Maven/Gradle/npm-workspace/.NET-solution coalescing is covered by unit tests). Run:

```bash
python -m pip install -e ".[test]"
python -m pytest -q
```

Integration fixtures are created in temporary directories and run through Polyguard's actual project discovery and command execution path. All required local toolchains must be installed; missing toolchains make the corresponding integration tests fail rather than skip. The repository-wide pytest hook also fails the session if any test is skipped. The native-integration CI job verifies toolchain availability and runs the complete fixture suite. The CI workflow also runs platform-smoke runner tests (`tests/test_runner.py`) on Linux, Windows, and macOS, while the full suite runs on Linux, plus a dedicated SwiftPM fixture on macOS.

## AI coding-agent skill

The repository includes `SKILL.md`, also shipped in the installed package. Agents should run:

```bash
polyguard verify --path . --details
```

Agents must not report successful verification unless the command exits 0 and returns PASS. They must not delete, skip, or weaken tests to manufacture a passing result.

## Important limitations and security

Polyguard is a test-execution gate, **not a formal proof of program correctness**. PASS means that the built-in command plan succeeded and positive test-pass evidence was recognized. It does not guarantee adequate test coverage, correct requirements, or absence of defects.

The verifier executes project build scripts, package managers, and tests. Treat repositories and dependencies as untrusted. Run them in a disposable container or VM without secrets, privileged access, or sensitive host mounts. Polyguard does not itself provide operating-system isolation.

Automatic language discovery is conservative. Custom frameworks can be configured for diagnostic execution, but custom commands cannot establish PASS. Only the built-in command plan currently produces trusted execution evidence. Polyguard discovers supported package manifests recursively and executes each discovered language package from its own project root. Multiple packages using the same language are reported separately; the overall result is FAIL if any package fails. A root-level .polyguard.toml applies its language configuration to each matching package, with test patterns evaluated relative to that package root. Workspace-specific dependency orchestration remains the responsibility of the native package manager.

## Development

The CI unit-test gate requires **100% line and branch coverage** of Polyguard's own Python implementation. This measures Polyguard's code, not the test coverage of projects it verifies.

```bash
python -m pip install -e ".[test]"
python -m pip install build twine
python -m pytest -q
python -m pytest -q --cov=polyguard --cov-branch --cov-report=term-missing --cov-fail-under=100
python -m build
python -m twine check dist/*
```

The CI `lint` job additionally runs `ruff check .`, `ruff format --check .` and
`mypy src/polyguard` with pinned tool versions, so the shipped `py.typed` package is
type-checked on pushes and pull requests. `.github/workflows/codeql.yml` runs CodeQL
for Python and JavaScript on pushes and pull requests to `main`, and weekly, and
`.github/workflows/docs.yml` builds the documentation site. Ruff and mypy
settings live in `pyproject.toml`.

## Publishing

GitHub Actions builds the distributions and publishes with PyPI Trusted Publishing. Configure the PyPI publisher for:
- Owner: `Furox-Art`
- Repository: `polyglot-code-guard`
- Workflow: `publish.yml`
- Environment: `pypi`

Stable GitHub Releases (prereleases excluded) also publish the npm wrapper automatically through `.github/workflows/npm-publish.yml`, using npm Trusted Publishing (OIDC, environment `npm`, no tokens). The release tag must be `v<version>` and match both `pyproject.toml` and `package.json`, which are kept in lockstep; the PyPI workflow refuses prereleases and commits that are not ancestors of `main`, and verifies the tag against `pyproject.toml`, `package.json`, `src/polyguard/__init__.py` and `CITATION.cff` before uploading.

## npm command

Install the matching `polyglot-code-guard` Python release in an active environment,
then run `npm install -g polyglot-code-guard`. The npm command launches
the Python CLI. Set `POLYGUARD_PYTHON` to its Python executable when needed.

## License

MIT
