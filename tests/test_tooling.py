"""🧰 Tooling: repository metadata, CI and JUnit contracts, Node launch, the diagnostics page, the single file and the vendor locks."""
from __future__ import annotations

import hashlib
import importlib.util
import ast
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

import pysaiyanweboo
from pswlib import site as sitelib  # #710: split out of pysaiyanweboo.py
from pswlib import components as componentslib  # #710: split out of pysaiyanweboo.py
from pswlib import diagnostics as diagnosticslib  # #710: split out of pysaiyanweboo.py
from pswlib import bundles as bundleslib  # #710: split out of pysaiyanweboo.py
from pswlib import parts as partslib  # #710: split out of pysaiyanweboo.py
from pswlib import sources as sourceslib  # #710: split out of pysaiyanweboo.py
from pswlib import shared as sharedlib  # #710: split out of pysaiyanweboo.py
from pswlib import theme as themelib  # 🎨 #710: themes and presets live in pswlib/theme.py
from support import cli_args, copy_runtime_sources, node_js, pswb_cli
from pswlib import studio   # 🖌️ #717: the studio lives in pswlib/studio.py

ROOT = Path(__file__).resolve().parents[1]


# ═══ 🧰 tooling ═══════════════════════════════════════════════════════════════════════════════════════════

def test_required_github_tooling_is_visible():
    assert shutil.which("git")
    assert shutil.which("gh")


def test_canonical_repository_metadata_and_separate_tooling(tmp_path):
    # Exercise the canonical identity producer independently of the diagnostics renderer.
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(checkout)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "--allow-empty", "-m", "metadata <script>fixture</script>"],
        cwd=checkout, check=True, capture_output=True,
    )
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip()
    env = {**os.environ, "GITHUB_SHA": "f" * 40, "GITHUB_HEAD_REF": "topic/canonical",
           "GITHUB_REF_NAME": "123/merge"}
    output = tmp_path / "metadata"
    metadata = cli_args.run_cli(
        ROOT / "vendor/gh_identity.py", "repo-metadata",
        "--repository", "myon-bioinformatics/PySaiyanWeBoo", "--root", str(checkout),
        "--output-dir", str(output),
        python_options=("-S",), env=env,
    )
    assert metadata.returncode == 0, metadata.stderr
    record_path = output / "repository-metadata.json"
    record = json.loads(record_path.read_text())
    assert record == json.loads((output / "repository-metadata.jsonl").read_text())
    assert record["repository"] == {"full_name": "myon-bioinformatics/PySaiyanWeBoo"}
    assert record["head"]["sha"] == sha
    assert record["schema_version"] == "1.0"
    assert record["head"]["branch"] == "topic/canonical"  # GITHUB_HEAD_REF wins over the checkout
    assert record["head"]["short_sha"] == sha[:8]
    assert set(record) == {"schema_version", "repository", "head", "measurements", "tooling", "generated_at"}
    assert set(record["head"]) == {"sha", "short_sha", "branch", "timestamp", "subject"}

    subprocess.run(["git", "checkout", "--detach"], cwd=checkout, check=True, capture_output=True)
    detached = cli_args.run_cli(
        ROOT / "vendor/gh_identity.py", "repo-metadata",
        "--repository", "myon-bioinformatics/PySaiyanWeBoo", "--root", str(checkout),
        "--expected-sha", sha,
        python_options=("-S",), env=env,
    )
    assert detached.returncode == 0, detached.stderr
    observed_head = detached.json()
    assert observed_head["head"]["sha"] == sha
    assert observed_head["head"]["branch"] == "topic/canonical"

    # Run the real declared provider command in the current test environment.
    tooling = tmp_path / "tooling.json"
    result = cli_args.run_cli(
        ROOT / "vendor/gh_identity.py", "tooling", "--tool", "python",
        "--tool", "git", "--tool", "gh", "--tool", "node", "--tool", "npx",
        "--distribution", "pytest", "--output", tooling,
        cwd=tmp_path, timeout=45,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    observed = json.loads(tooling.read_text(encoding="utf-8"))
    assert set(observed) == {"generated_at_utc", "runtime", "commands", "packages"}
    assert observed["runtime"] == {"python": platform.python_version()}
    assert set(observed["commands"]) <= {"git", "gh", "node", "npx"}
    assert "pytest" in observed["packages"]
    assert set(observed["packages"]) <= {"pytest"}
    assert record["tooling"] == {}  # tool versions come only from the separate tooling record


# ═══ 📍 parent workflow pins ══════════════════════════════════════════════════════════════════════════════
# Local rollout contract; adopted vendor locks are deliberately independent.

PARENT = "myon-bioinformatics/myon-bioinformatics"


def test_platform_matrix_joins_independent_producers_before_upload():
    """The desktop tests and probe have separate outputs; both must finish before upload."""
    lane = yaml.safe_load((ROOT / ".github/workflows/platform-matrix.yml").read_text(encoding="utf-8"))["jobs"]["lane"]
    steps = lane["steps"]
    engine, = [step for step in steps if "scripts/ci_checks.py platform-tests" in step.get("run", "")]
    build, = [step for step in steps if "pysaiyanweboo.py --site build/site" in step.get("run", "")]
    probe, = [step for step in steps if "scripts/ci_checks.py platform-probe" in step.get("run", "")]
    join, = [step for step in steps if "wait-all" in step]
    upload, = [step for step in steps if "actions/upload-artifact@" in step.get("uses", "")]
    assert engine["id"] == "engine-tests"
    assert engine["background"] is True
    assert engine["if"] == "matrix.tests != ''"  # emulated-device lanes retain probe-only coverage
    assert build.get("background", False) is False
    assert probe.get("background", False) is False
    assert steps.index(engine) < steps.index(build) < steps.index(probe) < steps.index(join) < steps.index(upload)
    assert upload["if"] == "always()"
    assert upload["with"]["path"] == "build/platform"
    assert upload["with"]["if-no-files-found"] == "error"
    assert not any(step.get("continue-on-error") for step in (engine, build, probe, join))


def test_browser_fixture_server_uses_verified_shared_checkout():
    """Static HTTP fixtures use the same pinned BTK source in all existing lanes."""
    pins = set()
    workflows = {}
    for filename, job, command in (
        ("ui-smoke.yml", "screenshot", "scripts/ci_checks.py capture-ui"),
        ("platform-matrix.yml", "lane", "scripts/ci_checks.py platform-probe"),
        ("platform-matrix.yml", "report", "btklib.platform_probe merge"),
        ("platform-matrix.yml", "report", "btklib.platform_probe render"),
        ("successor-studios.yml", "successor", "tests/integration/flutter_browser.py"),
    ):
        if filename not in workflows:
            workflows[filename] = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text(encoding="utf-8"))
        lane = workflows[filename]["jobs"][job]
        steps = lane["steps"]
        checkout, = [step for step in steps if step.get("with", {}).get("repository") == "myon-bioinformatics/BrowserTestKit"]
        run, = [step for step in steps if command in step.get("run", "")]
        if command.startswith("btklib.platform_probe "):
            assert shlex.split(run["run"])[:5] == ["python3", "-S", "-m", *command.split()]
        assert steps.index(checkout) < steps.index(run)
        ref = checkout["with"]["ref"]
        assert re.fullmatch(r"[0-9a-f]{40}", ref)
        pins.add(ref)
        env = {**lane.get("env", {}), **run.get("env", {})}
        assert env["PYTHONPATH"] == "${{ github.workspace }}/" + checkout["with"]["path"]
        assert checkout["with"]["persist-credentials"] is False
    assert len(pins) == 1
    assert not (ROOT / "scripts/btk_platform_render.py").exists()
    # Compile without importing Playwright; a missing old fixture import must not
    # pass the offline tooling lane simply because browser files are not collected.
    for path in [ROOT / "scripts/ci_checks.py", ROOT / "tests/support.py",
                 *(ROOT / "tests/integration").glob("*.py")]:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
        assert not any(
            isinstance(node, ast.ImportFrom) and
            any(alias.name == "serve_directory" for alias in node.names)
            or isinstance(node, ast.Name) and node.id == "serve_directory"
            or isinstance(node, ast.FunctionDef) and node.name == "serve_directory"
            for node in ast.walk(tree)
        ), path


def test_browser_ci_does_not_install_gradio_or_repeat_the_aoi_host():
    """Gradio is an opt-in Aoi integration host, not a PSWB CI dependency."""
    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
        assert workflow.get("name") != "Local Gradio DOM", path
        for job in workflow.get("jobs", {}).values():
            for step in job.get("steps", []):
                for command in (step.get("run", ""), step.get("with", {}).get("cli", "")):
                    assert not re.search(r"--(?:only-)?group\s+gradio\b", command), path
    assert not (ROOT / "tests/integration/test_gradio_dom.py").exists()
    # The browser-only commands invoked by platform matrix must not implicitly
    # sync the local Gradio environment either.
    tree = ast.parse((ROOT / "scripts/ci_checks.py").read_text(encoding="utf-8"))
    for name in ("platform_tests", "platform_probe"):
        function, = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name]
        commands = [node for node in ast.walk(function) if isinstance(node, ast.List)
                    and len(node.elts) > 2 and all(isinstance(x, ast.Constant) for x in node.elts[:2])
                    and [x.value for x in node.elts[:2]] == ["uv", "run"]]
        assert len(commands) == 1, name
        assert [x.value for x in commands[0].elts[:6]] == ["uv", "run", "--locked", "--only-group", "world-test", "python"]


def test_parent_workflow_references_use_reviewed_rollout_commit():
    parent_workflow_pin = "main"  # 🔁 own sources follow main
    pins = []
    for path in sorted((ROOT / ".github/workflows").glob("*")):
        if path.suffix not in (".yml", ".yaml"):
            continue
        text = path.read_text(encoding="utf-8")
        # Capture mutable and shortened references too, rather than ignoring them.
        pins.extend(re.findall(r"uses:\s*['\"]?" + re.escape(PARENT) + r"/[^\s@'\"]+@([^\s'\"]+)", text))
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if re.fullmatch(r"\s+repository:\s*['\"]?" + re.escape(PARENT) + r"['\"]?\s*", line):
                refs = [re.fullmatch(r"\s+ref:\s*['\"]?([^\s'\"]+)['\"]?\s*", item) for item in lines[i + 1:i + 12]]
                if not any(re.fullmatch(r"\s+path:\s*['\"]?\.vendor-sync-tools['\"]?\s*", item) for item in lines[i + 1:i + 12]):
                    pins.append(next((m.group(1) for m in refs if m), None))
    assert pins, "shared parent references must remain observable"
    assert set(pins) == {parent_workflow_pin}, pins


def test_the_only_committed_html_is_the_front_page():
    """HTML is built from Python, not committed: ui.html (the front) is the one page in git; the usage guide becomes index.html; pages.yml builds examples/ at deploy time."""
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "*.html"], capture_output=True, text=True)
    if tracked.returncode == 0 and tracked.stdout:   # a checkout; an sdist has no index to ask
        assert tracked.stdout.split() == ["ui.html"]
    assert yaml.safe_load((ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8"))["jobs"]["deploy"]["with"]["build"] == "python3 -S pysaiyanweboo.py --site ."


# ═══ 🧪 junit evidence ════════════════════════════════════════════════════════════════════════════════════
# Keep tooling probe failures red while exporting compact failure identities.

def test_tooling_probe_child_keeps_exit_status_with_junit(tmp_path):
    from scripts.ci_checks import JUNIT_IMPORTER_PIN
    import pswlib   # 🏷 finds the held ironlib (vendor/ironlib)
    from ironlib.xml_structure import parse_xml_element
    importer = ROOT / ".junit-tools" / "xprobe" / "xprobe.py"
    if not importer.is_file() and os.environ.get("GITHUB_ACTIONS") != "true":
        pytest.skip("optional local JUnit regression: fetch the pinned importer (TOOLING.md, Python JUnit evidence)")
    assert importer.is_file(), "CI must provision the pinned test-only JUnit importer"
    ghi = cli_args.load_vendored("pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
    assert ghi.git_blob_sha(importer.read_bytes()) == JUNIT_IMPORTER_PIN[3]
    evidence = ROOT / "build" / "controlled-failure"  # ci.yml uploads this folder as junit-controlled-python-3.15
    evidence.mkdir(parents=True, exist_ok=True)
    fixture = tmp_path / "test_probe.py"
    fixture.write_text('''
import pytest
import gh_identity as ghi

@pytest.fixture
def unavailable(monkeypatch):
    monkeypatch.setattr(ghi.shutil, "which", lambda _: None)

def test_unavailable_command(unavailable):
    assert ghi.tool_versions(("git",), include_python=False) == {}

@pytest.mark.parametrize("command", ["PARAMETER_SENTINEL"], ids=["PARAMETER_SENTINEL"])
def test_wrong_probe_expectation(unavailable, command):
    print("STDOUT_SENTINEL")
    assert ghi.tool_versions(("git",), include_python=False) == "ASSERTION_SENTINEL", command

@pytest.fixture
def broken_setup():
    raise RuntimeError("SETUP_SENTINEL")

def test_probe_setup_error(broken_setup):
    pass

def test_skip():
    pytest.skip("synthetic skipped probe")
''', encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(ROOT / "vendor"), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTEST_ADDOPTS="")
    command = ["uv", "run", "pytest", str(fixture), "-c", os.devnull,
               "--rootdir", str(tmp_path), "--confcutdir", str(tmp_path), "-q"]
    plain = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    reported = subprocess.run(command + ["--junitxml", str(evidence / "junit.xml"),
                              "-o", "junit_logging=all"], cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=60)
    (evidence / "exit.json").write_text(json.dumps({"without_junit": plain.returncode,
                                                "with_junit": reported.returncode}), encoding="utf-8")
    assert plain.returncode == reported.returncode == 1, plain.stdout + plain.stderr + reported.stdout + reported.stderr
    # The fixed provider has already been verified; XML parsing belongs to Ironmate.
    spec = importlib.util.spec_from_file_location("probe_junit_xprobe", importer)
    xprobe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(xprobe)
    with (evidence / "junit.xml").open("rb") as stream:
        raw = stream.read(1_000_001)
    assert len(raw) <= 1_000_000
    imported = xprobe.cases_from_junit(parse_xml_element(raw), repository="myon-bioinformatics/PySaiyanWeBoo", report_id="controlled-probe")
    for invalid in (b"<testsuite>", b"<!DOCTYPE testsuite><testsuite/>", b"<testsuite>\xff</testsuite>"):
        with pytest.raises(ValueError):
            parse_xml_element(invalid)
    with pytest.raises(TypeError, match="ElementTree root"):
        xprobe.cases_from_junit("<testsuite/>")
    raw = raw.decode("utf-8")  # redaction sentinels only
    assert imported["truncated"] is False
    cases = imported["cases"]
    assert {(c["value"]["test"], c["value"]["kind"]) for c in cases} == {
        ("test_wrong_probe_expectation", "failure"), ("test_probe_setup_error", "error")}
    compact = xprobe.corpus_to_json(cases, jsonl=True)
    (evidence / "failure-identity.jsonl").write_text(compact, encoding="utf-8")
    assert all(c["context"]["commit_sha"] is None for c in cases)
    for sentinel in ("PARAMETER_SENTINEL", "STDOUT_SENTINEL", "ASSERTION_SENTINEL", "SETUP_SENTINEL"):
        assert sentinel in raw and sentinel not in compact


def test_junit_provider_staging_uses_one_fixed_pin(tmp_path, monkeypatch):
    from scripts import ci_checks
    ghi = cli_args.load_vendored("pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
    calls = []
    payload = b"fixture only"
    pin = ("xprobe", "a" * 40, "xprobe.py", ghi.git_blob_sha(payload))
    monkeypatch.setattr(ci_checks, "JUNIT_IMPORTER_PIN", pin)

    def fetch(repository, path, revision):
        calls.append((repository, path, revision))
        return payload

    monkeypatch.setattr(ghi, "remote_file_bytes", fetch)
    for root in (tmp_path / "baseline", tmp_path / "moved root"):
        ci_checks.stage_junit_importer(root)
        assert (root / ".junit-tools/xprobe/xprobe.py").read_bytes() == payload
        assert [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()] == [
            ".junit-tools/xprobe/xprobe.py"]
    assert calls == [("myon-bioinformatics/xprobe", "xprobe.py", pin[1])] * 2
    monkeypatch.setattr(ghi, "remote_file_bytes", lambda *args: b"wrong")
    rejected = tmp_path / "rejected"
    with pytest.raises(ValueError, match="source blob mismatch"):
        ci_checks.stage_junit_importer(rejected)
    assert not rejected.exists()


# ═══ 🧪 junit workflow contract ═══════════════════════════════════════════════════════════════════════════
# Guard the real workflow's failure/evidence contract, using test-only PyYAML.

CI_WORKFLOW = ROOT / ".github/workflows/ci.yml"
COMMAND = "uv run --locked pytest -n auto -v --junitxml=build/test-results/pytest-3.15.xml"
# 🐺 Err-o-RoadRunner's sentinel wraps the suite and returns pytest's exit code; the propositions are declared here.
SENTINEL = ("python -S build/sentinel-deps/erroroadrunner/erroroadrunner.py run --timeout 900 --summary"
            " --junit build/test-results/pytest-3.15.xml"
            " --report-json build/sentinel/sentinel.json --facts-json build/sentinel/sentinel-facts.json"
            ' --require "finishes=timed_out == false" --require "not_hung=hung == false"'
            ' --expect "keeps_talking=longest_silence_seconds < 300" -- ')
# 🎭 The parent's shared action fetches the providers (stage fetch), then NagoyAction gates that observation and keeps it
# (stage gate). Its provider list, role-report arguments and upload settings are pinned by the parent's own tests.
SENTINEL_ACTION = "myon-bioinformatics/myon-bioinformatics/.github/actions/sentinel@main"
GATE = {"stage": "gate", "scope": "${{ github.run_id }}/attempt-${{ github.run_attempt }}/py3.15",
        "artifact": "sentinel-python-3.15"}  # not junit-*: the collector's expected reports stay as they are
OBSERVED = "${{ !cancelled() && hashFiles('build/sentinel/sentinel-facts.json') != '' }}"


def _step(job, name):
    matches = [step for step in job["steps"] if step.get("name") == name]
    assert len(matches) == 1, name
    return matches[0]


def _upload(job, name):
    matches = [step for step in job["steps"]
               if step.get("uses", "").startswith("actions/upload-artifact@")
               and step.get("with", {}).get("name") == name]
    assert len(matches) == 1, name
    return matches[0]


def _assert_contract(workflow):
    floor = workflow["jobs"]["python-floor-page-contract"]
    stage = _step(floor, "Stage pinned JUnit provider on Python 3.12")
    verify = _step(floor, "Verify JUnit provider contract on Python 3.12")
    assert floor["steps"].index(stage) < floor["steps"].index(verify)
    assert stage["run"] == "python -S scripts/ci_checks.py stage-junit-importer"
    for step in (stage, verify):
        assert step.get("if") is None
        assert step.get("continue-on-error", False) is False
    producer = workflow["jobs"]["tooling"]
    run = _step(producer, "Run pytest")
    assert producer.get("continue-on-error", False) is False
    assert run.get("continue-on-error", False) is False
    assert run.get("if") is None
    # The exact normalized command rejects || true, set +e and trailing exit 0.
    assert " ".join(run["run"].split()) == SENTINEL + COMMAND
    # The gate reads the facts the sentinel wrote, in the same job, and its failure fails the job.
    fetch = _step(producer, "Fetch the sentinel and its gate providers")
    gate = _step(producer, "Gate and preserve the suite observation")
    assert [s for s in producer["steps"] if "/.github/actions/sentinel@" in s.get("uses", "")] == [fetch, gate]
    # Defaults: providers under build/sentinel-deps (the wrapped command's path), observation in build/sentinel.
    assert fetch["uses"] == SENTINEL_ACTION and fetch["with"] == {"stage": "fetch"}
    assert fetch.get("continue-on-error", False) is False and fetch.get("if") is None
    assert producer["steps"].index(fetch) < producer["steps"].index(run)
    assert producer["steps"].index(run) + 1 == producer["steps"].index(gate)
    assert gate["uses"] == SENTINEL_ACTION and gate["with"] == GATE
    assert gate.get("continue-on-error", False) is False and gate.get("if") == OBSERVED and "env" not in gate
    # Enable only the canonical distribution case; do not let env alter pytest or evidence.
    assert run.get("env") == {"PSWB_DISTRIBUTION_CHECK": "1"}
    for name, path in (
        ("junit-python-3.15", "build/test-results/pytest-3.15.xml"),
        ("junit-controlled-python-3.15", "build/controlled-failure/"),
    ):
        upload = _upload(producer, name)
        assert producer["steps"].index(run) < producer["steps"].index(upload)
        assert upload.get("if") == "always()"
        assert upload.get("continue-on-error", False) is False
        assert upload["with"]["path"].strip() == path
        assert upload["with"]["if-no-files-found"] == "error"
        assert upload["with"]["retention-days"] == 14
    collector = workflow["jobs"]["failure-identity"]
    assert collector["needs"] == ["changes", "python-floor-page-contract", "vendor-locked", "tooling", "actionlint", "python-result-parity"]
    assert collector["if"] == "${{ !cancelled() && (needs.changes.outputs.product_changed == 'true' || contains(needs.*.result, 'failure')) }}"
    assert collector["with"]["producer-failed"] == "${{ contains(needs.*.result, 'failure') }}"
    assert collector["permissions"] == {"contents": "read", "actions": "read"}
    assert collector.get("continue-on-error", False) is False
    assert collector["uses"] == ("myon-bioinformatics/myon-bioinformatics/.github/workflows/"
                                 "reusable-junit-identity.yml@main")
    reports = json.loads(collector["with"]["expected-reports"])
    assert isinstance(reports, list) and len(reports) == 2
    assert set(reports) == {
        "junit-python-3.15/pytest-3.15.xml",
        "junit-controlled-python-3.15/junit.xml",
    }


def test_failure_evidence_workflow_contract():
    _assert_contract(yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8")))


def test_failure_evidence_contract_rejects_unsafe_mutations():
    workflow = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))
    _assert_contract(workflow)  # A broken baseline must not make all mutants pass.
    producer = workflow["jobs"]["tooling"]
    run_index = producer["steps"].index(_step(producer, "Run pytest"))
    fetch_index = producer["steps"].index(_step(producer, "Fetch the sentinel and its gate providers"))
    job_path = ("jobs", "tooling")
    run_path = job_path + ("steps", run_index)
    collector_path = ("jobs", "failure-identity")
    floor = workflow["jobs"]["python-floor-page-contract"]
    stage_index = floor["steps"].index(_step(floor, "Stage pinned JUnit provider on Python 3.12"))
    stage_path = ("jobs", "python-floor-page-contract", "steps", stage_index)
    mutations = [
        ("floor stage masks failure", stage_path + ("continue-on-error",), True),
        ("floor stage skips staging", stage_path + ("if",), "false"),
        ("job masks failure", job_path + ("continue-on-error",), True),
        ("step masks failure", run_path + ("continue-on-error",), True),
        ("shell masks failure", run_path + ("run",), SENTINEL + COMMAND + " || true"),
        ("shell disables fail-fast", run_path + ("run",), "set +e\n" + SENTINEL + COMMAND),
        ("suite is not observed", run_path + ("run",), COMMAND),
        ("sentinel hides the exit code", run_path + ("run",),
         SENTINEL.replace(" run --timeout", " run --exit-mode sentinel --timeout") + COMMAND),
        ("a required proposition is dropped", run_path + ("run",),
         SENTINEL.replace(' --require "not_hung=hung == false"', "") + COMMAND),
        ("gate masks failure", job_path + ("steps", run_index + 1, "continue-on-error"), True),
        ("gate runs without an observation", job_path + ("steps", run_index + 1, "if"), "always()"),
        ("gate judges another document", job_path + ("steps", run_index + 1, "with"), GATE | {"observation": "other"}),
        ("gate records another scope", job_path + ("steps", run_index + 1, "with", "scope"), "${{ github.run_id }}"),
        ("observation joins the junit artifacts", job_path + ("steps", run_index + 1, "with", "artifact"),
         "junit-sentinel-python-3.15"),
        ("gate leaves the shared action's main", job_path + ("steps", run_index + 1, "uses"),
         SENTINEL_ACTION.replace("@main", "@v1")),
        ("providers fetched elsewhere", job_path + ("steps", fetch_index, "with"),
         {"stage": "fetch", "path": "build/other-deps"}),
        ("providers fetched conditionally", job_path + ("steps", fetch_index, "if"), "false"),
        ("distribution check disabled", run_path + ("env",), {"PSWB_DISTRIBUTION_CHECK": "0"}),
        ("producer gains pytest flags", run_path + ("env",),
         {"PSWB_DISTRIBUTION_CHECK": "1", "PYTEST_ADDOPTS": "--collect-only"}),
        ("collector skips failed producer", collector_path + ("if",), "success()"),
        ("collector loses dependency", collector_path + ("needs",), ["changes", "tooling"]),
        ("collector masks actual failure", collector_path + ("with", "producer-failed"), False),
        ("collector gains write permission", collector_path + ("permissions", "actions"), "write"),
        ("collector missing report", collector_path + ("with", "expected-reports"), "[]"),
        ("collector unexpected report", collector_path + ("with", "expected-reports"),
         json.dumps(["junit-python-3.15/pytest-3.15.xml",
                     "junit-controlled-python-3.15/junit.xml", "unexpected/report.xml"])),
    ]
    for name in ("junit-python-3.15", "junit-controlled-python-3.15"):
        index = producer["steps"].index(_upload(producer, name))
        path = job_path + ("steps", index)
        mutations.extend([
            (name + " loses always", path + ("if",), None),
            (name + " ignores missing XML", path + ("with", "if-no-files-found"), "ignore"),
            (name + " retains raw for 90 days", path + ("with", "retention-days"), 90),
        ])
    for label, path, value in mutations:
        mutated = deepcopy(workflow)
        target = mutated
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        try:
            _assert_contract(mutated)
        except AssertionError:
            continue
        pytest.fail(f"unsafe workflow mutation escaped: {label}")


# ═══ 🩺 repository diagnostics ════════════════════════════════════════════════════════════════════════════

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pysaiyanweboo  # noqa: E402
import pytest  # noqa: E402
from support import node26, node_js  # noqa: E402
from pswlib import chrome as chromelib  # 🧰 #710: the page chrome lives in pswlib/chrome.py
from pswlib import page as pagelib  # 📄 #710: page documents live in pswlib/page.py
from pswlib import guide as guidelib  # 📘 #710: guide sites live in pswlib/guide.py
from pswlib import runbook as runbooklib  # 🤖 #710: runbooks live in pswlib/runbook.py
JS = sourceslib.js_source("repository-diagnostics.js")
CSS = sourceslib.css_source("repository-diagnostics.css")


@pytest.mark.skipif(not node26(), reason="run_node requires Node 26+")
def test_renderer_contract_in_node():
    # repository-diagnostics.js in Node: commit line, escaped render, observation cards (https links only) and mount() with a fake fetch.
    diagnostics_js = r"""const fs = require("fs");
const path = require("path");
const assert = require("assert");
const renderer = require("./js/repository-diagnostics.js");

const fixturePath = path.join(REPO, "tests", "fixtures", "repository_metadata_v1.json");
const record = JSON.parse(fs.readFileSync(fixturePath, "utf8"));

assert.strictEqual(
  renderer.commitLine(record),
  "Commit 1376c703 · main · 2026-09-27T19:09:22+09:00 · chore: refresh metadata"
);

const html = renderer.render(record);
assert(html.includes("myon-bioinformatics/Ironmate"));
assert(html.includes("not measured"));
assert(html.includes("1.12 MiB"));

const hostile = JSON.parse(JSON.stringify(record));
hostile.repository.full_name = "<img src=x onerror=alert(1)>";
hostile.head.subject = "<script>alert(1)</script>";
const escaped = renderer.render(hostile);
assert(!escaped.includes("<script>"));
assert(!escaped.includes("<img src=x"));
assert(escaped.includes("&lt;script&gt;"));
assert(escaped.includes("&lt;img src=x onerror=alert(1)&gt;"));

const invalid = JSON.parse(JSON.stringify(record));
invalid.measurements.working_tree_bytes = -5;
assert.throws(() => renderer.render(invalid), /invalid byte measurement/);

// The resolver part: a card per observation, values escaped, a link only for https:// (never javascript:).
const resolver = {auth: "anonymous", status: "ok", observations: [
  {kind: "repository", status: "public", http_status: 200, url: "https://github.com/myon-bioinformatics/Ironmate"},
  {kind: "<b>pages</b>", status: "missing", http_status: null, url: "javascript:alert(1)"}]};
assert.strictEqual(renderer.summaryLine(resolver), "Auth: anonymous \u00b7 Status: ok");
const cards = renderer.renderObservations(resolver);
assert.strictEqual((cards.match(/<article class="ui-card">/g) || []).length, 2);
assert(cards.includes('<a href="https://github.com/myon-bioinformatics/Ironmate" target="_blank" rel="noopener">'));
assert(cards.includes("<span>javascript:alert(1)</span>") && !cards.includes('href="javascript'));
assert(cards.includes("&lt;b&gt;pages&lt;/b&gt;") && cards.includes("HTTP: not observed") && cards.includes("HTTP: 200"));

// mount(document, url): one no-store GET fills #metadata, #summary and #observations; a failed GET says so and leaves no cards.
function page() {
  const ids = {metadata: {innerHTML: ""}, summary: {textContent: "Loading\u2026"}, observations: {innerHTML: "x"}};
  return {ids, getElementById: id => ids[id]};
}
(async () => {
  const seen = [], realFetch = globalThis.fetch;
  try {
    globalThis.fetch = (url, opts) => { seen.push([url, opts.cache]); return Promise.resolve({ok: true, json: () => Promise.resolve({metadata: record, resolver})}); };
    const ok = page();
    await renderer.mount(ok, "./repository-diagnostics.json");
    assert.deepStrictEqual(seen, [["./repository-diagnostics.json", "no-store"]]);
    assert(ok.ids.metadata.innerHTML.includes("myon-bioinformatics/Ironmate"));
    assert.strictEqual(ok.ids.summary.textContent, "Auth: anonymous \u00b7 Status: ok");
    assert.strictEqual(ok.ids.observations.innerHTML, cards);
    globalThis.fetch = () => Promise.resolve({ok: false});
    const bad = page();
    await renderer.mount(bad, "./missing.json");
    assert.strictEqual(bad.ids.summary.textContent, "Diagnostics could not be loaded.");
    assert.strictEqual(bad.ids.observations.innerHTML, "");
  } finally { globalThis.fetch = realFetch; }
  console.log("repository-diagnostics.js ok");
})().catch(error => { console.error(error); process.exitCode = 1; });

// Observation cards and the summary line are rendered by the same module, escaped the same way.
{
  const resolver = {auth: "anonymous", status: "observed", observations: [
    {kind: "pages", status: "#reachable", http_status: 200, url: "https://example.test/<x>"},
    {kind: "api", status: "#unverified", http_status: null, url: "https://example.test/api"},
  ]};
  assert.strictEqual(renderer.summaryLine(resolver), "Auth: anonymous \u00b7 Status: observed");
  assert.strictEqual(renderer.summaryLine(null), "Auth: unknown \u00b7 Status: unknown");
  const cards = renderer.renderObservations(resolver);
  assert.strictEqual((cards.match(/<article class="ui-card">/g) || []).length, 2);
  assert(cards.includes("HTTP: 200") && cards.includes("HTTP: not observed"));
  assert(cards.includes("https://example.test/&lt;x&gt;") && !cards.includes("<x>"));
  assert.strictEqual(renderer.renderObservations({}), "");
  assert.strictEqual(typeof renderer.mount, "function");
}"""
    assert "repository-diagnostics.js ok" in node_js(diagnostics_js).stdout


def test_renderer_is_reusable_and_schema_gated():
    assert "global.RepositoryDiagnostics = api" in JS
    assert 'record.schema_version !== "1.0"' in JS
    assert "Commit " in JS
    assert "not measured" in JS


def test_renderer_escapes_dynamic_content():
    assert "function esc(value)" in JS
    assert "esc(commitLine(record))" in JS
    assert "esc(record.repository.full_name)" in JS


def test_renderer_has_responsive_component_css():
    assert ".repo-diagnostics" in CSS
    assert "background:var(--ui-panel,#fff);color:var(--ui-fg,#222)" in CSS   # 🎨 follows the page theme (terminal too)
    assert "@media(max-width:600px)" in CSS
    assert "font-variant-numeric:tabular-nums" in CSS


def test_renderer_requires_repository_identity():
    assert 'typeof record.repository.full_name !== "string"' in JS
    assert 'class="repo-diagnostics__repository"' in JS


def test_the_page_body_is_also_the_component():
    """repository_diagnostics_body() is the page's body (the page itself is unchanged), so a page of your own or COMPONENTS reuse it."""
    import pytest
    body = diagnosticslib.repository_diagnostics_body("myon-bioinformatics/ascii_artist")
    page = diagnosticslib.repository_diagnostics_page("myon-bioinformatics/ascii_artist")
    assert '<main class="ui-page">' + body + "</main>" in page and "<script" not in body
    assert body.startswith('<img src="./icon.png" width="80" height="80"') and 'id="metadata"' in body and 'id="observations"' in body
    parts = componentslib.component_parts("repository-diagnostics", "x/y")
    assert parts["html"] == diagnosticslib.repository_diagnostics_body("x/y") and parts["css"] == CSS
    assert parts["js"] == JS + '\nRepositoryDiagnostics.mount(document, "./repository-diagnostics.json");\n'
    for bad in ({"icon": "data:image/png;base64,AAAA"}, {"json_name": "../x.json?y"}):
        with pytest.raises(ValueError):
            diagnosticslib.repository_diagnostics_body("o/r", **bad)
    assert "<span>' + esc(url) + '</span>" in JS                                   # a link only for https://, other URLs as text


def test_build_meta_assembles_real_gh_identity_observations(tmp_path):
    """🏷️ Identity and dirty status come from a real checkout through gh_identity; Actions refs never replace them."""
    ghi = cli_args.load_vendored("pysaiyanweboo_vendor_gh_identity", ROOT / "vendor/gh_identity.py")
    git = lambda *args: subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    git("init", "-q", "-b", "main")
    (tmp_path / "a.txt").write_text("a\n")
    git("add", "a.txt")
    git("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "first <line>")
    (tmp_path / "_site").mkdir()
    (tmp_path / "_site/index.html").write_text("out\n")
    head = ghi.checkout_head(tmp_path)
    env = {"GITHUB_REPOSITORY": "o/r", "GITHUB_SHA": "a" * 40, "GITHUB_REF_NAME": "87/merge"}
    meta = diagnosticslib.build_meta(head, status=ghi.git_status(tmp_path), env=env, version=1, ignore=("_site",))
    assert list(meta) == ["version", "sha", "shortSha", "ref", "committedAt", "subject", "commitUrl", "dirty"]
    assert (meta["version"], meta["sha"], meta["shortSha"], meta["ref"]) == ("1", head["sha"], head["sha"][:8], "main")
    assert meta["commitUrl"] == "https://github.com/o/r/commit/" + head["sha"] and meta["dirty"] is False
    (tmp_path / "b.txt").write_text("b\n")
    assert diagnosticslib.build_meta(head, status=ghi.git_status(tmp_path), env=env, ignore=("_site",))["dirty"] is True
    assert diagnosticslib.build_meta(head, status=ghi.git_status(tmp_path), env={})["commitUrl"] is None
    html = diagnosticslib.build_meta_html(meta)
    assert html.startswith('<p id="build-meta" class="ui-muted">Version 1 · <a href="https://github.com/o/r/commit/')
    assert "first &lt;line&gt;" in html and "(dirty" not in html


def test_build_meta_is_unknown_rather_than_clean_when_unobserved():
    meta = diagnosticslib.build_meta(None, env={"GITHUB_REPOSITORY": "o/r"})
    assert meta == dict.fromkeys(("version", "sha", "shortSha", "ref", "committedAt", "subject", "commitUrl", "dirty"))
    assert diagnosticslib.build_meta(None, status={"truncated": True, "records": []}, env={})["dirty"] is None
    assert diagnosticslib.build_meta_html(meta) == '<p id="build-meta" class="ui-muted"><span>Commit unknown</span> · (dirty unknown)</p>'
    assert diagnosticslib.build_meta_html({**meta, "dirty": True}).endswith(" · (dirty)</p>")


def test_renderer_mounts_the_page_from_one_json():
    assert "function renderObservations(resolver)" in JS and "function mount(doc, url)" in JS
    assert 'summary.textContent = "Diagnostics could not be loaded."' in JS
    assert "esc(item && item.kind" in JS and 'esc(url)' in JS


def test_repository_diagnostics_page_is_self_contained():
    html = diagnosticslib.repository_diagnostics_page("myon-bioinformatics/markdown")
    assert html.startswith("<!doctype html>")
    assert "<title>myon-bioinformatics/markdown repository diagnostics</title>" in html
    assert "cdn.jsdelivr.net" not in html and "<link rel=\"stylesheet\"" not in html
    assert "/* css/repository-diagnostics.css */" in html and "/* css/themes/modern.css */" in html
    assert "global.RepositoryDiagnostics = api" in html
    assert 'RepositoryDiagnostics.mount(document, "./repository-diagnostics.json");' in html
    assert 'href="./repository-diagnostics.jsonl"' in html and 'src="./icon.png"' in html
    assert 'href="./favicon.png"' in html and 'rel="apple-touch-icon" href="./icon.png"' in html
    assert '<body data-ui-theme="modern">' in html


def test_repository_diagnostics_page_options_and_rejections():
    import pytest
    html = diagnosticslib.repository_diagnostics_page("o/r", theme="github-like", icon=None, favicon=None, json_name="d.json", jsonl_name="d.jsonl")
    assert '<body data-ui-theme="github-like">' in html and "<img" not in html and 'mount(document, "./d.json")' in html
    for repository in ("markdown", "o/r/x", "<b>/r", ""):
        with pytest.raises(ValueError):
            diagnosticslib.repository_diagnostics_page(repository)
    with pytest.raises(ValueError):
        diagnosticslib.repository_diagnostics_page("o/r", json_name="../x.json?y")
    with pytest.raises(ValueError):
        diagnosticslib.repository_diagnostics_page("o/r", theme="nope")


def test_table_escapes_and_classes():
    import pytest
    html = partslib.table(("Env", "Verdict"), [("linux-chromium", "pass"), ("<x>", None)], caption="c", id="facts",
                        row_classes=["ui-pass", None])
    assert html.startswith('<table class="ui-table" id="facts"><caption>c</caption><thead><tr><th scope="col">Env</th>')
    assert '<tr class="ui-pass"><td>linux-chromium</td><td>pass</td></tr><tr><td>&lt;x&gt;</td><td></td></tr>' in html
    assert partslib.table(("a",), [("<b>bold</b>",)], trusted_html=True).count("<b>bold</b>") == 1
    with pytest.raises(ValueError):
        partslib.table(("a",), [("1", "2")])
    with pytest.raises(ValueError):
        partslib.table(("a",), [("1",)], row_classes=[])
    assert ".ui-table,.ui-elements table{" in sourceslib.css_source("components.css")


def test_terminal_is_a_token_only_theme():
    tokens = sourceslib.css_source("tokens.css")
    assert "terminal" in themelib.CANDIDATE_THEMES
    assert 'body[data-ui-theme="terminal"]{--ui-bg:#0a0e10;' in tokens
    # 🔤 one text face across themes (Meiryo, UI_FONT): no theme swaps --ui-font for the mono stack
    assert all("--ui-font" not in palette for palette in themelib.theme_palettes().values())
    assert tokens.count("--ui-font:") == 1 and f"--ui-font:{sharedlib.UI_FONT.replace(', ', ',')}" in tokens
    assert "color-scheme:dark" in tokens.split('body[data-ui-theme="terminal"]')[1].split("}")[0]
    assert '<body data-ui-theme="terminal">' in pagelib.render_document("x", theme="terminal")
    glyphs = sourceslib.css_source("themes/terminal.css")  # presentation only; the palette stays in tokens.css
    assert "--ui-" not in glyphs.split("{", 1)[0] and 'body[data-ui-theme="terminal"] .ui-title::before{content:"# "' in glyphs
    assert "/* css/themes/terminal.css */" in themelib.core_css("terminal")


def test_core_css_is_the_small_bundle():
    import pytest
    core = themelib.core_css()
    assert core.startswith("@layer base,components,theme;") and "/* css/themes/modern.css */" in core
    assert ".ui-table,.ui-elements table{" in core and ".ui-pass{" in core and "/* css/shell.css */" not in core
    # 6150 keeps the small-bundle cap after modern's --ui-danger token (4.5:1 on the dark ground) and the 28-byte
    # `.ui-title{text-wrap:balance}` rule (the bundle was 6098 bytes before it, 6126 with it).
    # 6380: plus the terminal theme's light palette (231 bytes, the same 48 to spare as before).
    # 6600: plus the 203-byte textarea field-sizing rule in components.css (same spare, rounded).
    # 6950: plus the 336-byte opt-in .ui-stagger rule in components.css (same spare, rounded).
    # 7150: plus the 172-byte opt-in .ui-clamp rule in components.css (same spare, rounded).
    # 7550: plus the 385-byte opt-in .ui-hint rule in components.css (same spare, rounded).
    # 7850: plus the 257-byte opt-in .ui-ident-name rule in components.css (same spare, rounded).
    # 8530: plus the derived alpha tokens and @supports(alpha()) block in tokens.css/components.css (#971, same spare, rounded).
    assert len(core) < 8530 < len(sourceslib.bundled_css())
    assert 'body[data-ui-theme="terminal"]' in themelib.core_css("terminal") and 'body[data-ui-theme="green"]' in themelib.core_css("green")
    with pytest.raises(ValueError):
        themelib.core_css("nope")
    assert ".ui-tag.ui-pass{" in sourceslib.css_source("components.css")


def test_theme_css_registers_a_consumer_palette():
    import pytest
    css = themelib.theme_css("ironmate", {"--ui-bg": "#edf0ec", "--ui-fg": "#213a3c", "--ui-accent": "#087d79"})
    assert css == '@layer theme{body[data-ui-theme="ironmate"]{--ui-bg:#edf0ec;--ui-fg:#213a3c;--ui-accent:#087d79;color-scheme:light}}\n'
    assert "color-scheme:dark" in themelib.theme_css("night", {"--ui-bg": "#000000"})
    for name, tokens in (("Bad", {"--ui-bg": "#fff"}), ("x", {"--ui-fg": "#fff"}), ("x", {"--ui-bg": "#fff", "color": "red"})):
        with pytest.raises(ValueError):
            themelib.theme_css(name, tokens)
    assert '<body data-ui-theme="ironmate">' in pagelib.render_document("x", theme="ironmate")  # registered above
    with pytest.raises(ValueError):
        pagelib.render_document("x", theme="never-registered")
    assert '<body data-ui-theme="auto">' in pagelib.render_document("x", theme="auto")


def test_ui_elements_opt_in_styles_bare_form_elements():
    css = sourceslib.css_source("components.css")
    assert ".ui-elements button," in css and ".ui-elements textarea," in css and ".ui-elements table{" in css
    assert "[type=checkbox],[type=radio],[type=range],[type=color],[type=file])" in css
    assert ".ui-elements button:hover{border-color:var(--ui-accent)}" in css


def test_textarea_field_sizing_is_textarea_only():
    css = sourceslib.css_source("components.css")
    # field-sizing:content grows with the text; rows stays as the fallback where unsupported.
    # inline-size:100% stops the content-sized width shrink-wrapping; flex rows keep their basis.
    assert ("textarea.ui-input,.ui-elements textarea{field-sizing:content;inline-size:100%;"
            "min-inline-size:0;box-sizing:border-box;min-block-size:calc(2lh + 18px);"
            "max-block-size:32rem;overflow-y:auto;resize:vertical}") in css
    assert css.count("field-sizing") == 1  # input/select keep their fixed layout


def test_ui_stagger_is_opt_in_and_reduced_motion_safe():
    css = sourceslib.css_source("components.css")
    # Opt-in only (.ui-stagger > *): no existing component gains motion.
    # Fallback first: the --ui-stagger-i delay is the plain declaration;
    # sibling-index() (Baseline 2026-08) overrides it inside @supports.
    # The whole rule is gated on no-preference, so reduced motion = no animation.
    assert "@media(prefers-reduced-motion:no-preference){.ui-stagger>*{" in css
    assert "animation-delay:calc(var(--ui-stagger-i,0)*40ms)" in css
    assert "@supports(top:calc(sibling-index()*1px))" in css
    assert "animation-delay:min(calc((sibling-index() - 1)*40ms),400ms)" in css
    assert css.count("sibling-index") == 4  # stagger probe/delay plus the .ui-ident-name pair
    # Focus changes keyframe values, not animation identity or delay: keyboard links
    # stay visible during the backwards-fill delay and the timeline never restarts.
    assert ".ui-stagger>*:focus-within{--ui-stagger-o:1;--ui-stagger-y:0px}" in css
    assert "@keyframes ui-stagger-in{from{opacity:var(--ui-stagger-o,0);translate:0 var(--ui-stagger-y,4px)}}" in css
    assert css.count("ui-stagger") == 10  # original rule plus focus selector and its four variable names


def test_ui_stagger_first_consumer_is_the_examples_index_only():
    # The first .ui-stagger consumer (#920 follow-up): the examples index card
    # grid opts in and stamps --ui-stagger-i per card for the fallback delay;
    # the front page's parts room reuses the same cards without the motion.
    index = sitelib.example_pages()["examples/index.html"]
    assert index.count('class="ui-grid ui-stagger"') == 1
    assert [int(n) for n in re.findall(r"--ui-stagger-i:(\d+)", index)] == list(range(10))
    assert "ui-stagger" not in sitelib._example_cards("./examples/")


def test_ui_ident_name_is_opt_in_and_fallback_first():
    css = sourceslib.css_source("components.css")
    # Opt-in only (.ui-ident-name > *): no existing component gains a name.
    # Fallback first: the explicit --ui-ident-name (or none) is the plain
    # declaration; ident() + sibling-index() generate ui-item-1, ui-item-2, ...
    # and the dashed anchor form only inside @supports.
    assert ".ui-ident-name>*{view-transition-name:var(--ui-ident-name,none)}" in css
    assert '@supports(view-transition-name:ident("ui-item-" 1))' in css
    assert 'view-transition-name:ident("ui-item-" sibling-index())' in css
    assert 'anchor-name:ident("--ui-item-" sibling-index())' in css
    assert css.count("ui-ident-name") == 3  # two selectors and the fallback variable


def test_ui_clamp_is_opt_in_with_prefixed_fallback_first():
    css = sourceslib.css_source("components.css")
    # Opt-in only (.ui-clamp): no existing component truncates its text.
    # Fallback first: the -webkit- trio every current browser needs, then the
    # standard line-clamp (Chrome 162) with the same --ui-clamp-lines count,
    # so supporting browsers take the unprefixed declaration and the rest
    # keep the prefixed clamp. The full text stays in the DOM either way.
    assert (".ui-clamp{display:-webkit-box;-webkit-box-orient:vertical;"
            "-webkit-line-clamp:var(--ui-clamp-lines,3);"
            "line-clamp:var(--ui-clamp-lines,3);overflow:hidden}") in css
    assert css.count("line-clamp") == 2  # the prefixed fallback and the standard property
    assert css.count("ui-clamp") == 3  # the class and the two --ui-clamp-lines reads


def test_write_bundle_and_check_bundle_round_trip(tmp_path):
    import subprocess
    import sys
    brand = ("acme", {"--ui-bg": "#ffffff", "--ui-fg": "#000000"})
    target = tmp_path / "site.css"
    fields = bundleslib.write_bundle(target, theme="terminal", brand=brand, extra_css=".x{}", note="scripts/x.py")
    text = target.read_text(encoding="utf-8")
    head, body = text.split("\n", 1)
    assert head == f"/* pswb-bundle/1 commit={fields['commit']} sha256={hashlib.sha256(body.encode()).hexdigest()} scripts/x.py*/"
    assert fields["commit"] == (bundleslib.source_commit() or "unknown")
    assert body == themelib.core_css("terminal") + themelib.theme_css(*brand) + ".x{}"
    assert bundleslib.check_bundle(target, theme="terminal", brand=brand, extra_css=".x{}") == []
    assert "stale" in bundleslib.check_bundle(target, theme="terminal")[0]
    target.write_text(text + "/*hand*/", encoding="utf-8")
    assert "sha256" in bundleslib.check_bundle(target, theme="terminal", brand=brand, extra_css=".x{}")[0]
    assert bundleslib.check_bundle(tmp_path / "none.css")
    import pytest
    with pytest.raises(ValueError):
        bundleslib.write_bundle(target, note="two\nlines")
    second = tmp_path / "second.css"
    bundleslib.write_bundle(second, theme=None, extra_css=".y{}")  # a sheet loaded after the first: no second core
    assert second.read_text(encoding="utf-8").split("\n", 1)[1] == ".y{}"
    assert bundleslib.check_bundle(second, theme=None, extra_css=".y{}") == []
    # The CLI is the same two calls, so Node (vendor/py_launch.cjs) and python -S consumers get the same bytes.
    spec = tmp_path / "brand.json"
    spec.write_text('{"name": "acme", "tokens": {"--ui-bg": "#ffffff", "--ui-fg": "#000000"}}', encoding="utf-8")
    (tmp_path / "extra.css").write_text(".x{}", encoding="utf-8")
    cli = ["--theme", "terminal", "--brand", spec, "--extra-css", tmp_path / "extra.css"]
    assert pswb_cli(*cli, "--bundle", target, "--note", "scripts/x.py").returncode == 0
    assert target.read_text(encoding="utf-8").split("\n", 1)[1] == body
    assert pswb_cli(*cli, "--bundle-check", target).returncode == 0
    assert pswb_cli("--bundle-check", target).returncode == 1


def test_source_commit_is_the_checkout_head_or_the_install_record():
    commit = bundleslib.source_commit()
    assert commit is None or (len(commit) == 40 and int(commit, 16) >= 0)


def test_check_theme_reads_every_palette_we_ship_and_names_what_fails():
    for name, tokens in themelib.theme_palettes().items():
        assert themelib.check_theme(tokens) == [], name
    for hue in (0.0, 0.17, 0.5, 0.83):
        for dark in (False, True):
            assert themelib.check_theme(themelib.theme_palette(hue, dark=dark)) == [], (hue, dark)
    pale = {"--ui-bg": "#edf0ec", "--ui-panel": "#ffffff", "--ui-fg": "#213a3c", "--ui-muted": "#657970",
            "--ui-border": "#d9e0d9", "--ui-accent": "#087d79", "--ui-danger": "#bc4e40"}
    problems = themelib.check_theme(pale)
    assert any(p.startswith("--ui-muted #657970 on --ui-bg #edf0ec: contrast 4.04 < 4.5") for p in problems)
    assert any(p.startswith("--ui-border") for p in problems) and not any("--ui-fg" in p for p in problems)
    assert themelib.check_theme(pale, minimum=4.0, border_minimum=1.1) == []
    assert themelib.check_theme({"--ui-bg": "#fff"})[0] == "--ui-bg: '#fff' is not #rrggbb"


def test_every_page_says_which_pswb_drew_it():
    page = pagelib.render_document("x")
    match = sharedlib.GENERATOR_META.search(page)
    assert match and match.group(1) == (sharedlib.installed_commit() or "checkout")  # never the checkout's HEAD: it moves
    assert page.index('name="generator"') < page.index("<title>")
    assert sharedlib.GENERATOR_META.search(diagnosticslib.repository_diagnostics_page("o/r"))


def test_core_prints_and_respects_reduced_motion_and_auto_scheme():
    base = sourceslib.css_source("base.css")
    assert "@media print{body{background:#fff;color:#000}" in base and ".ui-no-print{display:none}" in base
    assert ".ui-print-only{display:none}" in base and "@media(prefers-reduced-motion:reduce)" in base
    tokens = sourceslib.css_source("tokens.css")
    assert 'body[data-ui-theme="auto"]{color-scheme:dark light}' in tokens
    assert tokens.index("@layer theme{") < tokens.index('body[data-ui-theme="green"]')  # layered, not unlayered (#687)
    light = tokens.split('@media(prefers-color-scheme:light){body[data-ui-theme="auto"]{', 1)[1].split("}", 1)[0]
    assert "--ui-bg:#ffffff" in light and "--ui-accent:#0969da" in light  # the github-like palette, not a copy
    assert "/* css/tokens.css */" in themelib.core_css("auto") and "themes/" not in themelib.core_css("auto")


def test_page_document_tabs_switch_without_a_script():
    import pytest
    tabs = {"type": "tabs", "tabs": [{"label": "🎞 <GIF>", "blocks": [{"type": "image", "src": "demo.gif", "alt": "demo"}]},
                                     {"label": "🧩 機能一覧", "blocks": [{"type": "table", "headers": ["機能"], "rows": [["検索"]]}]}]}
    page = pagelib.page_document({"schema": "pswb-page/1", "title": "Guide", "blocks": [tabs]})
    name = re.search(r'name="(ui-tabs-[0-9a-f]{8})"', page).group(1)
    assert page.count(f'name="{name}"') == 2 and f'id="{name}-0" checked>' in page and f'id="{name}-1">' in page
    assert f'<label class="ui-tab" for="{name}-0">🎞 &lt;GIF&gt;</label>' in page and page.count('<div class="ui-tab-panel">') == 2
    assert "<script" not in page and ">.ui-tab-row>span:nth-child(2)>.ui-tab-input:checked," in page and ">.ui-tab-panel:nth-child(3){display:block}" in page
    assert f'name="{name}"' in pagelib.page_document({"schema": "pswb-page/1", "title": "Guide", "blocks": [tabs]})   # stable
    named = pagelib.page_document({"schema": "pswb-page/1", "title": "Guide", "blocks": [{**tabs, "id": "demo"}]})
    assert 'name="ui-tabs-demo"' in named
    plain = pagelib.page_document({"schema": "pswb-page/1", "title": "Guide", "blocks": [{"type": "text", "text": "x"}]})
    assert ".ui-tab-panel" not in plain   # the rules come only with a tabs block
    for bad in ({**tabs, "tabs": tabs["tabs"][:1]}, {**tabs, "tabs": tabs["tabs"] * 5}, {**tabs, "id": "Bad id"},
                {**tabs, "tabs": [{"label": "x", "blocks": [], "extra": 1}, tabs["tabs"][1]]}, {**tabs, "extra": 1}):
        with pytest.raises(ValueError):
            pagelib.page_document({"schema": "pswb-page/1", "title": "Guide", "blocks": [bad]})


def test_home_screen_icons_manifest_and_base64_cache(tmp_path):
    """🏠 A see-through, non-square icon becomes square opaque 180/192/512 PNGs, a manifest and a Base64 cache in the spec;
    the page links them; an unchanged source reuses the cache; the CLI writes them next to the page."""
    import base64
    import pytest
    import subprocess
    import sys
    w, h = 3, 2                                            # top-left see-through, one opaque red pixel
    rgba = bytes([0, 0, 0, 0] * 5 + [255, 0, 0, 255])
    (tmp_path / "icon.png").write_bytes(studio.studio_png_encode(w, h, rgba))
    spec = {"schema": "pswb-page/1", "title": "🧪 Demo 利用ガイド", "icon": "./icon.png", "blocks": [{"type": "text", "text": "x"}]}
    cached, files = guidelib.home_screen(spec, tmp_path)
    assert sorted(files) == ["icon-180.png", "icon-192.png", "icon-512.png", "manifest.webmanifest"]
    for size in guidelib.HOME_SIZES:
        sw, sh, pixels = studio.studio_png_decode(files[f"icon-{size}.png"])
        assert (sw, sh) == (size, size) and set(pixels[3::4]) == {255}                       # square and opaque
        assert pixels[:3] == b"\xff\xff\xff" and base64.b64decode(cached["home"]["icons"][str(size)]) == files[f"icon-{size}.png"]
    manifest = json.loads(files["manifest.webmanifest"])
    assert manifest["short_name"] == cached["home"]["short_name"] == "🧪 Demo" and manifest["icons"][2]["sizes"] == "512x512"
    page = pagelib.page_document(cached)
    assert '<link rel="apple-touch-icon" sizes="180x180" href="./icon-180.png">' in page and 'href="./icon.png">' not in page.split("</head>")[0]
    assert '<link rel="manifest" href="./manifest.webmanifest">' in page and 'content="🧪 Demo"' in page
    stale = {**cached, "home": {**cached["home"], "icons": {**cached["home"]["icons"], "180": "AAAA"}}}
    assert guidelib.home_screen(stale, tmp_path)[0]["home"]["icons"]["180"] == "AAAA"           # same source: cache kept
    assert guidelib.home_screen({**stale, "home": {**stale["home"], "source_sha256": "0"}}, tmp_path)[0] == cached
    given = studio.studio_png_encode(1, 1, b"\x00\x80\x00\xff")                     # 📐 a size made elsewhere is kept
    (tmp_path / "icon-512.png").write_bytes(given)
    kept, files = guidelib.home_screen(spec, tmp_path)
    assert files["icon-512.png"] == given and kept["home"]["icons"]["180"] == cached["home"]["icons"]["180"]
    (tmp_path / "icon-512.png").unlink()
    with pytest.raises(ValueError):
        pagelib.page_document({**cached, "home": {"short_name": "x", "icons": {}}})
    (tmp_path / "page.json").write_text(json.dumps(spec), encoding="utf-8")
    page_result = cli_args.run_cli(ROOT / "pysaiyanweboo.py", "--page", str(tmp_path / "page.json"),
                                   "--home-screen", str(tmp_path), python_options=("-S",))
    assert page_result.returncode == 0, page_result.stderr
    out = page_result.stdout
    assert 'rel="manifest"' in out and (tmp_path / "icon-512.png").is_file()
    assert json.loads((tmp_path / "page.json").read_text(encoding="utf-8"))["home"] == cached["home"]


def test_page_document_builds_a_page_from_a_spec(tmp_path):
    import pytest
    import subprocess
    import sys
    spec = sitelib.EXAMPLES["page"]
    page = pagelib.page_document(spec, layouts=sitelib.EXAMPLES["page-layouts"])
    assert page.startswith("<!doctype html>") and '<h1 class="ui-title">Run report</h1>' in page
    assert '<span class="ui-tag ui-pass">12 pass</span>' in page and '<dl class="ui-kv"><dt>commit</dt><dd>abc1234</dd>' in page
    assert '<caption>per environment</caption>' in page and '<section class="ui-panel"><h2>Detail</h2><p class="ui-muted">Two paragraphs,</p><p class="ui-muted">separated' in page
    assert '<pre class="ui-output">$ run\nok</pre>' in page and '<a href="./receipt.json">receipt</a>' in page
    assert 'name="ui-layout"' in page and ":root{--ui-text:16px" in page and "/* css/components.css */" in page
    hostile = {"schema": "pswb-page/1", "title": "<b>", "blocks": [{"type": "text", "text": "<script>"}, {"type": "table", "headers": ["<h>", "n"], "rows": [["<c>", 1]]}]}
    out = pagelib.page_document(hostile)
    assert "<script>" not in out and "&lt;b&gt;" in out and "&lt;h&gt;" in out and "<td>1</td>" in out
    # ↔️ a spec table scrolls sideways in its own box, as a Markdown table does (named by its caption, else 表)
    assert '<div class="ui-shell-scroll" data-ui-scroll="table" data-scroll-label="per environment"><table' in page
    assert '<div class="ui-shell-scroll" data-ui-scroll="table" data-scroll-label="表"><table' in out
    for bad in ({"schema": "nope"}, {**spec, "extra": 1}, {**spec, "theme": "never"},
                {**spec, "blocks": [{"type": "links", "items": [{"href": "javascript:alert(1)"}]}]},
                {**spec, "blocks": [{"type": "image", "src": "//evil/x.png"}]},
                {**spec, "blocks": [{"type": "heading", "text": "x", "level": 7}]},
                {**spec, "blocks": [{"type": "card", "blocks": [{"type": "card", "blocks": [{"type": "card", "blocks": [{"type": "card", "blocks": []}]}]}]}]},
                {**spec, "blocks": [{"type": "what"}]}):
        with pytest.raises(ValueError):
            pagelib.page_document(bad)
    themelib.theme_css("acme", {"--ui-bg": "#ffffff", "--ui-fg": "#000000"})
    branded = pagelib.page_document({**spec, "theme": "acme"})
    assert '<body data-ui-theme="acme">' in branded and 'body[data-ui-theme="acme"]{--ui-bg:#ffffff' in branded
    (tmp_path / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
    done = pswb_cli("--page", tmp_path / "spec.json")
    assert done.returncode == 0 and sharedlib.GENERATOR_META.sub("", done.stdout) == sharedlib.GENERATOR_META.sub("", pagelib.page_document(spec))


def test_parts_document_shows_every_theme_in_its_own_frame():
    import pytest
    page = partslib.parts_document()
    assert page.count("<iframe") == len(themelib.PARTS_THEMES) == 8 and 'sandbox="allow-same-origin"' in page   # purple joined the candidates
    for theme in themelib.PARTS_THEMES:
        assert f'id="theme-{theme}"' in page and f'data-ui-theme=&quot;{theme}&quot;' in page
    assert "<script" not in page and page.count("type=&quot;radio&quot; name=&quot;ui-layout&quot;") == len(themelib.PARTS_THEMES) * 4
    themelib.theme_css("acme", {"--ui-bg": "#ffffff", "--ui-fg": "#000000"})
    assert partslib.parts_document(themes=("modern", "acme")).count("<iframe") == 2
    with pytest.raises(ValueError):
        partslib.parts_document(themes=("never",))
    assert "examples/parts.html" in sitelib.example_pages()


# ═══ 📄 single file ═══════════════════════════════════════════════════════════════════════════════════════
# Exercise copied artifacts in isolated stdlib-only interpreters.
# 📦 The offline copy uses the same held runtime and assets as an installed wheel, with no vendor directory.

def test_copied_artifact_renders_without_node_or_vendor(tmp_path):
    copy_runtime_sources(tmp_path)
    code = ("import shutil,sys\nfrom pathlib import Path\nshutil.which = lambda *a: None\nfrom pswlib import page as pagelib\n"
            "base=Path.cwd(); assert not (base/'vendor').exists() and 'markdown' not in sys.modules\n"
            "assert Path(sys.modules['ironlib.json_structure'].__file__).resolve() == base/'ironlib/json_structure.py'\n"
            "assert Path(sys.modules['toon_format'].__file__).resolve() == base/'toon_format/__init__.py'\n"
            "assert 'hello' in pagelib.render_document('hello')\n"
            "assert 'hello' in pagelib.page_fragment([{'type': 'text', 'text': 'hello'}])\n")
    done = subprocess.run([sys.executable, '-I', '-S', '-c',
                           'import sys; sys.path.insert(0, ' + repr(str(tmp_path)) + ');' + code],
                          cwd=tmp_path, capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr


def test_copied_artifact_chrome_with_pswlib(tmp_path):
    """🙂 #711 Phase 3: chrome_html() of the copied complete runtime still draws ⚙️'s 🫧 row, byte for byte as in the checkout."""
    copy_runtime_sources(tmp_path)
    code = ('import pysaiyanweboo as u, sys\n'
            'from pswlib import chrome as chromelib\n'
            'sys.stdout.write(chromelib.chrome_html() + chromelib.chrome_html({"lang": "en"}))')
    done = subprocess.run([sys.executable, '-I', '-S', '-c',
                           'import sys; sys.path.insert(0, ' + repr(str(tmp_path)) + ');' + code],
                          cwd=tmp_path, capture_output=True, text=True, timeout=20)
    assert done.returncode == 0, done.stderr
    assert 'data-chrome-face' in done.stdout
    assert done.stdout == chromelib.chrome_html() + chromelib.chrome_html({"lang": "en"})


def test_one_module_and_no_old_name():
    """pysaiyanweboo.py is the only module: the forwarding file web_ui.py is gone and is not installed."""
    import tomllib
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))
    assert project['tool']['setuptools']['py-modules'] == ['pysaiyanweboo']


# ═══ 🤖 vendor automation ═════════════════════════════════════════════════════════════════════════════════
# Vendor lock CI workflow regression tests.

CI_WORKFLOW_NAME = ".github/workflows/ci.yml"
TEST_JOB = "tooling"
PIN = "main"  # 🔁 own sources follow main (2026-11-28)


def _lock_entries(root=ROOT):
    lock = json.loads((root / "vendor.lock.json").read_text(encoding="utf-8"))
    assert lock["schema"] == "vendor-lock/1"
    return lock["files"]


def _workflow():

    return yaml.load((ROOT / CI_WORKFLOW_NAME).read_text(encoding="utf-8"), Loader=yaml.BaseLoader)


def _copy_snapshot(root):
    snapshot = ["vendor.lock.json", *[e["destination"] for e in _lock_entries()]]
    for name in snapshot:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, path)


def test_vendor_lock_lists_expected_sources():
    expected = {
        ("myon-bioinformatics/myon-bioinformatics", "tools/py_launch.cjs", "vendor/py_launch.cjs"),
        ("myon-bioinformatics/myon-bioinformatics", "tools/fleet_check.py", "vendor/fleet_check.py"),
        ("myon-bioinformatics/myon-bioinformatics", "templates/agents/PySaiyanWeBoo.md", "AGENTS.md"),  # 📜 written for PSWB in the parent
        ("myon-bioinformatics/cli_args", "cli_args.py", "vendor/cli_args.py"),
        ("myon-bioinformatics/cli_args", "LICENSE", "vendor/cli_args-LICENSE"),
        ("myon-bioinformatics/gh_identity", "gh_identity.py", "vendor/gh_identity.py"),
        ("myon-bioinformatics/gh_identity", "LICENSE", "vendor/gh_identity-LICENSE"),
        ("myon-bioinformatics/MAKIMONO", "makimonolib/pyodide.py", "pswlib/makimono_pyodide.py"),   # 🐍 the Pyodide room (shipped in the wheel)
        ("myon-bioinformatics/MAKIMONO", "LICENSE", "vendor/MAKIMONO-LICENSE"),
        ("myon-bioinformatics/MAKIMONO", "makimonolib/curl_request.py", "vendor/makimono_curl.py"),   # 📋 the curl parser: test-only oracle for curl.js
        ("myon-bioinformatics/MAKIMONO", "tests/fixtures/curl_request_cases.toon", "tests/fixtures/curl_request_cases.toon"),   # 📋 its 47 golden cases
        ("myon-bioinformatics/CaChereCyCle", "cccc.py", "pswlib/cacherecycle.py"),
        ("myon-bioinformatics/BrowserTestKit", "btklib/rgba.py", "pswlib/rgba.py"),
        ("myon-bioinformatics/ascii_artist", "ascii_artist.py", "pswlib/ascii_artist.py"),   # 🖥️ terminal tables are ascii_artist's (shipped in the wheel; same LICENSE text as ours)
        ("myon-bioinformatics/BrowserTestKit", "fixtures/page_text/alpine-code-dom.json", "docs/evidence/alpine-code-dom.json"),
        ("myon-bioinformatics/BrowserTestKit", "fixtures/page_text/deno-doc-dom.json", "docs/evidence/deno-doc-dom.json"),
        ("myon-bioinformatics/BlueProbe", "blueprobe.py", "vendor/blueprobe.py"),  # test-only static DOM observation
        ("myon-bioinformatics/BlueProbe", "LICENSE", "vendor/BlueProbe-LICENSE"),
        ("myon-bioinformatics/Ironmate", "ironlib/html_structure.py", "vendor/ironlib/html_structure.py"),   # 🏷 HTML structure is Ironmate's (shipped in the wheel; same LICENSE text as ours)
        ("myon-bioinformatics/Ironmate", "ironlib/mathml.py", "vendor/ironlib/mathml.py"),         # ∑ MathML structure is Ironmate's (shipped in the wheel)
        ("myon-bioinformatics/Ironmate", "ironlib/json_structure.py", "vendor/ironlib/json_structure.py"),
        ("myon-bioinformatics/TaxOntOy", "taxolib/math-notation.toon", "vendor/ironlib/math-notation.toon"),   # 📖 the written forms ironlib.mathml reads
        ("myon-bioinformatics/TaxOntOy", "LICENSE", "vendor/taxontoy-LICENSE"),
        *(("toon-format/toon-python", f"src/toon_format/{name}", f"vendor/toon_format/{name}")   # 📜 the TOON codec json_structure finds beside pswlib
          for name in ("__init__.py", "_api.py", "_decoder.py", "_encoder.py", "_errors.py", "_text.py")),
        ("toon-format/toon-python", "LICENSE", "vendor/toon_format/LICENSE"),
        ("myon-bioinformatics/Ironmate", "ironlib/xml_structure.py", "vendor/ironlib/xml_structure.py"),  # 🧾 bounded XML parsing is Ironmate's (JUnit reader)
        ("myon-bioinformatics/Ironmate", "ironlib/page_ooxml.py", "vendor/ironlib/page_ooxml.py"),  # canonical OOXML writing
        ("myon-bioinformatics/Ironmate", "ironlib/svg_dsl.py", "vendor/ironlib/svg_dsl.py"),  # 🖨️ SVG raster profile is Ironmate's (#451)
    }
    actual = {(e["repository"], e["source"], e["destination"]) for e in _lock_entries()}
    assert actual == expected
    assert all(e["ref"] in (e["commit"], "main") for e in _lock_entries())


@pytest.mark.parametrize("destination,commit", [("vendor/py_launch.cjs", "de63762d8485e4d398a651715d34ebf4a04c23f2")])
def test_launchers_pin_the_accepted_parent_merge(destination, commit):
    entry = next(e for e in _lock_entries() if e["destination"] == destination)
    assert entry["repository"] == "myon-bioinformatics/myon-bioinformatics"
    assert entry["ref"] == "main"  # 🔁 follows main now; ``commit`` was the accepted merge it started from
    data = (ROOT / destination).read_bytes()
    assert hashlib.sha256(data).hexdigest() == entry["sha256"]
    assert hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() == entry["blob_sha"]


def test_one_locked_snapshot_and_one_product_suite_without_repository_writes():
    ci = _workflow()
    assert {"push", "pull_request"} <= set(ci["on"])
    assert "schedule" not in ci["on"]
    assert ci.get("permissions", {"contents": "read"}) == {"contents": "read"}
    jobs = ci["jobs"]
    locked, tooling = jobs["vendor-locked"], jobs[TEST_JOB]
    assert locked["needs"] == "changes"
    assert locked["if"] == tooling["if"] == "needs.changes.outputs.product_changed == 'true'"
    assert "strategy" not in locked and "strategy" not in tooling
    assert tooling["needs"] == "changes"  # ⏱ checks the checked-out vendor/ itself, no wait for the snapshot
    assert locked["permissions"] == tooling["permissions"] == {"contents": "read"}
    baseline, test = locked["steps"], tooling["steps"]
    recreate = [s for s in baseline if "vendor_sync.py recreate" in s.get("run", "")]
    assert len(recreate) == 1
    assert recreate[0]["run"] == "python -S .vendor-sync-tools/tools/vendor_sync.py recreate --manifest vendor.lock.json"
    assert not any(s.get("uses", "").startswith(("actions/download-artifact@", "actions/setup-node@")) for s in baseline)
    assert not any("pytest" in s.get("run", "") or "repository_metadata.py" in s.get("run", "") for s in baseline)
    assert not any("vendor_sync.py recreate" in s.get("run", "") for s in test)
    snapshot = next(s for s in baseline if s.get("name") == "Preserve verified vendor snapshot")
    assert snapshot["if"] == "always()"
    assert snapshot["with"]["name"] == "vendor-snapshot"
    assert snapshot["with"]["path"] == "build/vendor-evidence-locked"
    assert baseline.index(recreate[0]) < baseline.index(snapshot)
    assert not any(s.get("uses", "").startswith("actions/download-artifact@") for s in test)
    verify = next(i for i, s in enumerate(test) if s.get("name") == "Verify checked-out vendor files before pytest")
    # Count the product command, not tooling metadata such as --distribution pytest.
    tests = [i for i, s in enumerate(test)
             if re.search(r"(?m)(?:^\s*|\s--\s+)uv run --locked pytest(?:\s|$)", s.get("run", ""))]
    assert len(tests) == 1 and verify < tests[0]
    assert test[verify]["run"] == "python -S .vendor-sync-tools/tools/vendor_sync.py check --manifest vendor.lock.json"
    node = next(s for s in test if s.get("uses", "").startswith("actions/setup-node@"))
    assert node["with"]["node-version"] == "26.15.1"
    evidence = next(s for s in test if s.get("name") == "Preserve vendor lock used by this run")
    assert evidence["if"] == "always()" and evidence["with"]["name"] == "vendor-lock-py3.15"
    for upload in (snapshot, evidence):
        assert upload["with"]["if-no-files-found"] == "error"
        assert int(upload["with"]["retention-days"]) == 14
    for job in (locked, tooling):
        assert "continue-on-error" not in job
        pins = [s["with"]["ref"] for s in job["steps"]
                if s.get("with", {}).get("repository") == "myon-bioinformatics/myon-bioinformatics"]
        assert pins == [PIN]
        for step in job["steps"]:
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] == "false"
            assert "continue-on-error" not in step
            assert not any(x in step.get("run", "") for x in (
                "|| true", "|| :", "set +e", "git push", "git commit", "gh pr",
                "vendor_sync.py promote", "vendor_sync.py update", "sync_vendor_provenance"))
    text = (ROOT / CI_WORKFLOW_NAME).read_text(encoding="utf-8")
    assert not any(x in text for x in ("secrets.", "VENDOR_UPDATE_TOKEN", "VENDOR_UPDATES_ENABLED", "GH_TOKEN"))
    assert "vendor-mode" not in text
    assert "provenance.json" not in text
    assert "resolve-vendor" not in jobs


@pytest.mark.parametrize("job_name", ["tooling", "vendor-locked"])
def test_pinned_parent_staging_command_and_real_payload(tmp_path, job_name):
    """Execute the workflow staging command against real lock bytes."""
    parent_tool = ROOT / ".vendor-sync-tools/tools/vendor_stage.py"
    if not parent_tool.is_file():
        pytest.skip("pinned parent checkout is supplied by CI (ci.yml)")
    _copy_snapshot(tmp_path)
    steps = _workflow()["jobs"][job_name]["steps"]
    staging = next(step for step in steps if step.get("name") == "Stage canonical vendor evidence")
    assert staging["if"] == "always()"
    command = staging["run"].replace(
        ".vendor-sync-tools/tools/vendor_stage.py", shlex.quote(str(parent_tool))
    ).replace("python -S ", shlex.quote(sys.executable) + " -S ")
    syntax = subprocess.run(["bash", "-n"], input=command, text=True, capture_output=True)
    assert syntax.returncode == 0, syntax.stderr
    result = subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", command],
        cwd=tmp_path,
        env=os.environ,
        text=True,
        capture_output=True,
    )
    assert result.returncode == 0, result.stderr
    output = Path(json.loads(result.stdout)["output"])
    evidence = json.loads((output / "vendor-evidence.json").read_text(encoding="utf-8"))
    lock_members = {"vendor.lock.json", *[entry["destination"] for entry in _lock_entries(tmp_path)]}
    assert set(evidence["locked"]) == lock_members and "candidate" not in evidence
    assert evidence["runtime"] == []
    members = lock_members
    assert set(evidence["sha256"]) == members
    assert {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()} == members | {
        "vendor-evidence.json"
    }
    for member in members:
        data = (output / member).read_bytes()
        assert data == (tmp_path / member).read_bytes()
        assert hashlib.sha256(data).hexdigest() == evidence["sha256"][member]


# ═══ 🔒 vendor lock ═══════════════════════════════════════════════════════════════════════════════════════

def test_vendor_lock_matches_checked_in_bytes() -> None:
    lock = json.loads((ROOT / "vendor.lock.json").read_text(encoding="utf-8"))
    assert lock["schema"] == "vendor-lock/1"
    for entry in lock["files"]:
        assert re.fullmatch(r"[0-9a-f]{40}", entry["commit"]) and entry["ref"] in (entry["commit"], "main"), entry["destination"]  # 🔁 own rows follow main
        data = (ROOT / entry["destination"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        assert blob == entry["blob_sha"], entry["destination"]
        assert hashlib.sha256(data).hexdigest() == entry["sha256"], entry["destination"]


def test_every_vendor_locked_destination_is_text_pinned() -> None:
    # 🪟 A Windows checkout must not CRLF-rewrite a digest-pinned vendor copy:
    # every vendor.lock.json destination is covered by a `-text` rule, the
    # eight outside vendor/ included.
    import fnmatch
    rules = [line.split() for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
             if line.strip() and not line.startswith("#")]
    patterns = [pattern for pattern, *attrs in rules if "-text" in attrs]
    destinations = [entry["destination"] for entry in _lock_entries()]
    uncovered = [path for path in destinations
                 if not any(fnmatch.fnmatch(path, pattern) or fnmatch.fnmatch(path, pattern.removesuffix("/**") + "/*")
                            for pattern in patterns)]
    assert uncovered == [], uncovered


@pytest.mark.parametrize("name", ["EmbeddedModulesTests", "StaticContractTest", "CatalogTests"])
def test_documented_stdlib_unittest_recipes_still_run(name):
    # README, TOOLING.md and docs/catalog-pages.md run these classes with `python -S -m unittest` (no pytest installed).
    done = subprocess.run([sys.executable, "-S", "-m", "unittest", "discover", "-s", "tests", "-p", "test_pages.py", "-k", name],
                          cwd=ROOT, capture_output=True, text=True, timeout=120)
    ran = re.search(r"^Ran (\d+) tests?", done.stderr, re.M)
    assert done.returncode == 0 and ran and int(ran.group(1)) > 0, done.stderr[-2000:]


def test_the_guide_door_lists_the_oss_its_repository_pins(tmp_path, monkeypatch):
    """📜 repository_oss: each repository vendor.lock.json pins (the guide's own left out), then the direct npm packages
    package-lock.json locks, each a row of its name and where it is developed (an npm package's repository on any git host, else
    its homepage, as its package.json says; one that says neither is left out), once per source; guide_site puts them in the
    side's 🚪 after the page's own links. No locks: no rows."""
    assert guidelib.repository_oss(tmp_path) == []
    def pin(repo, source, destination, commit="a" * 40):
        return {"repository": repo, "ref": "main", "commit": commit, "source": source, "destination": destination}

    (tmp_path / "vendor.lock.json").write_text(json.dumps({"schema": "vendor-lock/1", "files": [
        pin("o/xprobe", "xprobe.py", "vendor/xprobe.py"), pin("o/xprobe", "LICENSE", "vendor/xprobe-LICENSE"),
        pin("o/xprobe", "xprobe.py", "vendor/xprobe-next.py", "b" * 40), pin("o/Seq", "LICENSE", "vendor/gpl-LICENSE"),
        pin("o/Self", "x.py", "vendor/x.py")]}), encoding="utf-8")
    (tmp_path / "package-lock.json").write_text(json.dumps({"packages": {
        "": {"devDependencies": {"marked": "^1", "@scope/tool": "^2", "lab": "^1", "home": "^1", "lost": "^1"},
             "dependencies": {"exceljs": "^4"}},
        "node_modules/marked": {"version": "1.2.3"}, "node_modules/exceljs": {"version": "4.4.0"},
        "node_modules/@scope/tool": {"version": "2.0.0"}, "node_modules/inner": {"version": "9.9.9"},
        **{f"node_modules/{name}": {"version": "1.0.0"} for name in ("lab", "home", "lost")}}}), encoding="utf-8")
    for name, said in (("marked", {"repository": {"type": "git", "url": "git+https://github.com/markedjs/marked.git"}}),
                       ("exceljs", {"repository": "git+ssh://git@github.com/exceljs/exceljs.git"}),
                       ("@scope/tool", {"repository": "github:acme/tool"}), ("lab", {"repository": "gitlab:team/lab-kit"}),
                       ("home", {"homepage": "https://home.example/#readme"}), ("lost", {})):
        (tmp_path / "node_modules" / name).mkdir(parents=True)
        (tmp_path / "node_modules" / name / "package.json").write_text(json.dumps(said), encoding="utf-8")

    def offline(*args, **kwargs):                                      # 🔌 "lost" names nothing, and the registry is out of reach
        raise OSError("offline")
    monkeypatch.setattr(pysaiyanweboo.urllib.request, "urlopen", offline)
    rows = guidelib.repository_oss(tmp_path, "o/Self")
    assert rows == [{"label": "📜 xprobe", "href": "https://github.com/o/xprobe"},      # 📜 two pinned commits: one repository
                    {"label": "📜 Seq", "href": "https://github.com/o/Seq"},
                    {"label": "📜 tool", "href": "https://github.com/acme/tool"},
                    {"label": "📜 exceljs", "href": "https://github.com/exceljs/exceljs"},
                    {"label": "📜 home", "href": "https://home.example"},                  # 🏠 no repository: its homepage
                    {"label": "📜 lab-kit", "href": "https://gitlab.com/team/lab-kit"},   # 🦊 any git host
                    {"label": "📜 marked", "href": "https://github.com/markedjs/marked"}]   # 🔍 "lost" says nothing: left out
    (tmp_path / "page.json").write_text(json.dumps({"schema": "pswb-page/1", "title": "🧪 Demo", "blocks": [{"type": "text", "text": "x"}]}), encoding="utf-8")
    guidelib.guide_site(tmp_path / "page.json", tmp_path / "site", repository="o/Self", root=tmp_path, features=["-"])
    page = (tmp_path / "site/index.html").read_text(encoding="utf-8")
    side = page[page.index('<div class="ui-world-side">'):]
    assert '<a href="https://github.com/o/Seq">📜 Seq</a>' in side and "📜 marked" in side and "github.com/o/Self" not in side


def test_guide_site_builds_the_guide_as_the_pages_workflow_does(tmp_path):
    """📘 guide_site / --page FILE --site DIR: index.html and guide.page.json under DIR, decided as CI decides — the repository's own
    module for 🧩 (feature_modules: <name>.py, else the initials), 🤖 steps marked run: true run, 📲 icons when the icon is there
    (a laptop without it still builds), and the way back first."""
    import subprocess
    import sys
    repo, site = tmp_path / "Search-Tool", tmp_path / "site"
    repo.mkdir()
    (repo / "st.py").write_text('"""Demo."""\n\ndef find(text: str) -> str:\n    """Find it."""\n    return text\n', encoding="utf-8")
    spec = {"schema": "pswb-page/1", "title": "🧪 Demo 利用ガイド", "icon": "./icon.png",
            "blocks": [{"type": "runbook", "books": [{"label": "📗", "runbook": {"key": "k/b", "steps": [{"id": "a", "title": "echo", "command": "echo found-it", "run": True}]}}]}]}
    (repo / "page.json").write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    assert guidelib.feature_modules("Search-Tool", repo) == [repo / "st.py"] and guidelib.feature_modules("x", repo) == []
    written = guidelib.guide_site(repo / "page.json", site, repository="me/Search-Tool", root=repo)
    page = (site / "index.html").read_text(encoding="utf-8")
    assert sorted(p.name for p in written) == ["guide.page.json", "index.html"] and "found-it" in page and "find" in page
    assert "data-ui-back" in page and json.loads((repo / "page.json").read_text(encoding="utf-8")) == spec   # 📘 keep the authored source
    (site / "icon.png").write_bytes(studio.studio_png_encode(1, 1, b"\xff\x00\x00\xff"))
    names = sorted(p.name for p in guidelib.guide_site(repo / "page.json", site, features=["-"], root=repo))
    assert names == ["guide.page.json", "icon-180.png", "icon-192.png", "icon-512.png", "index.html", "manifest.webmanifest"]
    assert "home" in json.loads((site / "guide.page.json").read_text(encoding="utf-8"))
    assert ">find<" not in (site / "index.html").read_text(encoding="utf-8")                    # 🧩 "-": no module read
    out = subprocess.run([sys.executable, str(Path(pysaiyanweboo.__file__)), "--page", str(repo / "page.json"), "--site", str(tmp_path / "cli")],
                         cwd=repo, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and (tmp_path / "cli" / "index.html").is_file(), out.stderr
    hosted = tmp_path / "hosted"
    out = subprocess.run([sys.executable, str(Path(pysaiyanweboo.__file__)), "--page", str(repo / "page.json"),
                          "--site", str(hosted), "--hosted-modules"], cwd=repo, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    hosted_page = (hosted / "index.html").read_text(encoding="utf-8")
    for name in ("ui.js", "records.js"):
        assert f'from "./vendor/pswb/js/{name}"' in hosted_page
        assert (hosted / "vendor/pswb/js" / name).read_text(encoding="utf-8") == sourceslib.js_source(name)
    import pytest
    with pytest.raises(ValueError, match="not both"):
        guidelib.guide_site(repo / "page.json", site, features=["st.py"], features_config=repo / "page.json")


@pytest.mark.parametrize("icon", [None, "missing", "present"])
def test_published_guide_spec_keeps_build_results_for_a_later_overlay(tmp_path, monkeypatch, icon):
    """The final artifact's spec reproduces its guide and model without another build or runbook execution."""
    source, site = tmp_path / "source.json", tmp_path / "site"
    module = tmp_path / "widget.py"
    module.write_text('def probe():\n    """Probe the widget."""\n    return True\n', encoding="utf-8")
    workflow = tmp_path / ".github/workflows/ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.touch()
    spec = {"schema": "pswb-page/1", "title": "Widget guide", "blocks": [
        {"type": "tabs", "id": "guide", "tabs": [
            {"label": "Notes", "blocks": [{"type": "text", "text": "Notes"}]},
            {"label": "🧩 機能一覧", "blocks": [
                {"type": "section", "title": title, "blocks": [{"type": "text", "text": "A step"}]}
                for title in ("▶️ 実行", "📥 取得")]}]},
        {"type": "runbook", "id": "observed", "books": [{"label": "Check", "runbook": {"key": "widget/check", "steps": [
            {"id": "once", "title": "Observe once", "command": "printf x >> executions.txt; printf observed-once", "run": True}]}}]}]}
    if icon is not None:
        spec["icon"] = "./icon.png"
    if icon == "present":
        site.mkdir()
        (site / "icon.png").write_bytes(studio.studio_png_encode(1, 1, b"\xff\x00\x00\xff"))
    original = json.dumps(spec, ensure_ascii=False)
    source.write_text(original, encoding="utf-8")
    guidelib.guide_site(source, site, repository="example/widget", root=tmp_path, features=[module])

    published = json.loads((site / "guide.page.json").read_text(encoding="utf-8"))
    tabs = published["blocks"][0]["tabs"]
    assert [tab["label"] for tab in tabs] == ["🧩 機能一覧", "🔬 検証ガイド", "🎞 GIF デモ", "Notes"]
    assert [block["title"] for block in tabs[0]["blocks"]][:2] == ["📥 取得", "▶️ 実行"]
    assert "probe" in json.dumps(tabs[0]) and "widget.py" in json.dumps(tabs[0])
    ran = published["blocks"][1]["books"][0]["runbook"]["steps"][0]["ran"]
    assert ran["exit"] == 0 and ran["output"] == "observed-once"
    assert ("home" in published) == (icon == "present")
    assert source.read_text(encoding="utf-8") == original

    def no_run(*args, **kwargs):
        pytest.fail("a final-artifact overlay must reuse the recorded runbook results")

    monkeypatch.setattr(runbooklib, "run_steps", no_run)
    model = guidelib.guide_model(published, "example/widget")
    assert "widget.py" in model and "observed-once" in model
    rebuilt = pagelib.add_back_nav(pagelib.page_document(published), "example/widget", chrome=True)
    assert rebuilt == (site / "index.html").read_text(encoding="utf-8")
    assert (tmp_path / "executions.txt").read_text() == "x"


def test_guide_inputs_read_the_pages_workflow_and_guide_site_places_the_assets(tmp_path):
    """📘 guide_inputs: the guide_* words of the job that calls reusable-pages-static.yml (page, assets, features, features_config, dir),
    so guide_site(site, **guide_inputs()) builds what CI builds; assets are copied in first (a folder whole), dir puts it one down."""
    (tmp_path / ".github/workflows").mkdir(parents=True)
    (tmp_path / ".github/workflows/ci.yml").write_text("on: push\njobs: {}\n", encoding="utf-8")
    (tmp_path / ".github/workflows/pages.yml").write_text(
        "jobs:\n  pages:\n    uses: myon-bioinformatics/myon-bioinformatics/.github/workflows/reusable-pages-static.yml@main\n    with:\n"
        "      artifact_path: _site\n      guide_page: docs/guide.page.json\n"
        "      guide_assets: docs/evidence/browser.gif=demos/browser.gif docs/shots=shots   # 🎞 the GIF tab\n"
        "      guide_features: \"-\"\n      guide_dir: guide\n      guide_hosted_modules: true\n", encoding="utf-8")
    assert guidelib.guide_inputs(tmp_path) == {"page": tmp_path / "docs/guide.page.json", "assets": ["docs/evidence/browser.gif=demos/browser.gif", "docs/shots=shots"],
                                                    "features": ["-"], "dir": "guide", "hosted_modules": True}
    assert guidelib.guide_inputs(tmp_path / "nowhere") == {}
    folded = tmp_path / "folded"
    (folded / ".github/workflows").mkdir(parents=True)
    (folded / ".github/workflows/pages.yml").write_text(
        "jobs:\n  pages:\n    uses: o/r/.github/workflows/reusable-pages-static.yml@main\n    with:\n      guide_page: docs/guide.page.json\n"
        "      guide_assets: >-\n        docs/demos=demos\n        favicon.ico=favicon.ico\n      guide_brand: X\n", encoding="utf-8")
    assert guidelib.guide_inputs(folded)["assets"] == ["docs/demos=demos", "favicon.ico=favicon.ico"]   # FFSS's >- list
    assert guidelib.guide_inputs(folded)["brand"] == "X"
    (tmp_path / "docs/evidence").mkdir(parents=True)
    (tmp_path / "docs/shots").mkdir()
    (tmp_path / "docs/evidence/browser.gif").write_bytes(b"GIF89a")
    (tmp_path / "docs/shots/a.png").write_bytes(b"png")
    (tmp_path / "docs/guide.page.json").write_text(json.dumps({"schema": "pswb-page/1", "title": "W",
                                                                "blocks": [{"type": "image", "src": "./demos/browser.gif", "alt": "demo"}]}), encoding="utf-8")
    written = guidelib.guide_site(site=tmp_path / "site", root=tmp_path, **guidelib.guide_inputs(tmp_path))
    assert (tmp_path / "site/guide/demos/browser.gif").read_bytes() == b"GIF89a" and (tmp_path / "site/guide/shots/a.png").is_file()
    assert tmp_path / "site/guide/index.html" in written
    store = tmp_path / "cccc/cacherecycle.py"                       # ♻️ guide_brand: CaChereCyCle's sync, as the workflow runs it
    store.parent.mkdir()
    store.write_text("import sys, pathlib\nargs = sys.argv[2:]\ncache = pathlib.Path(args[args.index('--cache') + 1])\n"
                     "for pair in args[:args.index('--cache')]:\n    (cache / pair.split('=')[0]).write_text(pair)\n"
                     "(cache / '.cacherecycle.json').write_text('{}')\n", encoding="utf-8")
    guidelib.guide_site(tmp_path / "docs/guide.page.json", tmp_path / "branded", root=tmp_path, brand="X", cacherecycle=store)
    assert (tmp_path / "branded/favicon.png").read_text() == "favicon.png=X.favicon" and (tmp_path / "branded/icon-512.png").is_file()
    assert not (tmp_path / "branded/.cacherecycle.json").exists()
    # Unspecified source resolves exactly one declared entry from the staged provider.
    provider = tmp_path / ".cacherecycle"
    provider.mkdir()
    for module in ("cacherecycle", "cccc"):
        (provider / "pyproject.toml").write_text(
            f'[project.scripts]\ncacherecycle = "{module}:main"\n', encoding="utf-8")
        canonical = provider / f"{module}.py"
        canonical.write_bytes(store.read_bytes())
        destination = tmp_path / f"brand-{module}"
        guidelib._brand_icons("X", destination, None, tmp_path, None)
        assert (destination / "favicon.png").read_text() == "favicon.png=X.favicon"
        assert (destination / "icon-512.png").is_file()
        assert not (destination / ".cacherecycle.json").exists()
        canonical.unlink()
    import pytest
    with pytest.raises(FileNotFoundError):
        guidelib._brand_icons("X", tmp_path / "missing-brand", None, tmp_path, None)
    for bad in ({"assets": ["nodest"]}, {"dir": "../out"}):
        with pytest.raises(ValueError):
            guidelib.guide_site(tmp_path / "docs/guide.page.json", tmp_path / "site", root=tmp_path, **bad)


def test_guide_site_fills_missing_tabs_from_published_assets_and_ci(tmp_path):
    source = tmp_path / "guide.json"
    source.write_text(json.dumps({"schema": "pswb-page/1", "title": "Guide", "blocks": [
        {"type": "tabs", "id": "guide", "tabs": [
            {"label": name, "blocks": [{"type": "text", "text": name}]}
            for name in ("Notes", "🧩 機能一覧")]}]}), encoding="utf-8")
    workflow = tmp_path / ".github/workflows/ci.yml"
    workflow.parent.mkdir(parents=True)
    workflow.touch()
    (tmp_path / "demo.gif").touch()
    site = tmp_path / "site"
    guidelib.guide_site(source, site, repository="example/Aoi", root=tmp_path,
                             assets=["demo.gif=demos/browser.gif"])
    page = (site / "index.html").read_text(encoding="utf-8")
    labels = re.findall(r'<label class="ui-tab"[^>]*>(.*?)</label>', page)
    assert labels == ["🧩 機能一覧", "🔬 検証ガイド", "🎞 GIF デモ", "Notes"]
    assert 'href="https://github.com/example/Aoi/actions/workflows/ci.yml"' in page
    # 🎞 every guide has the tab: words that wait for the GIF when there is none, and the GIF in their place once it is there
    wait = "🎞 まだ GIF はありません。ブラウザテストや実行の様子を GIF にしたら、ここに並びます。"
    (tmp_path / "demo.gif").unlink()
    guidelib.guide_site(source, tmp_path / "bare", repository="example/Aoi", root=tmp_path)
    assert wait in (tmp_path / "bare/index.html").read_text(encoding="utf-8")
    spec = json.loads(source.read_text(encoding="utf-8"))
    assert '<p class="ui-muted">' + wait in (tmp_path / "bare/index.html").read_text(encoding="utf-8")   # 🎞 quiet, as the specs wrote it
    spec["blocks"][0]["tabs"].append({"label": "🎞 GIF デモ", "blocks": [{"type": "text", "text": wait, "muted": True}]})
    source.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "demo.gif").touch()
    guidelib.guide_site(source, tmp_path / "now", repository="example/Aoi", root=tmp_path, assets=["demo.gif=demos/browser.gif"])
    now = (tmp_path / "now/index.html").read_text(encoding="utf-8")
    assert 'src="./demos/browser.gif"' in now and wait not in now
    spec["blocks"][0]["tabs"][-1]["blocks"] = [{"type": "text", "text": "🎞 動く様子はポートフォリオにあります。"}]
    source.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    guidelib.guide_site(source, tmp_path / "own", repository="example/Aoi", root=tmp_path, assets=["demo.gif=demos/browser.gif"])
    own = (tmp_path / "own/index.html").read_text(encoding="utf-8")
    assert "ポートフォリオにあります" in own and 'src="./demos/browser.gif"' not in own   # the repository's own words stay


def test_ui_hint_is_interest_first_with_a_click_path():
    css = sourceslib.css_source("components.css")
    # interestfor (Chrome/Edge 149+) opens on hover/focus; popovertarget=show is the click/tap path elsewhere.
    assert ".ui-hint-open{interest-delay-start:.3s;interest-delay-end:.1s}" in css
    assert "@supports(position-area:block-end){.ui-hint{inset:auto;" in css  # anchor placement only where known
    assert css.count("interest-delay") == 2 and css.count(".ui-hint") == 3


def test_project_artwork_provenance_lives_once_in_readme():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert not (ROOT / "docs/brand/README.md").exists()
    assert readme.count("## Project artwork") == 1
    assert "docs/brand/manifest.toon" in readme
    for claim in ("cropped directly from the user-supplied project artwork sheet (2026-10-23)",
                  "not a redrawn or AI-generated replacement",
                  "Generic library-generated consumer documents remain unbranded",
                  "preserved without cropping or modification",
                  "Project names and descriptions inside the sheet are illustrative artwork"):
        assert claim in readme


def test_lightweight_js_evaluation_notes_share_one_document():
    doc = ROOT / "docs/lightweight-js.md"
    text = doc.read_text(encoding="utf-8")
    for retired in ("lightweight-js-candidates.md", "deno-tooling-candidate.md"):
        assert not doc.with_name(retired).exists()
        assert f"]({retired})" not in text
    for heading in ("Lightweight JS candidates and documentation tips",
                    "Deno: optional tooling and documentation evidence"):
        assert text.count(f"## {heading}\n") == 1
        anchor = re.sub(r"[^\w\s-]", "", heading.lower()).replace(" ", "-")
        assert f"](#{anchor})" in text
    for receipt in ("### Alpine reader follow-up (2026-10-09)",
                    "### Deno reader follow-up (2026-10-09)"):
        assert text.count(receipt) == 1
    assert text.count("2d4da483c30907bd7a392b009b73366421ee0c8d") == 2
    # Keep both historical source-DOM fixtures with their independent identities.
    for source in ("alpine-code-dom.json", "deno-doc-dom.json"):
        assert (doc.parent / "evidence" / source).is_file()
