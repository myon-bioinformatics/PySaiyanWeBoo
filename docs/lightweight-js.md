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
python -S -c 'from pysaiyanweboo import render_document; print(render_document("Hello"))'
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

### Opt-in remote classic scripts

`remote_scripts()` is the separate, explicit allowlist for HTTPS classic scripts
that are not ES modules. It does not weaken `shared_scripts()` or local
`scripts=` validation. Each name maps to one documented URL; callers opt in by
name and pass the returned tuple to `render_document(remote_scripts=...)`.
Remote tags are emitted in `<head>` so trusted body inline initializers can
depend on them. There is no generic remote URL API and no caller-supplied SRI
argument. Pinned entries are emitted with `integrity` and `crossorigin="anonymous"`;
plotly.js is unpinned and has no integrity attribute. Consumers own CSP and
network access.

Current allowlist entries:

- `plotly.js` → `https://cdn.jsdelivr.net/npm/plotly.js-dist-min/plotly.min.js`
  (jsDelivr resolves to the latest `plotly.js-dist-min` npm release; no SRI)
- `pptxgenjs` → `https://cdn.jsdelivr.net/npm/pptxgenjs@4.0.1/dist/pptxgen.bundle.js`
  (pinned 4.0.1 browser bundle, JSZip included;
  `sha384-qb0Xhi7LLYpvW1HCK6oMrmDLSY9sy7vwm6ZlV6KjtrlL9yg30+YN4neTwnmX+Kp8`)

Plotly's distribution contract lives in `pysaiyanweboo.py`: `PLOTLY_JS_URL` and
`PLOTLY_JS_MAX_BYTES` (8 MiB). Do not use `cdn.plot.ly/plotly-latest.min.js`;
Plotly's official documentation identifies that endpoint as legacy v1.58.5,
frozen since July 2021: <https://plotly.com/javascript/getting-started/>.

Rendering never downloads an asset. For explicit offline embedding,
`fetch_plotly_js()` returns **bytes** only after HTTP 200 and a bounded read.
`verify_plotly_js(raw)` applies the same size/empty checks to local/cached bytes.
Only decode/embed/cache after success; errors are raised for acquisition failure,
oversized/empty bodies. A consumer may vendor this single stdlib module at an
exact commit and retain its license and lock, rather than maintain separate
URL/fetch code. Consumers still own cache lifetime, inline-script construction,
CSP, and the trust model for unpinned CDN bytes.

The separate `pptxgen.min.js` build expects a global `JSZip` and is not the
allowlist entry. Recompute the sha384 from the pinned bundle bytes before
changing the version. Further allowlist names can be added without changing
the local module policy.

The same contract is available for any pinned asset: `verify_pinned_asset(raw,
integrity)` and `fetch_pinned_asset(url, integrity)` take either a 64-hex SHA-256 or
an SRI value (`sha256-`/`sha384-`/`sha512-`), so one pin serves both the
`<script integrity>` attribute and offline embedding. `verify_remote_script(name,
raw)` checks local bytes of an allowlisted script against `REMOTE_SCRIPT_INTEGRITY`.
`python pysaiyanweboo.py --sri FILE` prints the sha384 SRI and SHA-256 hex for a new pin.
On 2026-10-17 the `pptxgenjs` pin also matched `package/dist/pptxgen.bundle.js`
from `npm pack pptxgenjs@4.0.1` (460,889 bytes); `python pysaiyanweboo.py --sri FILE` only prints hashes; it does not verify the recorded pin.
To fail on a mismatched bundle, run
`PSWB_PPTXGENJS_TEST_FILE=/path/to/pptxgen.bundle.js python -m pytest tests/test_media.py -k actual_pptxgenjs_bundle_matches_pin`.
For explicitly supplied Plotly bytes,
`PSWB_PLOTLY_JS_TEST_FILE=/path/to/plotly.min.js python -m pytest tests/test_media.py -k actual_jsdelivr_bundle_is_bounded`
checks the bound and the bounded-fetch path without downloading anything.

Stylesheet links retain their existing local/HTTPS behavior.

Remote tags enforce the recorded SRI in supporting browsers. Local module
links guarantee syntax and opt-in emission, not bytes or provenance. Before opting in, callers must vendor audited modules at an exact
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
as `classic_script()`, `plotly_figure()`, and `pptx_presentation()`; these
renderers do not download packages or assemble Office XML.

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
python -S -c 'from pysaiyanweboo import source_link; print(source_link("source-url"))'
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
python -S -c 'from pysaiyanweboo import view_tabs; print(view_tabs((("queue","📥 Queue"),("done","✅ Done"))))'
```

Pair `view_tabs()` with `<section id="queue" data-ui-view>` panels and load `views.js`
(`shared_scripts(base, names=("views.js",))`, a module): it binds the page once. The hash is the only
address of a view; the first section (or `#home`) shows by default (also for a page opened at an unknown hash;
later, an unknown hash keeps the open view), a `#section` inside a view opens that view, and the open view's tab gets `aria-current="page"`.
A section's `data-title` becomes the page title while it is open.

![🗂️ view_tabs + sections + views.js on a phone: Queue, Done, Rules, a #section and an unknown hash](demo/component-view-tabs.gif)

### Route tables: move by emoji or name, offline and online

```sh
python -S -c 'from pysaiyanweboo import route_links; print(route_links({"/": "\U0001F3E0", "/map": "\U0001F5FA\ufe0f"}))'
```

`route_links(registry)` validates a route table (the `{"/route": key}` registry
shape of BrowserTestKit `route_trail.py`, or `[{"route", "key", "label"}]`) and
emits escaped links plus the table as inert JSON (`<script type="application/json"
id="ui-route-table">`). `navigation.js` binds it automatically: links get `href`, the
current page gets `aria-current`, `[data-ui-go=KEY]` buttons navigate, and
`pswbNavigation.bindRouteTable(window, {}).go(KEY)` moves by emoji, name or route.
Keys compare without U+FE0F, so both spellings of a heading emoji name one route; a key
naming two routes, a repeated route, or a relative/`//`/`#` route is rejected (the same
cases in `tests/fixtures/route_table_cases.json` run against Python and JS).
Hash routing (`#/route`, the default) works from `file://`; there, load
`navigation.js` with a classic `<script src>`, because browsers block
`type="module"` scripts from `file://`. `tests/integration/pages_browser.py`
walks the same table in Chromium from `file://` and over HTTP. Ordered multi-page
trails and walking a deployed site remain BrowserTestKit `route_trail.py --run`.

## Plotly figure specs without the Python plotly package

Consumers such as Aoi/DRAgoWing can render charts from a Plotly figure JSON
spec using stdlib-only helpers. No `pip install plotly` is required; the browser
loads plotly.js from the opt-in CDN allowlist.

```sh
python -S -c 'from pysaiyanweboo import plotly_figure, render_document, remote_scripts; spec={"data":[{"type":"scatter","x":[1,2],"y":[3,4]}]}; print(render_document(trusted_html=plotly_figure(spec), remote_scripts=remote_scripts("plotly.js")))' > chart.html
```

`plotly_figure(spec, *, div_id="plot", height=400, width=None)` returns trusted
HTML: a `ui-panel` graph container and an inline classic script that calls
`Plotly.newPlot` with the JSON fields `data`, `layout`, and `config`. Pass
`remote_scripts("plotly.js")` to `render_document` (or `--with-remote-scripts
plotly.js` on the CLI) so plotly.js loads before the initializer runs.

## PowerPoint files from a JSON slide spec

`pptx_presentation()` is the generic browser download helper for PptxGenJS.
Python validates a JSON slide spec and emits a button plus an inline classic
script. The browser constructs the `.pptx` with `writeFile`. PSWB does not
unzip the package, post-process OOXML, or patch PowerPoint-app compatibility
markup; that stays in the consumer repository (Ironmate, for example). Diagram
layouts and visual styles also stay in the consumer spec. This repository only
provides the allowlist entry, the spec helper, and the arrow geometry below.

One part is set apart as the ability to build a studio: `slide_deck_pptx` (and the same writer in `js/slide-deck.js`)
writes a deck of image-studio scenes as slides into a package shell the consumer supplies, and `zip_stored` packs it.
That writer is the only place the library assembles Office XML; it patches nothing PptxGenJS wrote, and the shell
(content types, master, layout, theme) stays the consumer's (Ironmate generates its own with PptxGenJS).

```sh
python -S -c 'from pysaiyanweboo import pptx_connector, pptx_presentation, render_document, remote_scripts; spec={"fileName":"flow.pptx","layout":"LAYOUT_WIDE","slides":[{"items":[{"id":"a","kind":"text","text":"A","x":0.5,"y":1.5,"w":2.2,"h":0.8,"options":{"shape":"roundRect","align":"center","valign":"middle"}},{"id":"b","kind":"text","text":"B","x":4.0,"y":1.5,"w":2.2,"h":0.8,"options":{"shape":"roundRect","align":"center","valign":"middle"}},{"id":"c","kind":"text","text":"C","x":2.2,"y":3.4,"w":2.2,"h":0.8},pptx_connector("a","b"),pptx_connector("b","c"),{"kind":"table","rows":[["Step","Note"],["1","Generic"]],"x":7.0,"y":1.5,"w":5.0,"h":1.2}]}]}; print(render_document(trusted_html=pptx_presentation(spec), remote_scripts=remote_scripts("pptxgenjs")))' > deck.html
```

Item `kind` is `text`, `shape`, `line`, `table`, `image`, or `connector`.
Each slide has one `items` array. Array order is z-order, the same order
PptxGenJS and OOXML paint: index 0 is behind, and the last item is in front.
Positions are inches. Pass `remote_scripts("pptxgenjs")` or
`--with-remote-scripts pptxgenjs` so the pinned bundle loads before the click
handler runs. Images use an HTTPS `path` or an `image/...;base64,...` `data`
value.

Generated text, shapes, lines, connector arrowheads, and tables use black
(`000000`) text and borders, no fill (`{"type": "none"}`), and `fontFace`
`Meiryo`. Meiryo is the same family as メイリオ. PptxGenJS writes that one
`fontFace` string into the Latin, East Asian, and complex-script typeface
slots; it has no separate East Asian font field. A spec value for the same
property replaces the default. A partial `line` or table `border` keeps the
unspecified default fields (black, 1.25 pt). Connector `color` replaces the
black stroke only; the arrowhead stays unfilled. `fontFace` may be any plain
font name, including `メイリオ`.

### Arrows are a line plus a triangle

`pptx_connector("a", "b")` does not use PptxGenJS line arrows
(`endArrowType` / `beginArrowType`) or the built-in connector shape. The helper
expands the connector into a straight `line` shape and a separate `triangle`
centered on the midpoint (half the segment length). The triangle starts
pointing up; `rotate` turns it clockwise to the line angle (approximate degrees
are enough).

- `mode="edge"` (default) follows the center-to-center ray and stops on each
  box boundary. Side-by-side boxes join the facing sides (right edge to left
  edge when the target is to the right). A box below or above another joins the
  bottom and top edges when that is the edge the ray crosses. Overlapping
  boxes, edges that only touch, and a zero-length gap raise `ValueError`
  because the facing edges do not leave a positive gap.
- `mode="center"` joins the centers. Normalization moves that connector's
  line and triangle to the start of the slide `items` list, in the order the
  connectors appeared, so later objects cover the part of the line inside each
  box. The visible remainder between the objects is the arrow. A shared center
  is rejected; distinct centers are allowed when the boxes overlap. Edge-mode
  connectors stay where they were written and expand to a line followed by its
  triangle.

`pptx_arrow_geometry(source_box, target_box)` returns the same coordinates
without HTML, for a consumer that wants to place the line and triangle itself.

For an existing **trusted static export**, Python can reuse presentation in one
call instead of cloning the theme: `adopt_document(page,
class_aliases={"old-page":"ui-page"}, remove_stylesheets=("legacy.css",))`.
It requires audited double-quoted export markup, preserves IDs/scripts/report
contents and adds shared control classes. It is not an HTML sanitizer or an
input parser. The consumer must preserve original source hashes and record the
published presentation transform/hash; theme adoption is not a fresh report run.
