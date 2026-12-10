# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed

- Capital `.C` files are classified as C++ (one shared source
  classification across discovery and plans), and the per-language CMake
  command lists no longer alias one list object.
- Duplicate `[checks.*]` config sections that normalize to the same
  language are refused instead of silently overwriting each other.
- Node JUnit and TRX counters parse through the same ASCII-only strict
  integer as the plain JUnit path (negative/non-ASCII digits rejected).
- JS runner selection recognizes `peerDependencies`, still behind the
  `npx --no-install` evidence gate.

### Changed

- PyPI publishing gained the same prerelease/ancestor guards as npm and
  version-lockstep checks across all four version surfaces; the docs
  site gained its deploy workflow; dev-setup docs install `build`/`twine`
  before packaging checks; npm `engines.node` floor raised to 18.15.

## [v0.5.2] - 2026-12-05

### Added

- `.github/workflows/npm-publish.yml` publishes the npm wrapper to npm on every stable
  GitHub Release through npm Trusted Publishing (OIDC, environment `npm`, no token).

### Fixed

- Honour Cargo `workspace.exclude` for glob-expanded members exactly as `cargo metadata` does;
  an explicitly listed member path stays a member.
- Parse execution evidence from the full bounded capture instead of the 12000-character display
  tail, so a large runner summary can no longer lose its proof while the displayed output stays
  bounded.
- Fail closed with a diagnostic report when the verifier itself raises an unexpected exception.
- Detect CTest skip records printed without a space before the `***Skipped` stars.
- Skip absolute Cargo/npm workspace patterns instead of aborting project discovery.
- Terminate a timed-out command whose descendant keeps the inherited output pipe open.
- Close the timed-out command's output pipe once the reader thread has finished.
- Record process-tree termination failures (`killpg` on an already-exited group, `taskkill`
  errors) through the `polyguard.runner` logger instead of swallowing them silently.

### Changed

- Version bump in `pyproject.toml`, `package.json`, `src/polyguard/__init__.py`
  and `CITATION.cff` so both registries republish the package record. The other
  entries in this section were pending under `[Unreleased]` and ship in this
  release.
- The shipped `.polyguard.example.toml` no longer shows a `success_patterns` block that the
  configuration loader rejects.
- Removed the unreachable `tomli` dependency; `requires-python` is `>=3.11`, which always
  provides `tomllib`.

### Documentation

- Document npm installation and the npm release workflow in the README, and add npm/PyPI
  version badges.
- Correct the Node JUnit evidence description: a record whose name matches a discovered
  test-file path is excluded from the passing count, not treated as a fail-closed collision.

## [v0.5.1] - 2026-11-23

### Added

- npm distribution: `package.json` plus the `npm/bin/polyguard.cjs` wrapper that launches the
  matching Python CLI.

### Fixed

- Read Windows-style CTest command paths on every supported host so valid MSVC multi-config evidence is recognized.
- Pass an explicit build configuration (`--config Debug` / `ctest -C Debug`) when the
  effective CMake generator is multi-config (MSVC, Xcode, Ninja Multi-Config), so C/C++
  plans can reach PASS on Windows instead of CTest reporting every test as "Not Run".
- Fail closed on ambiguous runner evidence instead of inferring test execution.
- Reject skipped and empty test evidence; an all-skipped or zero-test run cannot produce PASS.
- Run only explicitly discovered Node test files, and correlate Node JUnit records with the
  pre-execution discovery snapshot.
- Require independent fail-closed test evidence per discovered package, so one package's
  evidence cannot cover a sibling package in a polyglot monorepo.

### Documentation

- Correct the zero-skip integration policy documentation.

## [v0.5.0] - 2026-11-07

### Changed

- **Python 3.10 support dropped.** `requires-python` is now `>=3.11` and the CI matrix runs 3.11, 3.12 and 3.13. No code change was needed: the package was already 3.10-compatible but the portfolio is consolidating on one support floor, and 3.10 reached end of life upstream. No 3.10 classifier was declared, so only the metadata, the matrix and the version changed.

## [v0.4.0] - 2026-11-03

### Added

- Native structured test-report validation for Java (Surefire/Gradle JUnit XML),
  C# (TRX), and PHP (PHPUnit JUnit XML), plus monorepo coverage across the supported
  language matrix.
- Vitest summary support as recognized test-execution evidence.

### Fixed

- Fail on skipped tests and require every detected toolchain instead of silently
  passing a partial verification.
- Reject symlinked project files during project discovery.
- Reject non-finite Go test durations.
- Terminate the timed-out command's process group/tree so runner descendants are not
  left behind.
- Bound captured command output and validate native test records.
- Detect freshly generated reports without relying on filesystem clock precision.

### Changed

- Document and enforce the runner evidence boundaries; a successful exit code alone is
  not accepted as proof that tests executed.

### Development

- Enforce 100% line and branch coverage in CI (`--cov-fail-under=100`).
- Verify that failing integration fixtures actually reach their assertions.
- Make the output-tail assertion newline portable.
- Fix native CI toolchain setup, install Swift in the Python test matrix, and pin the
  unit matrix to the Swift-supported Ubuntu runner. Swift fixtures use the available
  macOS runner.

[Unreleased]: https://github.com/Furox-Art/polyglot-code-guard/compare/v0.5.2...HEAD
[v0.5.2]: https://github.com/Furox-Art/polyglot-code-guard/releases/tag/v0.5.2
[v0.5.1]: https://github.com/Furox-Art/polyglot-code-guard/releases/tag/v0.5.1
[v0.5.0]: https://github.com/Furox-Art/polyglot-code-guard/releases/tag/v0.5.0
[v0.4.0]: https://github.com/Furox-Art/polyglot-code-guard/releases/tag/v0.4.0
