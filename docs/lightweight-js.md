# Lightweight JavaScript and verification lanes

## Acceptance bar for lightweight JS

Pages UIs may use CSS, GIF, and lightweight JavaScript. Heavy frameworks and npm
runtime dependencies are out of scope for shared PSWB assets. See
[pages-ownership.md](./pages-ownership.md) for GitHub Pages static hosting boundaries.

Acceptable lightweight JS meets all of:

1. Very few dependencies, so version upgrades stay easy
2. Referable like a CDN or Deno import (URL or single vendored file), without a
   consumer build step
3. Little prerequisite tooling and a small persistent cache/build environment;
   source KB/MB and network transfer size alone do not define lightweight

PSWB’s first-party ES modules (`ui.js`, `stub.js`,
`repository-diagnostics.js`, Python data in `pysaiyanweboo.py`, written by `--site`) already sit inside this bar. Execution JS must
be owned and version-pinned by the project. Do not execute arbitrary JavaScript
found inside API responses.

## Python layout wrapper

`pysaiyanweboo.py` is the stdlib one-liner surface for layout-including static output:

```sh
python -S -c 'from pswlib.page import render_document; print(render_document("Hello"))'
printf 'Hello' | python -S pysaiyanweboo.py --title Demo > demo.html
printf 'Hello' | python -S pysaiyanweboo.py --asset-base . --with-scripts ui.js > demo.html
```

Scripts are omitted by default. `--with-scripts` / `shared_scripts()` only emit
`<script type="module" src="...">` links for local managed assets only.
`shared_scripts()` accepts only the known first-party names. Direct
`render_document(scripts=(...))` accepts caller-selected local module paths with
the same validation: relative or root-relative paths, no scheme/authority,
query, fragment, whitespace, control characters or backslashes. HTTPS URLs are
rejected on the local module path even if they look versioned.

### Pinned assets

For browser-library assets, use [MAKIMONO's verified browser modules](https://github.com/myon-bioinformatics/MAKIMONO/blob/700fd882f298fc630aa116ce08149bb6b7c99f16/docs/browser-modules.md): `plotly.js` (the official full Plotly.js bundle, minified) and `entry_module()` supply the runtime and native imports. PSWB composes HTML through `mount_html()` or `module_script()`. Rendering performs no download.

`verify_pinned_asset(raw, integrity)` and `fetch_pinned_asset(url, integrity)` take
either a 64-hex SHA-256 or an SRI value (`sha256-`/`sha384-`/`sha512-`), so one pin
serves both a `<script integrity>` attribute and offline embedding.
`python pysaiyanweboo.py --sri FILE` prints the sha384 SRI and SHA-256 hex for a new pin.
Stylesheet links retain their existing local/HTTPS behavior.

Local module links guarantee syntax and opt-in emission, not bytes or provenance. Before opting in, callers must vendor audited modules at an exact
commit, retain/verify their lock and hashes, and serve that snapshot alongside
the document. Callers also own module imports and must avoid remote redirects
or a remote document base. A local filename alone is not evidence of a pin.
`shared_scripts()` does not inspect the filesystem or fetch assets, and direct
`scripts=` does not restrict filenames to the first-party name list.

`trusted_html` / `--trusted-html` remains an explicit trust escape hatch: it is
emitted verbatim and can contain script tags, event handlers or a `<base>` that
changes relative URL resolution. Its caller must audit all of that HTML; link
validation is not an HTML sanitizer or a document-wide execution sandbox.
The wrapper generates inline classic scripts only through explicit helpers such
as `classic_script()`; these renderers do not download packages or assemble
Office XML.

## Node wrapping for pytest

Browser protocol behavior stays outside PSWB. There are no .js test files: like the
modules in pysaiyanweboo.py, the Node side of a test is a Python string, and `node_js()` in
`tests/support.py` writes pysaiyanweboo's modules beside it and runs it through the locked `cli_args.run_node`:

```python
from support import node_js
assert "repository-diagnostics.js ok" in node_js(DIAGNOSTICS_JS).stdout
```

`cli_args.run_node` only starts Node 26+ (no shell). It does not start Playwright, CUA,
or an in-app browser.

## Live DOM checks stay on the agent `/js` lane

Manual or agent confirmation of a published public page may use the Node REPL
`/js` path, for example:

```js
const browser = await cua.getBrowser({url: 'https://github.com/myon-bioinformatics/MAKIMONO'});
```

```js
const tab = await browser.tabs.new();
await tab.goto('https://github.com/myon-bioinformatics/MAKIMONO');
nodeRepl.write(await tab.playwright.domSnapshot());
```

That lane verifies a live published surface. It is not a Pages runtime
dependency, not a substitute for offline pytest, and not vendored into PSWB.
CI continues to use Python layout generation plus explicit Node wrappers and the
existing screenshot evidence jobs.

## Candidate catalogue

See [lightweight JS candidates and documentation tips](#lightweight-js-candidates-and-documentation-tips)
for declared evaluation scope, official URLs and observed documentation DOM gaps.

## Optional Deno tooling

Python remains the default. Deno is a candidate for concrete JS/TS reuse or asset
preparation needs, not a required browser launcher or a duplicate HTML reader.
See [Deno scope and real HTML/DOM evidence](#deno-optional-tooling-and-documentation-evidence).

## Shared source links

`navigation.js` is a dependency-free first-party UMD module (also usable as a
side-effect ES module). It never fetches URLs or writes storage. Python emits
escaped controls in one call; the consumer pins/copies the module and opts in:

```sh
python -S -c 'from pswlib.parts import source_link; print(source_link("source-url"))'
```

Pair `source_link()` with a caller-authored input whose id matches `input_id`.
`shared_scripts("./vendor/pswb", names=("navigation.js",))` emits the local
module link; `render_document` remains JS-free by default. Loading the module
binds declared `data-ui-source-for` links (and a route table, below).
Only an explicit link click navigates. Empty, credentialed, non-HTTP(S), whitespace
and backslash-containing URLs are rejected. New tabs use noopener/noreferrer.
Normal remote navigation is distinct from browser fetch, proxying, raw source
capture, and same-input extraction reuse.

For existing markup, `pswbNavigation.bindSourceLink(input, anchor)` is a single-call
JS binding. Duplicate binding returns the existing handle; `destroy()` removes
its event listeners. `openExternalURL(url, window)` supplies the same HTTP(S) validation
and new-tab policy to existing buttons.

### 🗂️ Views: one way to switch

`views.js` is the one view switcher, for `views_html` pages and for plain sections alike:

```sh
python -S -c 'from pswlib.views import view_tabs; print(view_tabs((("queue","📥 Queue"),("done","✅ Done"))))'
```

Pair `view_tabs()` with `<section id="queue" data-ui-view>` panels and load `views.js`
(`shared_scripts(base, names=("views.js",))`, a module): it binds the page once. The hash is the only
address of a view; the first section (or `#home`) shows by default (also for a page opened at an unknown hash;
later, an unknown hash keeps the open view), a `#section` inside a view opens that view, and the open view's tab gets `aria-current="page"`.
A section's `data-title` becomes the page title while it is open.

![🗂️ view_tabs + sections + views.js on a phone: Queue, Done, Rules, a #section and an unknown hash](demo/component-view-tabs.gif)

### Route tables: move by emoji or name, offline and online

```sh
python -S -c 'from pswlib.parts import route_links; print(route_links({"/": "\U0001F3E0", "/map": "\U0001F5FA\ufe0f"}))'
```

`route_links(registry)` validates a route table (the `{"/route": key}` registry
shape of BrowserTestKit `route_trail.py`, or `[{"route", "key", "label"}]`) and
emits escaped links plus the table as inert JSON (`<script type="application/json"
id="ui-route-table">`). `navigation.js` binds it automatically: links get `href`, the
current page gets `aria-current`, `[data-ui-go=KEY]` buttons navigate, and
`pswbNavigation.bindRouteTable(window, {}).go(KEY)` moves by emoji, name or route.
Keys compare without U+FE0F, so both spellings of a heading emoji name one route; a key
naming two routes, a repeated route, or a relative/`//`/`#` route is rejected (the same
cases in `tests/fixtures/route_table_cases.toon` run against Python and JS).
Hash routing (`#/route`, the default) works from `file://`; there, load
`navigation.js` with a classic `<script src>`, because browsers block
`type="module"` scripts from `file://`. `tests/integration/pages_browser.py`
walks the same table in Chromium from `file://` and over HTTP. Ordered multi-page
trails and walking a deployed site remain BrowserTestKit `route_trail.py --run`.

## Figure JSON with caller-supplied browser modules

The existing generic HTML mount calls MAKIMONO's `renderFigure(root, figure,
options)` export with a figure JSON value, including one built by DRAgoWing.
No Python Plotly package or library-specific PSWB renderer is needed.

```python
from pswlib.browser import mount_html
from pswlib.shared import UI_FONT; from pswlib.page import render_document

figure = {
    "data": [{"type": "scatter", "x": [1, 2], "y": [3, 4]}],
    "layout": {"height": 400, "font": {"family": UI_FONT}},   # height in px
    "config": {"responsive": True},
}
body = mount_html("div", id="chart", module="./assets/plotly.js",
                  entry="renderFigure", args=[figure], attrs={"class": "ui-panel"})
print(render_document(title="Chart", trusted_html=body))
```

Serve the document and the verified MAKIMONO module over HTTP(S). The caller
owns the module path, its build receipt and SHA-256, and the figure's layout and
configuration. `mount_html()` escapes JSON arguments and inserts the existing
module export call; it does not acquire assets or change figure fields. For
ordered or awaited calls, pass MAKIMONO's `entry_module()` source to PSWB's
`module_script()`.

## PowerPoint decks of studio scenes

One part is set apart as the ability to build a studio: `slide_deck_pptx` writes a deck of image-studio scenes as
slides into a package shell the consumer supplies (through Ironmate's `page_ooxml.deck_pptx`, vendored in `pswlib/`),
and `zip_stored` packs it. That writer is the only place the library assembles Office XML; the shell (content types,
master, layout, theme) stays the consumer's (Ironmate generates its own with PptxGenJS).

For an existing **trusted static export**, Python can reuse presentation in one
call instead of cloning the theme: `adopt_document(page,
class_aliases={"old-page":"ui-page"}, remove_stylesheets=("legacy.css",))`
(`adopt_document` lives in `pswlib.html_import`, not in `pysaiyanweboo`).
It requires audited double-quoted export markup, preserves IDs/scripts/report
contents and adds shared control classes. It is not an HTML sanitizer or an
input parser. The consumer must preserve original source hashes and record the
published presentation transform/hash; theme adoption is not a fresh report run.

## Lightweight JS candidates and documentation tips

Decision recorded 2026-10-09 for the Python wrapper work in PR #43.

### What we are adding

Add this maintained reference catalogue and reusable documentation DOM evidence
to PSWB. Keep first-party ES modules as the default. Third-party entries below
are declared evaluation candidates, not adopted runtime dependencies. No CDN
script, package, import map or vendor lock is added by this documentation change.

| Status | Choice | When to consult it | Official documentation |
| --- | --- | --- | --- |
| Existing default | Native DOM plus ui.js | Text updates, JSON display and clipboard; prefer existing setText, prettyJson and copyText | [MDN DOM](https://developer.mozilla.org/en-US/docs/Web/API/Document_Object_Model), the ui.js module |
| First evaluation candidate | Alpine.js | Declarative state and small interactions on existing HTML | [Installation](https://www.alpinejs.dev/essentials/installation), [CSP](https://www.alpinejs.dev/advanced/csp) |
| Conditional candidate | petite-vue | Vue-like reactive enhancement of a bounded existing region | [Official README](https://github.com/vuejs/petite-vue) |
| Conditional alternative | Preact + HTM | Reusable interactive components when native helpers or attribute bindings no longer suffice | [No-build guide](https://preactjs.com/guide/v10/no-build-workflows/), [HTM](https://github.com/developit/htm) |

These are alternatives for an explicit need, not a stack to load together.
No size claim is used as an acceptance result: measure the selected distribution,
its complete import graph and transfer bytes when preparing an actual adoption.

### Compatibility with PSWB

The existing wrapper emits opt-in local module links, not remote script URLs or
inline initialization. Alpine's documented classic defer CDN snippet is therefore
not a drop-in shared_scripts entry. Any experiment needs a pinned local compatible
distribution and project-owned initialization module, with initialization once.

petite-vue exposes an ESM path and explicit mount target. Its README also describes
restricted maintenance scope and expression evaluation via new Function; assess
that against the consumer's CSP before selecting it. Do not automatically mount
over fetched or user-supplied HTML.

HTM is template syntax, not a standalone DOM renderer; the Preact pairing includes
a renderer dependency. The no-build guide discusses import maps and avoiding
duplicate Preact instances. A local managed module graph must satisfy that
requirement without silently introducing remote transitive imports. The observed
v10 guide labels itself older than the current major; keep that version identity
when using its examples.

For an actual adoption: record the use case and chosen release, distribution,
license, complete import graph, commit/hash lock, then test the local module via
the existing BrowserTestKit lane. This entry is advance declaration of candidate
scope, not a claim that those gates have passed. See [lightweight-js.md](#acceptance-bar-for-lightweight-js).

### Actual documentation DOM observations

Observed through a live browser on 2026-10-09, not inferred from search text.
These facts describe these pages at capture time; they are not universal selectors.

| Page | Observed structure | Reader implication |
| --- | --- | --- |
| Alpine installation | main; h1; pre > code.torchlight; individual div.line and highlighted spans; hidden copy-target div | textContent includes a duplicate source copy; visible code and structural text differ |
| Preact v10 no-build | main; h2#htm with fragment-link, SVG and span; four pre blocks with code.language-html and token spans | Exclude decorative SVG; preserve literal newlines and version notice; do not include side navigation as content |
| petite-vue README | article.markdown-body.entry-content.container-lg; 15 pre blocks; markdown-heading wrapper containing h2 and separate permalink anchor | Scope to README article; heading and anchor are siblings; copy controls are separate UI |

The Alpine evidence is stored in
[alpine-code-dom.json](evidence/alpine-code-dom.json): one actual outerHTML fragment
and its browser innerText. It includes only one short installation command. Treat
it as inert text; the version shown in the page is not an adopted dependency pin.

A local replay through BrowserTestKit page_text, sampled at its existing main
54d30b102284020a4e6b9ae94a97a69ab473ffef, produced the command twice and did not
match the browser-visible text. This is a recorded extraction gap, not a passing
browser-equivalence test. The hidden copy carries hidden, aria-hidden=true and
display:none; the rendered lines can also depend on block layout rather than
literal newlines. Removing style strings alone does not reconstruct visible code.

Keep raw HTML, textContent, innerText and any normalized result distinct. Do not
deduplicate repeated strings globally: real code can intentionally repeat lines.
Resolve the general hidden-node/line-boundary contract in the shared page-text
reader with saved evidence. This catalogue introduces no duplicate parser.

Capture ownership stays with
[BrowserTestKit PR #54](https://github.com/myon-bioinformatics/BrowserTestKit/pull/54).
Consumers can reuse the pinned evidence offline. GHI need not acquire a browser
or take ownership of generic documentation probes.

### Media candidates (2026-10-09)

- **Tone.js: optional audio-specific candidate.** Use only for an actual audio UI;
  this does not add it to the default bundle or `shared_scripts()` allowlist.
  Vendor an exact version locally and record its license and transitive dependencies.
  Start audio from a deliberate user gesture via `Tone.start()`; do not autoplay
  in generic DOM tests. Documentation: https://tonejs.github.io/docs/14.9.17/functions/start.html
  (observed version, not a latest-version claim).
- **Remotion: separate rendering tool candidate.** CLI rendering is supported
  (`npx remotion render <entry> <composition> <output>`), but React, Node tooling,
  bundling and browser rendering are additional prerequisites. Under our definition
  of lightweight (few dependencies and little setup/cache/build), it belongs in
  an optional media project/job, not the shared page runtime. No runtime dependency
  is adopted by this PR. Documentation: https://www.remotion.dev/docs/cli/render
  and https://www.remotion.dev/docs.

Saved documentation DOM observations are maintained in BrowserTestKit
`docs/media-doc-dom-survey.md`; acquisition/extraction implementations stay there.

### Alpine reader follow-up (2026-10-09)

The Alpine mismatch above describes the original main snapshot, not the current
PR reader. BrowserTestKit #54 commit
`2d4da483c30907bd7a392b009b73366421ee0c8d` excludes explicit hidden copy targets
and preserves preformatted whitespace. The saved Alpine fragment now matches
its recorded innerText. PSWB #43 runs it in a real local Gradio/Chromium iframe
and uses the shared reader at an exact commit; the original evidence is retained.
This does not certify arbitrary stylesheet visibility or whole-page equivalence.

## Deno: optional tooling and documentation evidence

Decision clarified 2026-10-09: Python remains the default for acquisition,
saved-data processing and CLI orchestration. Deno is an optional candidate when
running/reusing a JS/TS module or preparing managed PSWB assets has a concrete
benefit. A Python subprocess wrapper is acceptable if that need arises; do not
duplicate an existing Python reader simply to introduce Deno.

### Meaning of lightweight

Prioritize a very small dependency graph, little prerequisite tooling, and low
persistent cache/build-environment burden. A few KB versus MB of source or network
transfer is not the acceptance criterion. A build-free consumer path is useful;
measure setup and recurring maintenance before declaring a candidate lightweight.
Deno still has a runtime and dependency cache; URL imports do not remove them.

Normal saved-HTML processing should not launch a browser. Browser-test-kit owns
local browser tests and bounded live capture when a selected site's rendered DOM
is actually needed. Deno is not a browser and does not supply layout/innerText on
its own. The Deno runtime was not installed or executed for this investigation.

### Where to look

| Question | Official entry point |
| --- | --- |
| URL imports, lock, cache, vendoring, dependency graph | [Dependency management](https://docs.deno.com/runtime/packages/) |
| Run a JS/TS CLI | [Run code](https://docs.deno.com/runtime/run/) |
| fetch and other Web-compatible APIs | [Web platform APIs](https://docs.deno.com/runtime/reference/web_platform_apis/) |
| Module semantics and DOM limitations | [Modules](https://docs.deno.com/runtime/fundamentals/modules/) |

The first page received both raw HTTP and live-DOM inspection in this change.
The other links are reference candidates previously located in the official docs,
not additional DOM captures. For dependency investigation start with deno info
and deno why; for updates consult the update/lock sections and retain the project's
existing canonical vendor ownership. This does not introduce a competing updater.

### Actual acquisition and local replay

On 2026-10-09, curl fetched the dependency-management HTML once (142497 bytes).
The whole response hash, two exact source fragments and corresponding live DOM
are recorded in [deno-doc-dom.json](evidence/deno-doc-dom.json). Only the bounded
fragments are committed, not the whole third-party document.

Browser observations: UTF-8; one main#content article region; 22 pre elements.
The selected first pre and h2#https-imports were byte-for-byte identical as
strings between the HTTP source fragments and the browser's outerHTML.
This establishes equality for those two fragments, not the complete page or all
Deno documentation.

The selected code block contains highlighted spans and a final LF. textContent
and innerText both retain that LF. The existing BrowserTestKit page_text reader
(sampled main 54d30b102284020a4e6b9ae94a97a69ab473ffef) returns the command without
the final LF. Thus fragment-source equality passes while exact code-text equality
fails. Record this boundary behavior; do not claim round-trip content preservation.

The heading contains an sr-only accessibility label and an aria-hidden anchor.
The recorded innerText includes both. Neither textContent nor innerText alone is
a pixel-visible-text oracle. Preserve each representation independently; selecting
one must follow the caller's extraction contract.

This evidence complements the Alpine hidden copy-target case in
[lightweight-js-candidates.md](#lightweight-js-candidates-and-documentation-tips). Future reader
regressions should consume saved fragments through BrowserTestKit, with no
site-specific parser copied into PSWB or GHI.

### Adoption boundary

Deno stays a candidate. Existing PSWB pages retain the opt-in local ES module
contract. If Deno later prepares those assets, the result must still be a managed,
pinned browser-compatible module graph; Deno-specific APIs cannot be assumed to
run in a browser. Declare the concrete reuse benefit, dependencies and cache/build
requirements in that implementation change. No runtime dependency or lock changes
are made here.

### Deno reader follow-up (2026-10-09)

The terminal-LF mismatch above is the original observation at main `54d30b1`.
It is corrected by BrowserTestKit #54 commit
`2d4da483c30907bd7a392b009b73366421ee0c8d`. The same saved pre now matches the
recorded innerText exactly, and PSWB #43 also exercises it through a real
local Gradio/Chromium iframe. Source evidence is unchanged. This reader fix
does not establish HTML/Markdown round-trip fidelity; that has its own probe.
