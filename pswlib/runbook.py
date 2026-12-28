"""Runbooks: validating steps, drawing a runbook, and running the steps marked to run, split out of pysaiyanweboo.py (#710).

``steps_validate`` checks a runbook's steps, ``runbook_html`` draws it, and ``run_steps`` runs the steps marked
``run``. ``pysaiyanweboo`` does not re-export these names: callers import them from ``pswlib.runbook``.
Helpers that still live in ``pysaiyanweboo`` are bound into this module's globals on the first call, so this module
can be imported while ``pysaiyanweboo`` is still loading.
"""
from __future__ import annotations

import functools
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from html import escape
from typing import Any, Sequence

_ENTRY_NAMES = (
    "STEP_LABELS", "STEP_STATUSES", "_PAGE_WORDS", "_SLUG40", "_draft_key", "_spec_text", "badge",
    "code_block", "details", "draft_input", "draft_select", "draft_textarea", "filter_input", "notice",
    "platform_name", "records_board", "records_io", "status_filter",
)
_bound = False


def _bind_entry() -> None:
    """Copy the helpers that still live in ``pysaiyanweboo`` into this module's globals, once it has finished loading."""
    global _bound
    if _bound:
        return
    entry = sys.modules.get("pysaiyanweboo")
    if entry is None or not hasattr(entry, "platform_name"):
        import pysaiyanweboo as entry  # noqa: F811
    from pswlib import forms as formslib  # 📝 #710: form controls and small parts live in pswlib/forms.py
    from pswlib import shared as sharedlib  # #710: shared helpers live in pswlib/shared.py
    from pswlib import sources as sourceslib  # #710: browser modules and stylesheets live in pswlib/sources.py
    from pswlib import parts as partslib  # #710: page parts live in pswlib/parts.py
    from pswlib import components as componentslib  # 🧩 #710: components live in pswlib/components.py
    from pswlib import object_part_colors as objectpartslib  # 🎨 #710: object part colors live in pswlib/object_part_colors.py
    from pswlib import site as sitelib  # 🏠 #710: examples and the front page live in pswlib/site.py
    sources = {name: (formslib if hasattr(formslib, name) else sharedlib if hasattr(sharedlib, name) else sourceslib if hasattr(sourceslib, name) else partslib if hasattr(partslib, name) else componentslib if hasattr(componentslib, name) else objectpartslib if hasattr(objectpartslib, name) else sitelib if hasattr(sitelib, name) else entry) for name in _ENTRY_NAMES}
    missing = [name for name, src in sources.items() if not hasattr(src, name)]
    if missing:
        raise ImportError(f"pysaiyanweboo is missing {missing}")
    globals().update({name: getattr(src, name) for name, src in sources.items()})
    _bound = True


def _from_entry(fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        _bind_entry()
        return fn(*args, **kwargs)
    return wrapper


_STEP_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")  # same pattern as pysaiyanweboo._SLUG40


@_from_entry
def _step_text(value: Any, name: str, limit: int = 1000, required: bool = False) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str) or (required and not value.strip()) or len(value) > limit:
        raise ValueError(f"{name} is text of up to {limit} characters" + (" (required)" if required else ""))
    return value


@_from_entry
def _step_ran(value: Any) -> dict[str, Any]:
    """🤖 What ``run_steps`` recorded for a step: ``exit`` (an int, or ``"timeout"``), ``output`` (its tail), ``seconds``, ``at`` (a UTC date),
    ``commit`` and ``where`` (system and Python)."""
    if not isinstance(value, dict) or set(value) - {"exit", "output", "seconds", "at", "commit", "where", "stdout_matches"}:
        raise ValueError("ran is {exit, output, seconds, at, commit, where, stdout_matches}")
    match = value.get("stdout_matches")
    if "stdout_matches" in value and type(match) is not bool:
        raise ValueError("ran.stdout_matches is true or false")
    code = value.get("exit")
    if not (type(code) is int or code == "timeout"):
        raise ValueError("ran.exit is an exit code or timeout")
    seconds = value.get("seconds", 0)
    if type(seconds) not in (int, float) or not 0 <= seconds < 86400:
        raise ValueError("ran.seconds is a duration")
    return {"exit": code, "output": _step_text(value.get("output", ""), "ran output", 8000), "seconds": round(float(seconds), 1),
            **{k: _step_text(value.get(k, ""), f"ran {k}", 80) for k in ("at", "commit", "where")},
            **({"stdout_matches": match} if match is not None else {})}


@_from_entry
def steps_validate(spec: Any) -> dict[str, Any]:
    """Checked copy of a runbook: ``key`` (the drafts' prefix, such as ``olnm/uvfile``), ``steps`` (1..32 of ``id``, ``title``, ``command`` and
    optional ``expect``, ``needs`` and ``trouble: {seen, check, fix}``), optional ``statuses`` (``[[token, label], ...]`` over
    todo/doing/pass/hold/block, the first is the start), ``source`` (the version the records belong to), ``record`` (default true: a state, a date,
    the actual output and a note per step), ``toolbar`` (default true: search, state filter, JSON save/load) and ``labels`` (STEP_LABELS keys).
    ``expect_stdout_contains`` optionally checks for a literal fragment in stdout.
    🤖 A step with ``run: true`` is one ``run_steps`` executes (in CI); it then carries ``ran`` (see ``_step_ran``)."""
    if not isinstance(spec, dict) or set(spec) - {"key", "steps", "statuses", "source", "record", "toolbar", "labels"}:
        raise ValueError("a runbook is {key, steps, statuses, source, record, toolbar, labels}")
    key = _draft_key(spec.get("key", ""))
    statuses = [tuple(pair) for pair in spec.get("statuses", STEP_STATUSES)]
    tokens = [t for t, _ in statuses] if all(len(pair) == 2 for pair in statuses) else []
    if not 2 <= len(statuses) <= len(STEP_STATUSES) or len(set(tokens)) != len(statuses) or set(tokens) - {t for t, _ in STEP_STATUSES} \
            or any(not isinstance(label, str) or not label or len(label) > 40 for _, label in statuses):
        raise ValueError("statuses are 2..5 [token, label] pairs over todo, doing, pass, hold and block")
    flags = {name: spec.get(name, True) for name in ("record", "toolbar")}
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("record and toolbar are true or false")
    labels = spec.get("labels", {})
    if not isinstance(labels, dict) or set(labels) - set(STEP_LABELS) or any(not isinstance(v, str) or len(v) > 120 for v in labels.values()):
        raise ValueError("labels override STEP_LABELS keys with text")
    steps_in = spec.get("steps")
    if not isinstance(steps_in, list) or not 1 <= len(steps_in) <= 32:
        raise ValueError("a runbook has 1..32 steps")
    steps, seen = [], set()
    for step in steps_in:
        if not isinstance(step, dict) or set(step) - {"id", "title", "command", "expect", "needs", "trouble", "run", "ran", "expect_stdout_contains"}:
            raise ValueError("a step is {id, title, command, expect, needs, trouble, run, ran, expect_stdout_contains}")
        if type(step.get("run", False)) is not bool:
            raise ValueError("run is true or false")
        expected = step.get("expect_stdout_contains")
        if "expect_stdout_contains" in step:
            expected = _step_text(expected, "expect_stdout_contains", required=True)
        sid = step.get("id")
        if not isinstance(sid, str) or not _STEP_ID.fullmatch(sid) or sid in seen:
            raise ValueError("a step id is a distinct lowercase token")
        if sid in ("search", "state", "list"):   # the toolbar's ids are steps-<key>-search / -state / -list
            raise ValueError(f"step id {sid!r} is the toolbar's; name the step otherwise")
        seen.add(sid)
        trouble = step.get("trouble", {})
        if not isinstance(trouble, dict) or set(trouble) - {"seen", "check", "fix"}:
            raise ValueError("trouble is {seen, check, fix}")
        steps.append({"id": sid, "title": _step_text(step.get("title"), "title", 120, True), "command": _step_text(step.get("command"), "command", 4000, True),
                      "expect": _step_text(step.get("expect"), "expect"), "needs": _step_text(step.get("needs"), "needs"),
                      "trouble": {k: _step_text(trouble.get(k), k) for k in ("seen", "check", "fix") if trouble.get(k)},
                      "run": step.get("run", False), "ran": _step_ran(step["ran"]) if step.get("ran") is not None else None,
                      **({"expect_stdout_contains": expected} if expected is not None else {})})
    source = spec.get("source")
    if source is not None and (not isinstance(source, str) or not re.fullmatch(r"[A-Za-z0-9_.:/+-]{1,80}", source)):
        raise ValueError("source is a commit or version of up to 80 plain characters")
    return {"key": key, "steps": steps, "statuses": statuses, "source": source, **flags, "labels": {**STEP_LABELS, **labels}}


@_from_entry
def _step_outcome(step: dict[str, Any]) -> str:
    ran = step["ran"]
    if ran is None:
        return "missing" if step["run"] else "manual"
    if ran["exit"] != 0 or ran.get("stdout_matches") is False:
        return "fail"
    if "expect_stdout_contains" in step and "stdout_matches" not in ran:
        return "missing"
    return "pass"


@_from_entry
def _run_stamp(ran: dict[str, Any]) -> str:
    return " · ".join(value for value in (ran["at"], ran["commit"], ran["where"]) if value)


@_from_entry
def _ran_html(step: dict[str, Any], text: dict[str, str], *, report: bool = False, shared_stamp: bool = False) -> str:
    """A recorded result is independent of the visitor's local verification status."""
    ran = step["ran"]
    if ran is None:
        return f'<p class="ui-badges"><span class="ui-tag">{escape(text["run"])}</span></p>' if step["run"] else ""
    outcome = _step_outcome(step)
    icon = {"pass": "✅", "fail": "❌", "missing": "—"}[outcome]
    code = "⏱ timeout" if ran["exit"] == "timeout" else f'exit {ran["exit"]}'
    match = ran.get("stdout_matches")
    status = {True: "result-match", False: "result-mismatch"}.get(match)
    if outcome == "missing":
        status = "result-missing"
    check = f' · <span>{_PAGE_WORDS[status][0]}</span>' if status else ""
    stamp = "" if shared_stamp else _run_stamp(ran)
    title = step["title"] if report else text["ran"]
    output = (f'<pre class="ui-output">{escape(ran["output"])}</pre>' if ran["output"]
              else f'<p class="ui-muted">{_PAGE_WORDS["result-empty"][0]}</p>')
    return (f'<details class="ui-ran" open data-ran="{outcome}"><summary><b>{escape(title)}</b> '
            f'<span class="ui-tag ui-{outcome}">{icon} {code}{check}</span> · {ran["seconds"]:g} s'
            f'{" · " + escape(stamp) if stamp else ""}</summary>{output}</details>')


@_from_entry
def _runbook_results(books: list[tuple[str, dict[str, Any]]]) -> str:
    """Keep all methods visible together, including failures outside the selected local method."""
    counts = dict.fromkeys(("pass", "fail", "missing", "manual"), 0)
    stamps = {_run_stamp(step["ran"]) for _, book in books for step in book["steps"] if step["ran"]}
    common = next(iter(stamps)) if len(stamps) == 1 else ""
    groups = [f'<p class="ui-muted">{escape(common)}</p>'] if common else []
    for label, book in books:
        rows = []
        for step in book["steps"]:
            outcome = _step_outcome(step)
            counts[outcome] += 1
            if step["ran"] is not None:
                rows.append(_ran_html(step, book["labels"], report=True, shared_stamp=bool(common)))
            elif outcome == "missing":
                rows.append(f'<p data-ran="missing">{escape(step["title"])} · {badge(_PAGE_WORDS["result-missing"][0])}</p>')
        if rows:
            groups.append(f'<h3>{escape(label)}</h3>' + "".join(rows))
    summary = " ".join(f'<span class="ui-tag{" ui-" + state if count else ""}"><span>{_PAGE_WORDS["result-" + state][0]}</span> <b>{count}</b></span>'
                      for state, count in counts.items() if count or state in ("pass", "fail"))
    return f'<section class="ui-results"><p class="ui-badges">{summary}</p>{"".join(groups)}</section>'


@_from_entry
def steps_html(spec: Any) -> str:
    """A runbook as a records board: one card per step with its command (copy button), what to expect, what it needs and what to check when it
    fails (``<details>``), and a record kept in this browser (state, date, actual output, note: drafts under ``key:id:field``). The toolbar
    searches the cards, filters them by state and saves or loads the records as JSON; with ``source`` a file from another version comes back
    with its states reset. Everything is escaped; ui.js (``bindCopy``) and records.js bind it, and without JS it is a readable list."""
    return _steps_board(steps_validate(spec), guide=False)


@_from_entry
def _steps_board(book: dict[str, Any], *, guide: bool) -> str:
    text, key = book["labels"], book["key"]
    eid = "steps-" + re.sub(r"[^A-Za-z0-9_-]", "-", key)
    first_token, first_label = book["statuses"][0]

    def facts(pairs: Sequence[tuple[str, str]]) -> str:
        rows = "".join(f"<dt>{escape(text[name])}</dt><dd>{escape(value)}</dd>" for name, value in pairs if value)
        return f'<dl class="ui-facts">{rows}</dl>' if rows else ""

    cards = []
    for n, step in enumerate(book["steps"], 1):
        sid, base = step["id"], f"{eid}-{step['id']}"
        trouble = facts([(k, step["trouble"].get(k, "")) for k in ("seen", "check", "fix")])
        record = ""
        if book["record"]:
            heading = "" if guide else f'<h4>{escape(text["record"])}</h4>'
            record = (f'<div class="ui-step-record">{heading}'
                      + draft_select(tuple(book["statuses"]), key=f"{key}:{sid}:status", id=f"{base}-status", label=text["status"], status=True)
                      + draft_input(key=f"{key}:{sid}:date", id=f"{base}-date", label=text["date"], type="date")
                      + draft_textarea(key=f"{key}:{sid}:actual", id=f"{base}-actual", label=text["actual"], rows=2)
                      + draft_textarea(key=f"{key}:{sid}:note", id=f"{base}-note", label=text["note"], rows=2) + "</div>")
        marker = "🤖 " if guide and step["ran"] and step["run"] else ""
        tag = f'<span class="ui-tag" data-ui-status-tag>{escape(first_label)}</span>'
        if guide and record:
            record = details(text["record"], trusted_html=record)
        cards.append(f'<article class="ui-card ui-step" id="{base}" data-ui-item data-status="{first_token}">'
                     f'<header class="ui-step-head"><h3>{n}. {marker}{escape(step["title"])}</h3>{"" if guide else tag}</header>'
                     + code_block(step["command"], copy_label=text["copy"], copied_label=text["copied"], failed_label=text["copy_failed"])
                     + facts([("expect", step["expect"]), ("needs", step["needs"])]) + ("" if guide and step["ran"] else _ran_html(step, text))
                     + (details(text["trouble"], trusted_html=trouble) if trouble else "") + record + "</article>")
    toolbar = ""
    if book["toolbar"] and (not guide or book["record"]):
        filters = "" if guide else filter_input(f"{eid}-list", id=f"{eid}-search", label=text["search"])
        if book["record"] and not guide:
            filters += status_filter(f"{eid}-list", tuple(book["statuses"]), id=f"{eid}-state", label=text["filter"], all_label=text["all"])
        toolbar = ('<div class="ui-records-bar">' + filters
                   + (records_io(export_label=text["export"], import_label=text["import"], filename=re.sub(r"[^A-Za-z0-9_.-]", "-", key) + ".json") if book["record"] else "")
                   + '</div>' + (f'<p class="ui-muted" role="status" data-ui-records-message data-ui-msg-loaded="{escape(text["loaded"], quote=True)}" '
                                 f'data-ui-msg-stale="{escape(text["stale"], quote=True)}" data-ui-msg-bad="{escape(text["bad"], quote=True)}"></p>' if book["record"] else ""))
    body = f'<div class="ui-steps" id="{eid}-list">' + "".join(cards) + "</div>"
    return records_board(body + toolbar if guide else toolbar + body, id=eid, source=book["source"])


@_from_entry
def _runbook_env_html(env: Any, name: str, pulldown: Any) -> str:
    if not isinstance(env, dict) or set(env) - {"label", "options"} or not isinstance(env.get("options"), list) or not 2 <= len(env["options"]) <= 8:
        raise ValueError("runbook env is {label, options} with 2..8 options")
    notes = []
    for j, opt in enumerate(env["options"]):
        if not isinstance(opt, dict) or set(opt) - {"label", "note"}:
            raise ValueError("an env option is {label, note}")
        notes.append((str(j), _spec_text(opt.get("label"), "env label", limit=100, required=True),
                      _spec_text(opt["note"], "env note", limit=1000) if "note" in opt else ""))
    return (pulldown("env", [(v, label) for v, label, _ in notes],
                     _spec_text(env.get("label", STEP_LABELS["env"]), "env label", limit=60, required=True))
            + "".join(f'<p class="ui-muted" data-ui-choice-panel="{name}-env" data-ui-choice-value="{v}">{escape(note)}</p>' for v, _, note in notes if note))


@_from_entry
def runbook_html(block: Any) -> str:
    """🔬 A verification guide: ``books`` is 1..8 ``{label, intro?, runbook}`` (``runbook`` a ``steps_validate`` spec, each with its own ``key``).
    Recorded results from all books appear first. For local reproduction with multiple books, a pulldown
    (``choice``, default 実行方法; kept as a draft) shows one book at a time — without JS they all show, one after another.
    ``env`` (``{label?, options: [{label, note?}]}``, 2..8; label default 環境) adds a second pulldown whose option shows its note, ``notice``
    a note next to them, and ``layout: "side"`` puts the pulldowns in a sticky side column on a wide screen (olnm's guide; one column on a
    phone). Colours come from the theme. In a ``pswb-page/1`` spec it is the ``runbook`` block (``page_document`` then carries ui.js's copy
    buttons and records.js)."""
    books = block.get("books") if isinstance(block, dict) else None
    if not isinstance(books, list) or not 1 <= len(books) <= 8:
        raise ValueError("runbook has 1..8 books")
    choice = _spec_text(block.get("choice", STEP_LABELS["choice"]), "runbook choice", limit=60, required=True)
    key = block.get("id", hashlib.sha1(json.dumps(block, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:8])
    if not isinstance(key, str) or not _SLUG40.fullmatch(key):
        raise ValueError("runbook id is 1..40 of a-z, 0-9 and -")
    name, options, panels, keys = f"runbook-{key}", [], [], set()
    checked = []
    for i, book in enumerate(books):
        if not isinstance(book, dict) or set(book) - {"label", "intro", "runbook"} or not isinstance(book.get("runbook"), dict):
            raise ValueError("a book is {label, intro, runbook}")
        label = _spec_text(book.get("label"), "book label", limit=100, required=True)
        if book["runbook"].get("key") in keys:
            raise ValueError("every book's runbook has its own key")
        keys.add(book["runbook"].get("key"))
        intro = f'<p class="ui-muted">{escape(_spec_text(book["intro"], "book intro", limit=1000))}</p>' if "intro" in book else ""
        options.append((str(i), label))
        validated = steps_validate(book["runbook"])
        checked.append((label, validated))
        panels.append(f'<section class="ui-choice-panel" data-ui-choice-panel="{name}" data-ui-choice-value="{i}"><h3>{escape(label)}</h3>{intro}'
                      f'{_steps_board(validated, guide=True)}</section>')
    layout = block.get("layout", "stack")
    if layout not in ("stack", "side"):
        raise ValueError("runbook layout is stack or side")

    def pulldown(field: str, opts: list[tuple[str, str]], label: str) -> str:
        return draft_select(tuple(opts), key=f"{name}:{field}", id=f"{name}-{field}", label=label).replace(
            "<select ", f'<select data-ui-choice="{name}{"" if field == "choice" else "-" + field}" ', 1)

    controls = [pulldown("choice", options, choice)] if len(books) > 1 else []
    if "env" in block:
        controls.append(_runbook_env_html(block["env"], name, pulldown))
    if "notice" in block:
        controls.append(notice(_spec_text(block["notice"], "runbook notice", limit=2000, required=True)))
    main = "".join(panels)
    if layout == "side":
        local = (f'<div class="ui-runbook" data-ui-choices data-layout="side"><aside class="ui-runbook-side"><div class="ui-card">{"".join(controls)}</div></aside>'
                 f'<div class="ui-runbook-main">{main}</div></div>')
    else:
        bar = f'<div class="ui-records-bar">{"".join(controls)}</div>' if controls else ""
        local = f'<div class="ui-runbook" data-ui-choices>{bar}{main}</div>'
    if not any(step["ran"] for _, book in checked for step in book["steps"]):
        return local
    return (_runbook_results(checked) + f'<details class="ui-reproduce"><summary>{_PAGE_WORDS["guide-reproduce"][0]}</summary>{local}</details>')


@_from_entry
def _run_step(command: str, *, cwd: Any, timeout: float, shell: str, expected_stdout: str | None) -> dict[str, Any]:
    start = time.monotonic()
    result: dict[str, Any] = {}
    # Keep the combined transcript for legacy steps. Assertions need a separate stdout stream.
    stderr = subprocess.STDOUT if expected_stdout is None else subprocess.PIPE
    try:
        done = subprocess.run([shell, "-e", "-o", "pipefail", "-c", command], cwd=cwd, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=stderr, timeout=timeout,
                              env={**os.environ, "PYTHONUTF8": "1", "NO_COLOR": "1"})
        code, data, errors = done.returncode, done.stdout, done.stderr
        if code == 0 and expected_stdout is not None:
            result["stdout_matches"] = expected_stdout in data.decode("utf-8", "replace")
    except subprocess.TimeoutExpired as exc:
        code, data, errors = "timeout", exc.stdout, exc.stderr
    except OSError as exc:
        code, data, errors = 127, None, str(exc).encode("utf-8", "replace")
    text = "\n".join(stream.decode("utf-8", "replace").rstrip() for stream in (data, errors) if stream)
    return {**result, "exit": code, "output": text if len(text) <= 4000 else "…" + text[-3999:],
            "seconds": round(time.monotonic() - start, 1)}


@_from_entry
def run_steps(spec: Any, *, cwd: Any = ".", timeout: float = 120, log: Any = None) -> Any:
    """🤖 Run the steps marked ``run: true`` in a page's runbooks — in ``cwd``, one ``bash -e -o pipefail -c`` each, in order, stdin empty — and return a copy of the spec
    whose steps carry ``ran``: the exit code (or ``timeout``), the last 4000 characters of stdout and stderr together, the seconds, the UTC date,
    the short commit and the machine. A step that fails is recorded, not raised. ``--page spec.json --run-steps`` does this before rendering;
    the Pages workflow runs it in CI, so the guide shows what really came out. ``log`` (a text stream; the CLI passes stderr) gets one
    ✅/❌ line per step."""
    out = json.loads(json.dumps(spec))
    shell = shutil.which("bash") or "bash"
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        commit = ""
    stamp = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "commit": commit[:40], "where": f"{platform_name()} · Python {sys.version.split()[0]}"}

    def walk(blocks: Any) -> None:
        for block in blocks if isinstance(blocks, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "runbook":
                for book in block.get("books", []) if isinstance(block.get("books"), list) else []:
                    for step in (book.get("runbook") or {}).get("steps", []) if isinstance(book, dict) else []:
                        if isinstance(step, dict) and step.get("run") is True and isinstance(step.get("command"), str):
                            expected = step.get("expect_stdout_contains")
                            if "expect_stdout_contains" in step:
                                _step_text(expected, "expect_stdout_contains", required=True)
                            step["ran"] = ran = {**_run_step(step["command"], cwd=cwd, timeout=timeout, shell=shell,
                                                           expected_stdout=expected), **stamp}
                            if log:   # 📜 one line per step, so a CI log says what the guide will show
                                code = ran["exit"]
                                mismatch = ran.get("stdout_matches") is False
                                status = "✅" if code == 0 and not mismatch else "❌"
                                detail = " · stdout mismatch" if mismatch else ""
                                log.write(f'🤖 {status} {book.get("label", "")} · {step.get("id")} · exit {code}{detail} · {ran["seconds"]:g} s\n')
            walk(block.get("blocks"))
            for tab in block.get("tabs", []) if isinstance(block.get("tabs"), list) else []:
                walk(tab.get("blocks") if isinstance(tab, dict) else None)

    walk(out.get("blocks") if isinstance(out, dict) else None)
    return out
