# Tooling reference

This repository keeps runtime UI assets build-free. Python packages below are
**development / verification tools only** and are not PSWB runtime dependencies.

## Browser automation

Stagehand v4 is available as a Python SDK (`stagehand`) as well as
TypeScript and Go SDKs. PSWB treats it as an optional browser-agent lane next
to deterministic Playwright smoke tests, not as a replacement for Playwright.

Reference baseline when this integration was introduced:

- Stagehand major: **v4**
- observed PyPI release: **4.1.0**
- checked: **2026-09-23**
- Python: **3.11+ for the current PyPI v4 package**
- local browser execution requires Chrome/Chromium; remote Browserbase use
  requires credentials

The required Stagehand v4 surface contract is deliberately small:

- the Python package imports successfully
- it exposes `Stagehand` or `AsyncStagehand`

Browser launch, navigation, extraction, `act`/`observe`, and live agent behavior
are **not** required CI contracts yet. Those operations cross into browser/model
integration and should remain opt-in tests.

Live Stagehand tests must be opt-in. Local browser tests may use local
Chrome/Chromium. Remote Browserbase tests must receive credentials through
GitHub Actions secrets/environment at execution time; credentials must never be
committed, emitted by `vendor/gh_identity.py tooling`, or uploaded as artifacts.

## Tool diagnostics

Install development dependencies with uv and run them from that environment.
pytest is a dev dependency with a lower bound only (`pytest>=8`).

Stagehand is not installed by default. It is the opt-in `stagehand` dependency
group (`stagehand>=4`), so `uv sync` and `uv run pytest` do not pull browser
tooling. Tests that need it use `pytest.importorskip` and skip without the group;
the CI lane (`ci.yml`, job `tooling`) runs them with `--group stagehand`, so the coverage is unchanged.

`pyproject.toml` sets `[tool.uv] override-dependencies` to lift transitive
ceilings until upstream metadata catches up: Gradio 6.30.0 caps `pillow<13`,
`safehttpx<0.2`, and `tomlkit<0.15` (Pillow 13+ addresses Dependabot JPEG CVEs);
Playwright caps `pyee<15`. The pyee override is a lower bound (`pyee>=13`) so
Python 3.12 and newer can take pyee 15, while Python 3.11 stays on a pyee
release that supports it. Drop each override when the parent package allows the
current PyPI release without conflict.

```sh
uv run pytest -v
uv run --group stagehand pytest -v
uv run --locked --group stagehand python vendor/gh_identity.py tooling --tool python --tool git --tool gh --tool node --tool npx --distribution pytest --distribution stagehand
python -S vendor/gh_identity.py repo-metadata --repository myon-bioinformatics/PySaiyanWeBoo --root . --output-dir /tmp/PySaiyanWeBoo-metadata
```

The canonical `vendor/gh_identity.py` source owns repository identity, the
allowlisted command/version probes, installed-distribution observations and JSON
serialization. PSWB declares only which versions to observe; it does not
implement Git inspection or package-version parsing. The same verified provider
is used for the rich Markdown source acquisition, metadata, and controlled
JUnit regression.

Missing, failed, malformed or unmeasured versions are omitted. Empty groups
remain `{}`. Duplicate output owners fail before probes. Command observations
use the provider's bounded five-second probe; package metadata is read without
importing the observed package.

The `tooling-meta` artifact still contains three files: `tooling-meta.json`,
`repository-metadata.json`, and `repository-metadata.jsonl`. The latter two
represent the actual checkout using the canonical metadata record (schema 1.0; on a pull request the branch comes from `GITHUB_HEAD_REF`).
Tooling observations remain a separate record. The repository diagnostics
renderer and its external consumers are a separate migration boundary; the
CI artifact does not use its older combined diagnostics record.
The provider is checked in only as an exact verified vendor copy (not a runtime
package dependency). All source identities and byte digests are in
`vendor.lock.json` and are synchronized through the parent's existing mechanism.

### What can fail CI

- required API/surface contract break: **fail**
- required Git/GitHub tooling missing: **fail**
- invalid/missing repository SHA metadata: **fail**
- newer tool/package version exists: **pass**
- optional live Stagehand integration is not configured: **pass**

## Policy

- deterministic browser smoke: Playwright/Chromium
- agent-oriented browser experiments: Stagehand v4
- GitHub automation/diagnostics: `git` + `gh`
- pytest tests run with `uv run pytest`; stdlib unittest lanes stay on `python -m unittest`
- application/runtime UI remains build-free and dependency-light
- version/SHA metadata should aid diagnosis, not cause needless failures merely
  because a newer tool release exists


## Reuse in other repositories

This repository defines the PSWB verification pattern only. Other repositories may copy or adapt the deterministic smoke, advisory metadata, pytest, or Stagehand pieces independently. References to `flutter_navigation_basic`, Ironmate, `MAKIMONO`, or future projects are examples, not requirements or cross-repository contracts.


## Feature-specific dependency environments

PR #105 separates optional browser assistance from the default development environment. Runtime dependencies remain empty. Node consumers require Node >=26.

| Environment | Command | Purpose |
| --- | --- | --- |
| Default | `uv sync --locked` | pytest and PyYAML; Stagehand absent |
| Gradio | `uv sync --locked --group gradio` | Gradio and Playwright DOM/browser integration; Stagehand absent |
| Stagehand | `uv sync --locked --group stagehand` | Browser assistance SDK and its Python surface test |

Use separate `UV_PROJECT_ENVIRONMENT` directories when comparing lanes. Count installed distributions with `uv pip list`; measure apparent venv bytes with the same method and Python version for both revisions. Browser binaries and uv caches are separate from venv size.

### Recorded measurements

The PR author measured Linux x86_64, Python 3.14, fresh uv caches, one sync per condition. These are recorded observations, not a repeated performance benchmark.

| Lane | Packages before → after (including PSWB) | Apparent venv bytes before → after | Sync seconds before → after |
| --- | --- | --- | --- |
| Default | 24 → 7 | 23,020,089 → 9,468,459 (58.9% reduction) | 4.47 → 1.40 |
| Gradio | 65 → 60 | 390,345,641 → 386,265,151 (1.0% reduction) | 11.97 → 11.52 |
| Stagehand opt-in | 24 after | 23,020,019 after | 1.34 after |

### Final CI inspection

For head `5df20ab8b185860693ea4bf1006bcad17f85bfd8`, Tooling smoke run [41287053731](https://github.com/myon-bioinformatics/PySaiyanWeBoo/actions/runs/41287053731) tested the merge with main (`24b771ea619a7c7e4cd94d545a83e65b352f1bde`). Node was **26.13.0**. Both the locked baseline and tooling Node 26 jobs reported **239 passed, 3 skipped, 114 subtests passed**. `test_stagehand_v4_python_surface` explicitly **PASSED**. The Node test command reported **17 passed, 0 failed, 0 skipped**.

The three skips were the separately enabled Gradio DOM test and optional remote Plotly/PptxGenJS bundle probes; Stagehand was not skipped. The Gradio test ran in its dedicated lane with `WEB_UI_GRADIO_TEST=1` and passed in [Local Gradio DOM run 41287053801](https://github.com/myon-bioinformatics/PySaiyanWeBoo/actions/runs/41287053801). That job installed the official Playwright Chromium shell and passed Plotly rendering, controls, offline/HTTP route navigation and live layout preset checks.

[UI smoke run 41287053839](https://github.com/myon-bioinformatics/PySaiyanWeBoo/actions/runs/41287053839) used Node 26, captured six desktop/mobile Chromium screenshots, verified current-run identity and hashes, and passed visual regression checks. Stagehand coverage here is the SDK import/surface contract, not an authenticated external browser-agent service test.

### Accepting future Flutter functionality

Keep the default environment small when receiving functionality from Flutter. Put new framework/browser/service dependencies in a named opt-in dependency group for the feature. Reuse `gradio` for Gradio/Playwright integration and `stagehand` for browser assistance; enable both explicitly only when a feature needs both. Do not add these packages to `dev` merely to avoid local skips.

Every optional feature must have an enabled CI lane that installs its group and actually executes its required tests. A local `importorskip` is acceptable only when a corresponding enabled lane proves the test passes. Compare default and enabled environments, inspect skip reasons, preserve browser evidence, and record package/size measurements with conditions before expanding dependencies.


## 🌍 World tests

The world, the school and the parallel cities moved to the portfolio (`scripts/world.py`, `tests/test_world.py`, `tests/world_browser.py` in myon-bioinformatics.github.io), with their tests.


## Focused standard-library test discovery

Run from this repository root with Python 3.12 or newer. These commands use
Python’s built-in test runner; the listed checks need no third-party Python
package or browser installation. `-S` disables automatic `site` initialization
and its usual site-packages path additions; it is not a complete isolation boundary.

```sh
python -S -m unittest discover -s tests -p test_pages.py -v -k EmbeddedModulesTests
```

Validated on Linux / CPython 3.12.14: **6 tests, exit 0** (2026-11-03).

To narrow the first command to a test name, use the built-in `-k` filter:

```sh
python -S -m unittest discover -s tests -p test_pages.py -v -k test_the_embedded_module_is_the_one_source_of_ui_js
```

`-s` is the discovery start directory, `-p` matches test filenames, `-k`
filters test names, `-v` prints each executed test, and `-f` stops at the first
failure. Quote filename patterns so the shell does not expand them. Check the
final `Ran N tests` line: zero tests is not a successful verification, even
though unittest can exit 0. `-k` runs selected tests; it is not a list-only mode.

These are focused checks, not the complete project suite. Keep the existing
pytest/CI command for full coverage and native JUnit or fixture support.
Unittest does not collect module-level pytest functions or apply pytest
fixtures, parametrization, markers, conftest hooks or configured pythonpath.
A broad `test*.py` pattern can import pytest-only modules and fail under `-S`.
Do not add an extra CI pass over tests already owned by pytest just to expose
this local command. No custom discovery runner is required.


## Python JUnit evidence

The primary Python lane uploads its ordinary pytest JUnit XML and the controlled
child's evidence as separate `junit-*` Actions artifacts (14 days, including
producer failure). Raw diagnostics are not published to Pages. The exact two XML
paths are inputs to the pinned shared JUnit identity collector; missing, malformed
or truncated reports fail collection. Ordinary pytest failures still fail the
producer and workflow.

The controlled child is intentionally red inside a green regression. It runs with
and without JUnit, checks both exit codes are 1, and uses the shared xprobe importer
to check failure/setup-error identities and sentinel redaction. Compact context
has `commit_sha=null`; this lane does not infer provenance from Git or connect the
canonical metadata producer.

The importer is test-only. Both the ordinary tooling lane and follow-main
use the same immutable `JUNIT_IMPORTER_PIN` in `scripts/ci_checks.py`, and the
existing gh_identity-backed source staging verifies the Git blob before writing.
The test checks the blob again before importing it. Ironmate's existing
`pswlib.xml_structure.parse_xml_element` supplies the parsed root to xprobe.
The controlled report retains the former one-million-byte limit.
For local integration, run `python -S scripts/ci_checks.py stage-junit-importer`
before `uv run pytest`. Without the importer the optional local integration
is skipped; CI requires it. No runtime import or dependency is added.

The regression exercises the existing missing-command tooling probe with
deterministic monkeypatching. The locked vendor job runs the regression too,
but only the primary tooling job produces reports for this collector. Node,
canonical metadata, screenshots and Pages reporting remain separate. See
[pages-ownership.md](docs/pages-ownership.md) for GitHub Pages evidence publishing policies.


## Visual regression baselines

`tests/visual-baseline/` is the reviewed PNG baseline lane for deterministic Chromium
captures.

Current policy:

- pull requests always generate candidate screenshots;
- if a reviewed baseline exists, exact PNG equality is checked;
- if no baseline exists, CI reports `missing-baseline` but does not fail;
- a future enforcement switch may pass `--require-baseline` once reviewed
  baselines are committed for all stable fixtures;
- baseline changes must be intentional and reviewed together with the UI change.

The first stable target is `contract/v1/example.html`. Gallery/example pages
may also receive baselines, but the frozen contract fixture has priority.


### Candidate selection

The default checker pattern is `pswb-*.png`, meaning every deterministic
screenshot produced by the current CI lane is visible in the candidate report.

Enforcement may be rolled out more narrowly with `--pattern`, for example:

```sh
python tools/check_visual_regression.py \
  --candidate-dir . \
  --pattern "pswb-contract-*.png" \
  --require-baseline
```

This lets the frozen contract fixture become blocking before gallery/demo
screenshots do.

The directory is created with the first reviewed baseline; until then every
candidate reports `missing-baseline`.

### Plotly

MAKIMONO owns verified browser-library builds and entry module generation. PSWB retains the HTML figure container, theme, CSP nonce handling, and the existing classic script link until its live consumers are migrated. DRAgoWing owns numeric figures and the existing classic CDN evidence validation. Do not copy its acquisition code into PSWB.

Regenerate checked-in `workbench/` assets directly from the canonical `workbench_static_assets()` API (from the repository root):

```sh
python -S -c 'from pathlib import Path; from pysaiyanweboo import workbench_static_assets; [Path("workbench", name).write_bytes(data) for name, data in workbench_static_assets().items()]'
```

The existing `tests/test_workbench_distribution.py` checks the exact emitted bytes; no separate generator entry point is needed.
