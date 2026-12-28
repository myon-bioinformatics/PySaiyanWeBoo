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

See [lightweight JS candidates and documentation tips](lightweight-js-candidates.md)
for declared evaluation scope, official URLs and observed documentation DOM gaps.

## Optional Deno tooling

Python remains the default. Deno is a candidate for concrete JS/TS reuse or asset
preparation needs, not a required browser launcher or a duplicate HTML reader.
See [Deno scope and real HTML/DOM evidence](deno-tooling-candidate.md).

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
