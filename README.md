# PySaiyanWeBoo

🌐 [GitHub Pages](https://myon-bioinformatics.github.io/PySaiyanWeBoo/) · 🏠 [Portfolio](https://myon-bioinformatics.github.io/)

<p align="center">
  <img src="https://myon-bioinformatics.github.io/PySaiyanWeBoo/icon.png" alt="PySaiyanWeBoo icon" width="160" />
</p>

[Icon](https://myon-bioinformatics.github.io/PySaiyanWeBoo/icon.png) · [Favicon](https://myon-bioinformatics.github.io/PySaiyanWeBoo/favicon.png)

Shared CSS themes, semantic UI components, and small browser modules for static interfaces across myon-bioinformatics projects, all built by one standard-library Python module (`pysaiyanweboo.py`) that keeps them as Python data.

**Static-first · build-free runtime · dependency-light · cross-repository**

## Name origin

PySaiyanWeBoo combines Py (Python), Saiyan, Web, and Boo. Like Majin Buu in Dragon Ball Z, it absorbs work from many other repositories and makes it its own. And like a Saiyan, who grows stronger through every battle and every round of training, it keeps getting better with each change and test. It serves all of this together as web pages. It was formerly named PSWB.

## Ecosystem concept

[![PySaiyanWeBoo ecosystem concept: Python, web, tools, and related projects](docs/brand/ecosystem.png)](docs/brand/ecosystem.png)

つくる、つながる、広がっていく。小さなツールの積み重ねで、より良い未来の開発体験を。

## Project artwork

Artwork provenance: [docs/brand/manifest.toon](docs/brand/manifest.toon).

`icon.png` is cropped directly from the user-supplied project artwork sheet (2026-10-23), with its colors and light background preserved. `favicon.png` is `icon.png` resampled to 64x64 px (a multiple of 8) with the same background colour (#fafafb); it is not a redrawn or AI-generated replacement.

The root README previews the project icon and links to both PNG assets. A README cannot change GitHub’s browser-tab favicon.

### GitHub Pages wiring

The repository-owned `icon.png` is used for the visible page identity and Apple touch icon, and `favicon.png` for the browser tab. Both come from this directory. Like Ironmate, the published HTML references same-origin assets shipped with the site, rather than README image links. Generated report sites copy both PNGs to their output directory; PSWB serves these canonical files directly. Generic library-generated consumer documents remain unbranded.

### Ecosystem concept sheet

`ecosystem.png` is the complete user-supplied PySaiyanWeBoo artwork sheet added on 2026-11-08, preserved without cropping or modification. The root README displays it and links to the full-size image. Project names and descriptions inside the sheet are illustrative artwork.

## v1 foundation

```text
pysaiyanweboo.py the command and the import name; it needs pswlib/ beside it
pswlib/          CSS (in memory), pages, themes, and shared helpers beyond the web UI
ui.html          the front page: front_document() over the library's own builders, kept equal by a test (nothing is written for the page alone)
                 (example data is Python too: pswlib.site.EXAMPLES, example_data(), --example NAME; no examples/ directory)
                 (the browser modules are Python data too: js_modules(), write_js(); there is no js/ directory)
tests/
```

There are no css/ files and no example HTML files: the stylesheets are Python data (`pswlib.sources.css_source()`), the example pages are built by `pswlib.site.example_pages()` (`python -S pysaiyanweboo.py --site DIR` writes them). Modern is the default theme, not the only theme. `github-like` is the first alternate theme using the same semantic `ui-*` / `stub-*` contract.

Prefer the current [HTML Living Standard](https://html.spec.whatwg.org/) and supported browser CSS/JavaScript features before adding shared UI behavior. Use semantic elements and attributes to organize existing functions, remove the custom behavior they replace, and add only capabilities the page needs. Browser-owned behavior is verified in a real browser; application state and domain actions remain with their owners. MCP/API protocol semantics remain in consuming repositories.

The chrome menus use an exclusive [`<details name>` group](https://html.spec.whatwg.org/multipage/interactive-elements.html#attr-details-name) derived from the chrome ID. Each independent shell uses its own group; a shell consuming `shell_js()` must declare the group in its menu markup. The browser closes sibling menus, including without JavaScript. The script still reveals ready controls and closes menus for navigation, Escape and outside clicks; chat keeps its responsive modal/non-modal behavior.

## Consumer-owned catalog pages

`catalog_document(spec)` builds a script-free page from repository-owned items,
settings and evidence links using the existing shared components. Analysis reports
and project directories use the same entry; data collection and Pages publication
stay with each consumer. [Schema, examples and adoption boundary](docs/catalog-pages.md).
Component state samples (empty, error, a very long title, a 320px frame) are named in the `catalog-states` example and shown in the front page's 🧩 Parts: [state samples](docs/catalog-pages.md#component-state-samples).

## Python-first flow replacement

Card-style flow diagrams and atomic flow edits now belong to [ascii_artist's accepted Python implementation](https://github.com/myon-bioinformatics/ascii_artist/blob/a9af65cc443e6129176f83268142bff2c2397b66/docs/card-flows.md).
Pin `a9af65cc443e6129176f83268142bff2c2397b66` (or a later tested revision) when migrating: use `validate_flow`, `flow_html`, `flow_mermaid`, `flow_document`, `flow_css`, and `patch_flow` from `ascii_artist.py`.
The CLI routes are `python -S ascii_artist.py flow-cards` and `python -S ascii_artist.py flow-patch`; the existing small CJS entry forwards to the same Python implementation.
`flow_document()` embeds its CSS by default, so it does not depend on the removed PySaiyanWeBoo `css/` paths. The replacement retains card rendering, text escaping, bounded/atomic patch validation and behavioral regression tests; PySaiyanWeBoo no longer maintains a second flow engine.

## Themes

Current themes:

- `modern` — terminal-styled default (text is Meiryo like every theme; code stays monospace)
- `github-like` — generic light presentation intentionally using familiar GitHub visual cues
- `green`, `red`, `blue`, `purple`, `terminal` — candidates, token-only: palettes (green first built by hand in Ironmate's studio; purple is flutter_navigation_basic's Material 3 baseline, kept before that repository is archived; red and blue are `theme_palette(hue)`, and any hue works; terminal is MAKIMONO's terminal-lite returned here: dark, or on paper where the browser prefers light, `auto_theme_tokens("terminal")`) whose values are generated into `tokens.css` (no theme files, not in contract v1 yet)

Single-file pages: `render_document(css=bundled_css())` (or `python -S pysaiyanweboo.py --css-bundle`) embeds every
stylesheet and theme, built in memory from the sources in `pysaiyanweboo.py`; nothing is written to the repository. Because all themes ship
together, `bindTheme()` from `ui.js` switches `data-ui-theme` live, with no stylesheet swap and no reload.
In the same way `bindLabels()` switches `data-ui-labels` between emoji faces (the default) and short words, as on a PC: a
control carries both (`data-ui-word="エクスポート"` beside its `📤`), the 💻 To textual ↔️ 📱 To iconic button is `labels_switch_html()` (or a header
row with `key: "labels"`), and rows marked `data-ui-group` get a light dashed line between them, for groups such as create /
update / delete. The choice is remembered in the browser.
A workshop page uses `studio_html(title=…, intro=…, picker=…, toolbar=…, banner=…, output=…, details=…)`: the title and what works first, then the shared pull-down and `.ui-studio-row`, an error or fallback banner, one `[data-ui-studio-output]` slot (`bindStudioOutput` mounts and unmounts it), and technical notes folded under `<details>`.
A studio's controls are `toolbar_html(groups)`: rows of groups (`[("create", [{act, face, word, words, candidates?, close?, href?}]), …]`,
checked by `toolbar_validate`), each control an emoji face with its short word, and one candidate row that `bindToolbar(root, run)`
(`ui.js`) opens under the pressed row: a candidate runs its own act (`⬜` → `rect`), or the button's act with its face (a stamp:
`run("emoji", "🌱")`), and `close` hides the row after the pick (📥 📤 and their formats). A candidate with `accept` (and
`capture: "environment"` for a camera) gets the toolbar's own hidden file chooser: the pick opens it and the chosen File runs
`run("image", file)`, so a page writes no `<input type="file">` of its own; `choose(act)` opens one from the page. Every press calls
`run`; the page decides.
From Node, run `node vendor/py_launch.cjs -- pysaiyanweboo.py --css-bundle`.

`component_parts("file-capacity", id="capacity", label="ファイルを選択")` supplies a native file chooser and a live
size display. The `pswb-page/1` block `{"type":"file-capacity","id":"capacity","label":"ファイルを選択"}` uses the
same part inside an existing section. It reads only the selected file's name and byte size, and delegates padded Base64
length to `base64Length()` from `pixel-grid.js` (the Python reference is `base64_length()`). The PNG data URI estimate
explicitly includes its 22-character prefix. File contents are never read, encoded or uploaded. With `module_base`,
the part imports the provider module; `guide_site(hosted_modules=True)` publishes that exact module alongside the guide.

🌍 The world (`pswb-world/1`: [🌍 the travel world](https://myon-bioinformatics.github.io/tools/demos/world.html), 🏫 the school, 🗼 the parallel cities, 🎬 the camera page, the catalogue map) and 🤖🔁 the MCP / API stubs
moved to the portfolio (`scripts/world.py` and `scripts/project_pages.py` in myon-bioinformatics.github.io; the stubs are in its [🧰 Tools](https://myon-bioinformatics.github.io/#tools)): they are
built on these parts and themes, which stay here. `random_theme(seed)` and `--theme-wall N` show seeded random themes side by side.

Seed dial: `theme.js` is Python's own generator written out for the page (CPython's Mersenne Twister seeded as `random.Random(int)` seeds it, the same steps), so
`randomTheme(seed)` gives exactly the tokens `random_theme(seed)` gives (checked on thousands of seeds, negative and 2^53 ones included) and `bindSeed()` wears any seed
live with no reload: `seed_dial_html()` (a slider), `seed_roll_html()` (🎲), a tap on any `[data-seed]` cell of the wall, ✖️ or a named theme (`theme_switch_html()`) to go back.
The seed is remembered in this browser. Python stays the reference; the page never invents a palette of its own.

Front page layout: `front_document(main, rooms, title=...)` is one view that fills the viewport under a 48px bar, and a 🚪 menu of rooms that open over it through `:target`
(no script; ✖️ closes). A room is `{"id", "emoji", "title", "text", "html"}`: add one to put something on the page, improve a builder to improve the page.
`ui.html` (the Pages' front, opened from the usage guide at the top) is exactly that call over the library's builders (🎛️ `theme_switch_html`, `seed_dial_html` and 🎲 `theme_wall` as the main view; 🧩 the example cards, 📋 `curl_panel_html` and 🧭 the way to the portfolio's demos as rooms), and a test
requires every one of their outputs to be in it. `render_document` takes optional `favicon` / `touch_icon` PNG links for such pages.
Generate a browser-only HTML import tool with `html_import_files()` (it lives in `pswlib.html_import`, not in `pysaiyanweboo`). Write its returned path-to-bytes mapping under a static site directory.
The tool accepts pasted HTML and UTF-8 files, extracts text, headings and links, and downloads JSON. To reuse an existing PSWB asset directory,
pass `shared_base="../vendor/pswb"`. This emits only `index.html` and `extract.mjs`.

The small face in the center of the header (🫧) is the sensory face's own drawing (`round_face_shapes`, parts `round_face_parts`: 頭・頬・目・口), drawn small: its pupils look toward the pointer or a tap, wander after 1.5 seconds of inactivity, and it blinks when pressed.
Pass `gaze_label="Blink"` to an existing `front_document(...)` call to add the face, its styles and its behavior. With reduced motion enabled it stays still.
The component defaults to the accessible name `Blink`. For a standalone HTML page, call `component_document("gaze-avatar")` or run
`python -S pysaiyanweboo.py --component gaze-avatar > avatar.html`.
For a custom layout, `component_parts("gaze-avatar")` returns the button HTML, CSS and JavaScript as strings.
💬 `gaze_avatar_html(speaks="id", lines=[...])` lets the face talk through any element (#269 idea A): a bubble, a card, a text frame or a plain paragraph, with no dependency on a bubble component. Each tap, click, Enter or Space writes the next line into the element's `[data-ui-slot]` (or the element itself), shows it if it was `hidden` and makes it `aria-live="polite"`. Page code can say anything else, text or a DOM node, with `face.dispatchEvent(new CustomEvent("ui-gaze-say", {detail}))`. The words appear at once, without motion.

🎨 Part colors: an object whose edit data already splits named parts is recolored part by part on one picker (`object_part_color_controls_html`, bound by `bindObjectPartColors` in `OBJECT_PART_COLORS_JS`), and 🧽 puts one part or every part back to its default. Only the parts that differ from a default are kept (`{id: "#rrggbb"}`). Three objects use it: the sensory face (SVG ids, `pswlib.sensory_face`), 🫧 (頭 and 目, from ⚙️ in the chrome, kept for the origin as `pswb-face`) and a pixel grid (`pswlib.object_part_colors.pixel_grid_parts`: each palette slot, named by the grid's own `parts` list). The 🫧 row switches an unscoped blinking face between Flat and Solid. A site with `face_preference` instead has only the round-face editor’s validated local home identity; the separate blink button and its duplicate gear appearance settings are absent. Reset restores the original home favicon. Flat images are not segmented.
Place the button wherever needed and include the CSS and module once per page.

📐 Every part changes its layout at one of three widths, all multiples of 8: 📱 600px (a phone), 💻 960px (a tablet), 🖥 1200px
(a desktop). The narrow side is `@media(max-width:N)` and the wide side its other half, `@media not all and (max-width:N)`, so the
two never meet or miss at a pixel; a script asks `matchMedia` the same words (a test keeps every part to these three).

`scroll_html(trusted_html, label=, kind="row"|"table")` marks a region that scrolls sideways; `scroll.js` (it binds itself, `bindScroll()`) adds ‹ › buttons, edge fades and, for tables, a second scrollbar on top, and `scroll.css` draws them from the tokens. It came from the parent repository's observatory, so pages do not keep their own copy: `component_parts("scroll", html, label=...)` gives the HTML, the stylesheet and the module from Python.

🖍️ `highlight_html(text, phrases)` puts a marker pen under each phrase in the text (the whole text when no phrases are given; `tone="warn"` for a red marker). The marker is the theme's accent mixed into the page background, so the words keep their colour and readable contrast in every theme, a marked phrase broken over two lines is marked on both, and forced-colors mode uses the system Mark colour. CSS only, nothing moves.

🗂️ `rows_html(items, label=, delete=True, reorder=True)` is a list whose rows are deleted (🗑️) and moved one place (⬆️ ⬇️) with buttons: a tap, a click or Tab and Enter/Space, no swipe, drag or hover (#269 09, 20). `rows.js` (it binds itself, `bindRows()`) keeps the focus on the row, turns ⬆️ off on the first row and ⬇️ on the last, says the change in a live line and first sends a cancelable `ui-rows` event (`{action, key, from, to, order}`); `rows_step(order, action, index)` is the Python reference for its `rowsStep`. `component_parts("rows", items, label=...)` gives the HTML, `rows.css` and the module.

💬 `bubble_html(text, trusted_html=, speaker=, side="end", id=)` is a speech bubble that stands beside the body text (#269 投稿3-15). It is a frame with one slot (`[data-ui-slot]`) that holds escaped text or any trusted HTML: a card, an image, a text frame. On a PC it floats to the `side` of the text that follows (`end`/`start` of the line, so it follows `dir="rtl"`), about 40% wide, its tail toward the text; on a phone it takes the full width between paragraphs, its tail up toward the text above. Wide images and tables stay inside the slot. CSS only, nothing moves; other code can write into the slot by the bubble's `id`.

🎠 `carousel_html(slides, label=, index=0, wrap=False)` is an image slider: one slide (`{"src", "alt", "caption"?}`) at a time, ⬅️ ➡️ and a dot per slide under it, and n/N (#269 12). `carousel.js` (it binds itself, `bindCarousel()`) also takes a 48px horizontal swipe on the slide (finger or pen; the page still scrolls up and down) and ←/→/Home/End while the focus is in the slider, turns ⬅️ ➡️ off at the ends unless `wrap`, and sends `ui-carousel` (`{index, count}`); its `carouselIndex` follows `pager_index`. `component_parts("carousel", slides, label=...)` gives the HTML, `carousel.css` and the module. 🎮 `carousel_html(cards, label=, shelf=True)` is its other kind: every card side by side as a handheld game console (✚ a pad, a screen with `src` or `emoji`, ●● keys, `title` and `text` under it), a row the page swipes sideways (CSS scroll-snap, no script), each console a link to its `href`.

📌 `conclusion_html(text, trusted_html=, title="Conclusion", tone="accent")` is the box that closes a post (#269 投稿3-16): a bold title line over an escaped paragraph or trusted HTML (a list, a card, a link), a thick bar on the starting edge and a light wash of the theme's accent (`tone="warn"`: the danger colour) behind text that stays readable in every theme. Full width on a phone and a PC, `role="note"` named by the title. CSS only, nothing moves.

🪟 `sheet_html(trusted_html, id=, title=, open_label="Open", close_label="Close")` is a button and the bottom sheet it opens: a modal `<dialog>` held to the bottom edge, full width on a phone and up to 640px in the middle on a PC (#269 15). Where the browser knows invoker commands, the button's `commandfor`/`command="show-modal"` opens it with no script; `sheet.js` (it binds itself, `bindSheets()`; `openSheet(dialog)` opens one from a script) is the fallback opener and keeps Tab and Shift+Tab inside it; ✖️ (a `method="dialog"` form, so it works with no script too), Esc and a tap or click on the backdrop close it (`closedby="any"` where the browser knows it, the script's own backdrop tap where it does not; opening clears `returnValue`, so a dismissal never repeats the last close's value), and the focus goes back to the button. Accent- or danger-backed labels and pressed/primary buttons (the count badge, keyboard and parameter choices, image-studio layers, chrome panel buttons, studio primary buttons, a showcase's selected section) take their text colour from `contrast-color()` of that background where the browser knows it, keeping the theme colour as the fallback. `component_parts("sheet", html, id=..., title=...)` gives the HTML, `sheet.css` and the module.

💡 `hint_html(text, id=, aria_label=, label="？", close_label="Close")` is a toggletip: the button's `interestfor` opens a `popover="hint"` card on hover, focus or long-press where the browser knows interest invokers (Chrome/Edge 149+), and `popovertargetaction="show"` opens it on click, tap or Enter in browsers with the Popover API. Native Hint supports Escape and light dismiss and leaves other auto popovers alone. Older Popover browsers treat the unknown Hint state as Manual: the explicit ✖️ button closes it there too (Escape, light dismiss and focus restoration are not guaranteed). The interactive card is a named group, its escaped text describes the opener, and the close button has a configurable accessible name. No script and no polyfill.

📣 `notice_html(text, label="Notice", tone="info", href=, link_label="Details", pinned=False, id=)` is a notice band (#269 投稿3-19): a bold label, the text and, with `href` (a relative path or an http(s) address), a link at least 44px to tap, click or reach with Tab and Enter. It stands still (no marquee, no scrolling text) and wraps onto more lines on a phone; `tone="warn"` uses the danger colour, `pinned` keeps it at the bottom of the window while the page scrolls. A region named by its label; CSS only.

🎬 `capture_overlay_html(id="capture", step=0, steps=1, elapsed_ms=0, detection="waiting", live=True, seed=True, maximum=99, images=(), label="Capture")` is what a recorder shows over the page while it shoots GIF demos and screenshots (#269): ● LIVE, a status line "Step n/m · m:ss.t" (`capture_elapsed`), the detection state (`CAPTURE_DETECTION`: waiting, found, missing; a coloured mark beside the text), 🙈 Hide, a progress bar n/m (`progress_html`), the 🎲 seed dial (`seed_dial_html`) and a 2x2 grid of up to four supplied `(src, caption)` images (a relative path, an http(s) address or a base64 `data:image/…`). It sits along the bottom on a phone and at the top right on a PC; nothing moves. 🙈 (a tap or a click), Alt+H and page code hide it; Alt+H or page code shows it again. Alt+H means the physical H key (`event.code === "KeyH"`), because on a Mac Option+H types ˙ and `event.key` never says "h": on a Dvorak layout it is the key labelled D. It does nothing while the focus is in an input, a textarea, a select or editable text (`contenteditable` on it or an ancestor, but not a `contenteditable="false"` island; inside open shadow roots too), so Option+H still types ˙ there, and a held key (`event.repeat`) is ignored. `capture.js` (`bindCapture()`, bound on load) answers a `ui-capture` event on the overlay — `detail` is `{action: "hide" | "show" | "toggle" | "remove"}` or any of `{step, steps, elapsed, detection, live, seed}`, checked before anything is written — and `bindCapture()` returns the same controls (`hide`, `show`, `toggle`, `remove`, `set`). `capture_overlay_document(page_html, **options)` puts it over a page in one file; `component_parts("capture-overlay", ...)` gives the HTML, `busy.css` + `capture.css` and the module.

App shell: `pswlib.showcase.showcase_document(spec)` (`pswb-showcase/1`, example in `EXAMPLES["showcase"]`, generated as `examples/showcase.html`) builds a header, a
rail (256 px at 1200 px+, 80 px from 960 px) or bottom bar (narrower) and sections that switch through radio buttons: no reload, and no script for
switching. Classes `ui-shell*`, `ui-rail*`, `ui-bottom-*`, `ui-icon-button`; the optional favorite button uses `bindToggles` from ui.js (memory only)
and the theme list uses `bindTheme`. It replaces the pinned CSS copy in flutter_navigation_basic's `experiments/ui-showcase-html`.

Coordinates (`examples/coordinates.html`; these functions live in `pswlib.coordinates`, not in `pysaiyanweboo`): `parse_coordinate` (full-width digits are read; hex is refused), `try_parse_maps_url` (`ll=`, `query=`/`q=`, the `!3d..!4d..`
place pin before the `@` viewport centre; tried as written, decoded once and decoded repeatedly), `to_dms` with the rounding carry, `tolerance_area` (the box around a
radius, date-line and pole cases), `zoom_for_radius`, `xyz_tile`, `maps_urls` and `area_texts` (JSON, bbox, Google Maps and MapKit snippets, area links), from
flutter_navigation_basic's coordinate tool. Its Dart tests and shared golden vectors (`tests/fixtures/coordinate_area_cases.json`) are the oracle; `coordinates.js` equals
Python on 500+ random areas (every copyable text byte for byte), zooms, tiles and 800 Maps-URL variants. Short-link expansion needs a network and stays out.

📍 `coordinates_html(spec)` makes the same tool a site's own map tool, each part only when asked for (`coordinates_validate`; `None` is the plain tool, byte for byte):

```python
spec = {"id": "map", "point": {"lat": 35.68134, "lon": 139.7665, "label": "東京駅"}, "radius": 100,
        "places": [{"id": "tokyo-station", "label": "東京駅", "lat": 35.68134, "lon": 139.7665, "href": "#cities-spot-station"}],   # a list to pick from, and the places inside the radius (metres)
        "pins": "site-map-pins/1",      # 📌 up to 100 points with their names and radii, kept in this browser under this key
        "share": True,                  # open / copy the Maps addresses, the link to this point (?lat=&lon=&name=&radius_m=, read on load), a text to share
        "words": {"title": "📍 地図URL・座標ピン留め", "pin": "📌 ピン留め", "radius": "半径: {n} m"}}   # any word of the markup or of coordinates.js; the rest stays English
page = pswlib.components.component_document("coordinates", spec)          # or component_parts("coordinates", spec) with add_part
```

🧭 `coordinate_route_html(spec)` is the minimal reference-line version. It takes the same checked `point`, `places`, and `radius` plus
`end` (another point), and `landmarks` (IDs in `places` to consider for the corridor). Use `coordinate_route_css()` and the
`coordinate-route.js` module (imports the existing `coordinates.js` distance and text parser). The local catalogue is optional;
no current location, network lookup, storage, sharing or driving-route computation is done. The north-up schematic
shows a spherical great-circle reference, forward/reverse initial bearings and at most three corridor candidates.
A manually supplied known point gives both directions to/from the destination and signed cross-track distance.
Coincident/antipodal or polar endpoints have no displayed direction. Its Node and browser checks cover the antimeridian,
missing/empty candidates, invalid input and the left/right reversal.
The exported `spreadLabelRows(rectangles,{obstacles,bounds,gap,downOnly})` from `coordinate-route.js` takes plain display rectangles
(`l,r,t,b`), not geography or game state. It prefers the original label row and returns non-overlapping vertical offsets
in input order; `null` denotes insufficient room. The map keeps every marker at its exact projected location (with a
title and separate legend/list); label shifts receive a thin guide to their original marker.
Consumers that already embed JavaScript at build time can use the same `LABEL_ROWS_JS` source constant; `downOnly: true` preserves a downward-only stacking direction.

A place's `href` that is a `#fragment` of this page keeps the point in its address, so the page it opens can read it back. `coordinates.js` also exports
`distanceMeters`, `checkedPin` and `pointLink`.

![📍 coordinates with a spec: a place fills the point, 📌 pins it, the pin is listed with its radius, another place follows](docs/evidence/component-coordinates.gif)

🗓️ 2026-11-28 · `PSWB_GIFS=docs/evidence uv run --locked --group world-test python tests/integration/pages_browser.py CoordinatesBrowserTests` writes `component-coordinates.gif`.

Clipboard loops (cut, paste, copy back, repeat), on the shelf page: the shelf takes text, images from a file, a drop, a paste or Base64, keeps at most 20
items and 32 MiB (Ironmate's budget; Flutter had none; the page checks again when a slow read finishes) and drops a read that a Clear overtook. `clipboard_pick` reads the
system clipboard in Ironmate's order, with injected `read_text` / `read` so every case is testable: image text first (an invalid `data:image` or an image signature is an
error, never a stale older image), then the first PNG, JPEG or WebP item (a denied text read does not stop it; an oversized item is never read), then (shelf only) plain text;
the failure is one of `clipboard-unsupported`, `-denied`, `-invalid-image`, `-read-failed`, `-no-image`. Ironmate's 35 scenarios (`tests/studio_clipboard.cjs`) are the golden
values, and the same code in `shelf.js` was retired with `examples/clipboard-shelf.html` (0 fleet consumers). The temporary clipboard rule (`session_clip_save`, 30 entries, 100,000 UTF-16 units) stays in `pysaiyanweboo.py` for the shared chrome menu.

Playground (`examples/playground.html`), Test reports (`examples/test-report.html`, `--junit`, `--flutter-events`, `--run-tests`, `--expect-exit`, vendored `pswlib/junit_history.py`), and Clipboard shelf (`examples/clipboard-shelf.html`, `tempclip`, `tests/fixtures/base64_bridge_cases.json`) have been retired (0 fleet consumers; `counter_effect` / `counter_label` remain for `myon-bioinformatics.github.io/scripts/world.py`, and JUnit history/ledger ownership remains in `Err-o-RoadRunner`).

🔌 MCP: the MCP lab was retired (no consumer). The protocol, the client and its transports are MAKIMONO's (`makimonolib/mcp_client.py` `McpClient`, `mcp_http.py`, `mcp_inprocess.py`).

🦋 Patterns / Screens / Contracts / Bridge: the archived `flutter_navigation_basic` 792-pattern catalogue, 198 numbered screens, native examples, contract checks, loopback pattern bridge (`--pattern`, `--pattern-serve`), and their six golden fixtures have been retired (0 fleet consumers).

Image studio (`examples/image-studio.html`): Ironmate's image studio (`studio/core.js`, `studio.js`, `image_studio.py`, `docs/image-studio.md`) with Python first. A scene (`ironmate-image-studio/1`: rect, ellipse,
triangle, text, image, heatmap, arrow and clock layers, at most 100 layers and 4 MP, 64 to 4096 px a side) is checked by `studio_validate` (the originals' refusal text, in Japanese, kept word for word), drawn to SVG by
`studio_svg` (the one function the page, its exports and the command line all draw with), and kept in `StudioHistory` (40 states; an edit that changes nothing is not recorded) and in a workspace file
(`studio_workspace_text`, `ironmate-studio-workspace/1`, every state with its images, at most 32 MiB of UTF-8). Around them: the five-stop heat colour with optional levels, `studio_matrix` (a numeric matrix or a Plotly
heatmap trace into heatmap data: row 0 on top, `null` kept as a gap), the alpha-weighted mosaic (`studio_mosaic_rgba`, always recomputed from the kept original, never from a mosaic), arrow geometry, output size
(0.25 to 8 times, at most 8192 px a side and 16 MP), the PNG payload for Base64 hand-off, and CaChereCyCle’s PNG reader and writer (`studio_png_decode`: 8 bits, not interlaced, every filter and colour type) so the command line
can mosaic photo layers. ✂️ 🌫️ A photo layer may carry `crop` (`{x, y, w, h}`, fractions of the original; a nested `<svg viewBox>`) and `blur` (0 to 64 scene pixels; `feGaussianBlur` clipped to the layer's box), applied as crop → mosaic → blur without rewriting `src` (`studio_image_effects`, `studio_image_svg`, `studio_crop_rect`, `studio_crop_layer`; in the browser `js/image-effects.js`, joined into `imagestudio.js`; the workbench's slides run the same functions as `StudioCore`: imagestudio.js without its editor, Japanese lines broken by the browser's dictionary and refusals in Japanese). `studio_place`, `studio_text_layer`, `studio_matrix_layer`, `studio_image_layer`, `studio_demo_scene` and `studio_stamp_demo_scene` are what a click or a button puts on the canvas. Command line:
🔤 A text layer's `font` is one of Ironmate's five names (`sans`, the default, `mono`, `sans-serif`, `serif`, `Times New Roman`; `STUDIO_FONTS` holds each one's SVG font-family, and only `sans` differs on the workbench: Noto Color Emoji before the generic font) and `italic: true` draws `font-style="italic"`; any other font name or a non-boolean `italic` is refused. A text layer wraps only with `wrap: true`; in a slide deck (`slide_deck_validate`, as in Ironmate's) a text layer that says nothing about `wrap` and is not `mono: true` gets `wrap: true`. 🌡️ A heatmap layer's `xlabels` and `ylabels` are optional: without one (absent or `null`) that axis has no labels and a cell's title names only the labels there are (Ironmate's `layerSVG` at 344a201 still fails on such a layer). `labels` (the value printed in each cell of at least 35 × 24 px) is read as JavaScript reads a condition, as Ironmate's recorded results require (`true`, a non-zero number, a non-empty string, a list or an object prints; absent, `false`, `null`, 0 or `""` does not); `levels` is 0 (continuous, the default) or an integer 2–256.
Heatmap layers may carry an optional `palette` array of 2–256 `#RRGGBB` stops in display order. Stops are evenly spaced; reverse the array to reverse the scale.
Without `palette`, existing scenes use the original five-stop scale. Other browser tools can use `js/heatmap-color.js` (`heatmapColor(value, low, high, levels, palette)`)
without loading the editor. Python callers can use `studio_heat_color` with the same arguments. The grid of Ironmate's browser tools (dot art) is here too, Python first: `pixel_grid_validate`, `pixel_grid_resize` (nearest neighbour), `pixel_grid_header` and `pixel_grid_png` (the same bytes for the same grid; its header as a `tEXt` chunk), with `base64_length` (the characters a file takes as Base64); `js/pixel-grid.js` is the same functions for a page and is checked against Python on random grids. Drawing a grid as SVG in Python is DRAgoWing's (`dragolib/static_svg.py` `pixel_grid_svg`, the same bytes as the page's `pixelGridSvg`). 🖨️ Drawing a small, safe part of SVG to pixels is Ironmate's (`svg_dsl.rasterize`, the fixed-SHA copy `pswlib/svg_dsl.py`): what `pixel_grid_svg` writes comes back as the grid's own pixels. A still picture becomes a zoom for `btklib.gif_recorder.encode_gif` (BrowserTestKit; needs Pillow): `btklib.gif_recorder.zoom_shots(png, anchors=["↙️", "🎯"])` goes into each anchor of `ZOOM_ANCHORS` in turn and back out the same way, the whole picture and each peak held; `btklib.gif_recorder.GifCamera.zoom` is the same zoom on a live page. Several scenes are one deck (Ironmate's slide studio and 📱 phone slides): `slide_deck_validate` (1 to 20 scenes of one size, a title), `slide_deck_text` and `slide_deck_parse` (the saved JSON), `slide_template` (a title and a body; a deck from pages of text is one `slide_template` a page), `slide_deck_edit(deck, "add" | "duplicate" | "delete" | "up" | "down", page)` and `slide_layer_native` (which layers a slide file can keep as shapes). 🏭 The ability to build a studio: `slide_deck_pptx(deck, shell, image_for_layer)` writes the deck as a PPTX in which text (bold, italic), rectangles, ellipses, triangles and arrows stay editable and any other layer is a PNG the caller draws; `shell` is the empty package the slides go into (the consumer's), and `zip_stored` packs it (no compression, one fixed date: the same files give the same bytes). This writer is the one place the library assembles Office XML. Python and a page without a canvas measure text alike; a browser measures real glyphs, so a wrapped line may break elsewhere there. The pages of Ironmate's studio itself (image studio, browser tools, slide studio, 📱 phone slides) are drawn by `css_source("studio-pages.css")`: their layout as Ironmate draws it, every selector under its `data-page`, every colour a theme token (only the picture's checker and the white slide keep theirs), so the pages read under every palette, light or dark.

`python3 pysaiyanweboo.py --studio-render FILE [--format svg|json] [--scale N]` and `--studio-base64 FILE [--data-uri]`, each with `-o FILE` (never replaces a file
without `--force`); a bad input is exit 2 with a message. Generate editable heatmap scenes from a matrix or Plotly input using DRAgoWing's `heatmap_scene(source)` or `python dragowing.py --heatmap FILE`, then pass the resulting scene to PSWB for validation, rendering or editing. PSWB does not provide a second standalone converter. The golden values are Ironmate's own `core.js` run by Node, never this code: 1,979 results (`tests/fixtures/studio_golden.json`, taken at Ironmate 3b7c07d; the 43 crop and blur results at Ironmate 4c54e20 and the 77 text font and italic results at Ironmate 344a201, `ironlib/studio_model.cjs`) cover every
function on seeded scenes and on the cases of Ironmate's own tests (`test_image_studio.py`, `studio_workspace.test.cjs`), each limit at its edge, each rule of the text breaker, both of its demos (ids aside) and 471
sines and cosines; during development the Python port was also run against `core.js` itself on random scenes (5 x 2,500 per function) with no difference. `imagestudio.js` gives the same answers in the page: Chromium
checks the recorded values, 250 random scenes (SVG text compared to Python's), 400 damaged scenes (same refusal text), the layers a click places (key order too), random histories, workspace text, mosaics and every limit,
and then the editor itself: each tool places its layer where the canvas was pressed, a layer is selected, moved and resized by pointer and arrow keys, the inspector refuses what the scene refuses, a photo is added, kept
exactly and mosaicked from the original (pixels equal to Python's), Base64 and clipboard images, PNG, SVG, Base64, JSON and workspace files are written and read back, and the page fits a 320 px phone. Deliberate
differences from the originals: wrapped text breaks at the same places in every browser and in Python, so the Japanese dictionary of `Intl.Segmenter` is not used (a Han or Hiragana character stands alone, Katakana runs
together; Latin, Hangul, emoji and the rest follow ICU, checked against it on every assigned code point and on 120,000 random strings); text is measured with the installed fonts in the page and with a fixed width estimate
(0.65 em for printable ASCII, 1 em otherwise) in Python and the command line; the clock's hands use fdlibm's sine and cosine written out in both languages, so the SVG text does not depend on the engine; a text stamp's
name takes twelve characters, not twelve UTF-16 units; JSON is read as JavaScript reads it (every number a double). The procedural pixel-grid generator (`pixel_grid_render`), photo-to-grid converter (`photo_grid_convert`), and strict image ingress (`studio_ingress_sniff`, `studio_ingress_decode`) are absorbed here as well; PPTX/XLSX authoring tools remain in Ironmate (the clipboard
shelf is `examples/clipboard-shelf.html`). BTK adapters: `pswb-image-studio`, `pswb-image-stamp`.

📋 curl import: the parser is MAKIMONO's (`makimono.parse_curl` / `mask_curl`: the editor's subset `-X -H -d --data-urlencode -u -G -I -A -e --url`, quoting, line continuations,
full-width characters; credentials marked `sensitive` and shown as `***`; nothing is run or sent). PSWB keeps the panel (`curl_panel_html`) and its `curl.js` (front page, "Request draft"):
Chromium checks the page against MAKIMONO's parser, vendored as `vendor/makimono_curl.py`, on flutter_navigation_basic's 47 golden cases (`tests/fixtures/curl_request_cases.toon`,
vendored from MAKIMONO) and 1,500 seeded inputs.

Source panel: `source_panel_html(spec)` is a name box (**Fetch**, **Open JSON**) plus a paste box (**Extract**) that turn one JSON response into Markdown tables, read through a
declarative `spec` the consumer owns (name pattern, one `https://…{name}` address, a title and table layout; see `docs/source-panel.md`). Python is the reference
for the extract (`source_spec`, `source_name`, `source_url`, `source_extract`); each table is markdown's `table`. `source.js` and `_CSS["source.css"]` are Python data like the other modules, so a consumer
writes no JavaScript or CSS of its own. Fetch sends one GET per press and never retries; every failure is a message, and pasting needs no network. Chromium checks the page offline
and over HTTP (`tests/integration/pages_browser.py`); `tests/fixtures/source/cases.toon` runs through both languages.

`ui.js` (`js_source("ui.js")`) is the shared helper module: `setText`, `prettyJson`, `copyText` (with a fallback where the async
clipboard is missing), 💾 `keeper(key)` (`[read, write]`: the one way a part keeps a value in this browser, best effort — storage that
is off, full or private keeps nothing and throws nothing, `null` lets a value go; 🎨 🌱 💻⇄📱, the drafts, 📓, 📍, 🧪, the shell's cache
and ⚙️ 📜 all keep through it, each module carrying its lines), `bindTheme`, `bindLabels`, `observeLit` (marks on-screen elements with `data-lit`) and `bindLightbox`
(click-to-enlarge in a `<dialog>`). Import only what a page needs.

Theme files are presentation-only. Consumers keep the same semantic HTML and
switch `data-ui-theme` plus the loaded theme stylesheet.

Typography is shared, not per theme: `--ui-font` (Meiryo, メイリオ, then `sans-serif`) for text and
`--ui-font-mono` for `pre`, `code`, `kbd` and `samp`. The code rule is `!important` so it also wins over
an adapted page's own `pre, code { font-family: inherit }`. No font file is bundled (Meiryo cannot be
redistributed), so systems without it, such as macOS, iOS and Linux, fall back to their `sans-serif`.
Callers can use `pswlib.shared.UI_FONT` for figure layout fonts.

The alternate-theme example page is `example_pages()["examples/github-like.html"]`; CI writes the example pages
with `python -S pysaiyanweboo.py --site build/site` and captures desktop/mobile screenshots of them.

Theme screenshot filenames follow
`pswb-<theme>-<viewport-name>.png`, for example
`pswb-github-like-mobile-390x844.png`. The 390x844 capture is the responsive
contract evidence: `.ui-grid` collapses through the existing mobile component rule.

## HTML contract v1

The v1 compatibility surface is now frozen under
[`contract/v1/`](./contract/v1/):

- `contract.json` — machine-readable source of truth
- `README.md` — normative compatibility rules
- the canonical structural fixture, `example_pages()["contract/v1/example.html"]`, built in memory and used by CI
- [`contract/COMPAT.md`](./contract/COMPAT.md) — version-lane coexistence policy

Within v1, stable classes may be extended but are not removed or semantically
repurposed. Breaking semantic changes require v2.

Consumers should treat the semantic HTML surface as the reusable contract:

- shared presentation classes use the `ui-*` namespace
- Stub-specific presentation classes use the `stub-*` namespace
- themes are selected with `data-ui-theme` on `body`
- consumers own content, protocol semantics, validation, and domain behavior
- user-controlled text should be rendered as text, not interpreted as HTML

Modern theme usage (`render_document(css=bundled_css())` embeds the stylesheet):

```html
<body data-ui-theme="modern">
  <main class="ui-page">
    <section class="ui-panel">...</section>
  </main>
</body>
```

A future theme should be able to replace the theme source and the `data-ui-theme` value without changing the semantic component structure.

### Stub workspace pattern

The `stub-*` classes are a responsive tool workspace (the portfolio's MCP and API stub pages use them). On wider viewports, the primary result pane
sits beside a secondary evidence/history sidebar. At `max-width: 720px`, the
workspace reflows to one column and the supporting region follows the result.

`.stub-meta` is for compact status or capability badges associated with the
tool page. `.stub-endpoint` is deliberately presentation-only: consumers
replace the placeholder with their own endpoint or connection label, while
request construction, protocol behavior, validation, history, evidence, and
export behavior remain consumer-owned.

For example:

```html
<div class="stub-meta">
  <span class="ui-tag">mcp</span>
  <span class="ui-tag">ready</span>
</div>
<p class="stub-status">
  Endpoint: <span class="stub-endpoint">/consumer-owned-endpoint</span>
</p>
```

The shared examples are structural fixtures, not reference implementations of
MCP or API semantics.

## Local preview

```sh
python -S pysaiyanweboo.py --site build/site
python -m http.server 8000 --directory build/site
```

Open `http://localhost:8000/ui.html`, or `/examples/index.html` for the example list.
`--site` writes the HTML, generated browser modules, and the icon/favicon assets referenced by the front page.
The generated front page embeds its modules and can also be opened with `file://`; separately linked modules require HTTP(S).
Use `write_js(output_dir)` when only browser modules are needed; source checkout paths under `css/` and `js/` are no longer public asset URLs.

## UI verification

Run the unittest-compatible subset of the static contract checks locally
(14 cases in the validated snapshot). Module-level pytest functions in the same
file remain part of the full pytest lane:

```sh
python -S -m unittest discover -s tests -p test_pages.py -v -k StaticContractTest
```

Pytest lanes, including those contract modules, run with uv:

```sh
uv run pytest -v
```

Static HTML contracts load the locked test-only `vendor/blueprobe.py` through
`tests/support.py`. BlueProbe's `HtmlTree` supplies DOM observations; the tests
check PSWB's controls, labels, links and escaping. RenderMarket and browser
fixtures read the same BlueProbe revision from `vendor.lock.json` when staging
their sources. A missing required observer fails the tests.

The Stagehand v4 dual-SDK reference lives in `myon-bioinformatics/myon-bioinformatics.github.io` (`stagehand-v4-reference.yml`), so PSWB runs its `tooling` lane on the locked default `dev` group (`uv run --locked pytest -v`).

The `-v` output identifies the failing contract by test name. If a browser screenshot fails in CI, inspect the `UI smoke` job first; successful screenshot runs publish the `pswb-screenshots` artifact.

GitHub Actions captures Chromium screenshots at two explicit v1 viewports:

- `desktop-1440x900`
- `mobile-390x844`

Screenshot filenames follow `pswb-<viewport-name>.png`. New viewport or locale variants should extend the descriptive suffix rather than replace the existing names, for example `pswb-tablet-768x1024.png` or `pswb-mobile-390x844-ja.png`.

The first phase intentionally treats screenshots as observable test evidence rather than a pixel-perfect blocking regression test.

## 🎞️ Browser evidence

![All 20 built pages at 1280×800 px plus 5 at 392×848 px in Chromium](docs/evidence/browser.gif)

🗓️ 2026-11-07 · 🧭 Chromium 153 · 🐧 Linux · 🎞️ 2026-11-29 (Chromium 158) · receipt [`docs/evidence/browser.json`](docs/evidence/browser.json) · tested commit is in the receipt

| 🧪 Suite | ✅ | 📝 |
| --- | ---: | --- |
| `tests/integration/school_browser.py` | 18 | |
| `controls_browser.py` | 162 | |
| `layout_presets_browser.py` · `route_table_browser.py` · `source_browser.py` | 5 · 1 · 1 | |
| `plotly_browser.py` | 3 | Plotly.js from npm `plotly.js-dist-min` (CDN unreachable here) |
| `successor_browser.py` | 3 | audio built; PulseAudio null sink |
| Historical `tests/integration/test_gradio_dom.py` | 1 | BrowserTestKit main instead of the pinned commit; retired in favor of Aoi/BTK |
| BrowserTestKit `platform_probe` × 17 adapters | 34 | Chromium desktop + Pixel |
| 🎞️ evidence GIF shots | 25 | |

🗂️ Since 2026-11-13 these suites live in `tests/integration/pages_browser.py` (controls, layout presets, route table, source, plotly) and `flutter_browser.py` (successor); the school suite moved to the portfolio with the world (`tests/world_browser.py`).

🚫 Firefox / WebKit not installed here, so only the Chromium lanes ran.

🔁 Re-record:

```sh
python3 -S pysaiyanweboo.py --site build/site
cp -R docs/demo docs/evidence build/site/docs/   # 🎞 the guide's GIFs (Pages serves the whole repository)
python3 -S -c "import pswlib.guide; pswlib.guide.guide_site(site='build/site', repository='myon-bioinformatics/PySaiyanWeBoo', **pswlib.guide.guide_inputs())"   # 📘 index.html, as Pages
uvx --from git+https://github.com/myon-bioinformatics/BrowserTestKit evidence-gif docs/evidence/browser.gif --serve build/site --force   # 🧾 plan: browser.json
```

## Visual regression

Screenshot validation and capture receipts run through BrowserTestKit in
`ui-smoke.yml` (see [Shared screenshot checks](#shared-screenshot-checks));
the legacy `tools/check_visual_regression.py` checker and its duplicate PNG
encoder were retired in favor of BrowserTestKit and `pswlib/cacherecycle.py`.

## Roadmap

- expand the component gallery
- consolidate Ironmate metadata-only discovery in the portfolio; retain working consumer demos
- add API/MCP Stub patterns without moving domain logic into PySaiyanWeBoo
- expand themes beyond Modern and GitHub-like
- keep HTML contract v1 stable while `markdown.py` and `ascii_artist` integrations adopt it

The bootstrap work was tracked in #1 (closed).


## Development tooling

The project declares Python 3.12 or newer. Implementation and the main pytest suite
follow the newest Python 3.x (3.15 today), which is also recommended. The
[main CI result parity job](.github/workflows/ci.yml) compares a
representative result on Python 3.12 with 3.15 by SHA-256; it does not run the
full suite on 3.12.

Browser/UI verification keeps two separate lanes: deterministic Playwright/Chromium smoke tests and optional Stagehand v4 agent-oriented experiments. Git/gh and Python tool versions are captured as advisory CI metadata. Repository identity comes only from the pinned canonical Python producer, in separate JSON/JSONL artifacts. See [TOOLING.md](./TOOLING.md).

## Shared screenshot checks

CI checks all six named Chromium desktop/mobile PNGs with BrowserTestKit at
`9d3183ab9244c763be519ee18ca513205c4d3374`, checked out separately in the screenshot job.
See the [shared screenshot guide](https://github.com/myon-bioinformatics/BrowserTestKit/blob/9d3183ab9244c763be519ee18ca513205c4d3374/docs/screenshot-evidence.md).
The shared structural PNG checks supplement the existing local candidate/baseline
comparison. Missing/invalid required captures fail CI; available PNGs are uploaded
even after failure (14 days). This lane does not measure Firefox/WebKit; image validity does not establish semantic correctness.

The screenshot lane now seals a current-run multi-image receipt via pinned
BrowserTestKit, requires all six PNGs and their recorded SHA-256/size, and
checks the explicit tested head SHA plus run ID/attempt. Output is cleared before
capture. Failed receipts are preserved but cannot cover required success. CI also
mutates isolated copies of the real bundle to prove rejection of missing images,
wrong hashes, stale run IDs and failed receipts. These are integrity/run checks;
they add no screen-content or pixel-regression assertions.

Public source placement and automatic Python CI updates: [vendor automation](docs/vendor-automation.md).

## Platform differences: what is claimed, and where it is checked

Python and JavaScript run everywhere; what differs is the engine, the device and the input. The doctrine is BrowserTestKit's (`docs/platform-doctrine.md`), applied here:

- **Layer 1, the rules**: Python is the reference and the page's module gives identical answers (Chromium compares them on seeded fuzz; a one-character change in a rule fails a test).
  Engine and OS do not enter, so this layer is the same everywhere by construction.
- **Layer 2, the page in an engine**: the pages' browser tests (`tests/integration/pages_browser.py`) and BrowserTestKit's probe
  (`python pysaiyanweboo.py --btk-adapter list`, one `btk-platform-adapter/1` per page that has state, built from Python; key elements fit without overflow, overlap or clipping at
  320-1280 px and a real click or tap changes what the page promises). `.github/workflows/platform-matrix.yml` runs both on Chromium, Firefox and WebKit, and the probe
  on a Pixel 7 profile and an iPhone 13 profile too, on Linux runners.
  `PartsBrowserTests` works every 🧱 HTML-and-CSS page part by tap, click and keys in all three engines, on pull requests too (WebKit's phone half in the iPhone 13 profile).
  Chromium and its Pixel profile also run locally.
- **Layer 3, a real device**: not run. Pixel and iPhone profiles are emulation; Playwright's WebKit is not Safari. Nothing here says otherwise.

Running the probe against the local pages: `python -S pysaiyanweboo.py --site build/site`, serve it on port 8000, then
`python -S pysaiyanweboo.py --btk-adapter pswb-coordinates > adapter.json` and `PYTHONPATH=BrowserTestKit python -m btklib.platform_probe collect --browser chromium --profile pixel --adapter adapter.json
--widths 320 384 --out out`. It found a real defect while this was written: the showcase title was clipped at 320 px (it now wraps). The examples are generated, not published, so the probe
uses `http://127.0.0.1:8000/examples/...` (`--url` overrides it); the page viewer for multi-browser captures needs https pages and stays Flutter-only for now.

## Multi-browser captures of Flutter pages

`pswlib.site.EXAMPLES["flutter-pages"]` (`--example flutter-pages`) lists the representative flutter_navigation_basic pages by emoji
(route table + published URL). Its tile layout switches live between presets (8px grid, compact, device width, wide); see [layout presets](docs/layout-presets.md)
for the JSON and CSS generator (Python; Node reaches it through `vendor/py_launch.cjs`). The Playwright layout-preset sweep now lives in BrowserTestKit (`btklib/layout_presets.py`); `tools/capture_matrix.py` and `docs/capture-matrix.md` have been retired.

## Python static wrapper

`pysaiyanweboo.py` is a portable, stdlib-only HTML emitter. Standalone users run the
complete runtime with Python 3.12+: `pysaiyanweboo.py`, `pswlib/`, and the
existing pinned `vendor/ironlib/` and `vendor/toon_format/` copied beside it as
`ironlib/` and `toon_format/` (the same layout as the wheel). The native TOON
word catalog uses that codec; no npm, Deno, browser, separate installed package,
or vendor directory is needed. The copy accepts text or explicitly authored
HTML and CSS, including `chrome_html()`, face blocks and browser modules.
The repository root is also an installable project for
Python 3.12 or newer, with no third-party runtime dependencies, so
`uv pip install` of the git URL installs the same module. Layout output is
meant for Python/`pytest` one-liners. JavaScript is omitted by default; shared
modules may be linked explicitly. Node checks in the same pytest lane start Node
through the locked `vendor/cli_args.py` (`run_node`).

```sh
python -S -c 'from pswlib.page import render_document; print(render_document("Hello"))'
printf 'Hello <world>' | python -S pysaiyanweboo.py --title Demo > demo.html
printf '<main class="ui-page">Demo</main>' | python -S pysaiyanweboo.py --trusted-html --css palette.css > demo.html
printf 'Result' | python -S pysaiyanweboo.py --css-bundle --theme github-like > demo.html
printf 'Result' | python -S pysaiyanweboo.py --asset-base . --with-scripts ui.js > demo.html
```

The first examples escape input as text. `--trusted-html` and `--css` accept
caller-authored source, not untrusted content; this wrapper is not a sanitizer.
Embedded CSS (`--css-bundle`, or `--css FILE`) produces a self-contained document when the supplied
HTML/CSS have no external references; there are no shared stylesheet links to copy or pin.
`--with-scripts` requires a **local** `--asset-base` and emits module `src`
links only. `shared_scripts()` and direct `render_document(scripts=...)` both
reject remote URLs (including HTTPS), query/fragment and ambiguous path syntax.
Consumers must vendor and verify exact-version modules and manage their serving
and imports; the wrapper checks path syntax, not file identity. Authored
`trusted_html` is outside this link policy. See [the JS contract](docs/lightweight-js.md).

```python
from pswlib.bundles import shared_scripts; from pswlib.sources import bundled_css; from pswlib.page import render_document
print(render_document("Hello", title="Demo", css=bundled_css()))
print(render_document("Hello", scripts=shared_scripts("./vendor/pswb")))
# Caller-supplied CSS can also be passed directly: render_document("Hello", css="body {color:#000}")
```

Existing `ui.js` text/clipboard helpers and
`repository-diagnostics.js` rendering remain in use by examples or consumers.

📋 `pswlib.parts.table(headers, rows, caption=…, row_classes=…)` renders a `.ui-table` (escaped cells; `trusted_html=True` for
cells that are already HTML). Consumers' report pages (BrowserTestKit's platform matrix and app digest, markdown's
real-world report, ascii_artist's captures) build on `render_document` + `core_css()` + this instead of their own CSS.
`core_css(theme="modern")` is the ~4 KB bundle (tokens, base, components, one theme) for such pages; `bundled_css()` is every
stylesheet. The status classes `ui-pass` / `ui-fail` / `ui-changed` style any element, including a `.ui-tag` badge.
`core_css("terminal")` is the terminal look, dark or light as the browser prefers (`color_scheme="dark"` in a capture keeps it dark; palettes in tokens.css, `# ` titles / `[tags]` in
`themes/terminal.css`) that MAKIMONO's stub pages use instead of a stylesheet of their own. A consumer with a brand
palette registers it as `theme_css("ironmate", {"--ui-bg": …})` next to `core_css()` and renders with `theme="ironmate"`.
A page whose forms are plain `<button>` / `<input>` / `<select>` / `<textarea>` / `<table>` elements (hand-written or
built by its own script) opts them into the component look with `class="ui-elements"` on `<body>` or a container.
Long text opts into a line clamp with `class="ui-clamp"` (three lines by default, `--ui-clamp-lines: 2` inline for
another count): the `-webkit-line-clamp` trio every current browser needs comes first and the standard `line-clamp`
(Chrome 162) follows with the same count, so no JavaScript truncates anything and the full text stays in the DOM —
give readers a way to the whole text (a link, a `<details>`, a title) when the hidden lines matter.

📦 A consumer ships one committed stylesheet: `pysaiyanweboo.write_bundle("static/site.css", theme="terminal", brand=("acme", tokens),
extra_css=LAYOUT)` writes `core_css` + the brand palette + the consumer's own layout rules under a one-line provenance header
(`pswb-bundle/1 commit=… sha256=…`), and `check_bundle(...)` with the same arguments lists why it is stale (moved pin, hand
edit, changed layout) — a two-line test per repository. The same from the shell or Node: `python -S pysaiyanweboo.py --bundle FILE
--theme terminal --brand brand.json --extra-css layout.css` / `--bundle-check FILE`. `source_commit()` is the commit the
installed module came from (pip's install record, or the checkout's HEAD).
Before a brand palette ships, `check_theme(tokens)` lists every text token that misses WCAG AA (4.5) on `--ui-bg` or
`--ui-panel` and a border that would vanish; `theme_palette(hue, dark=…)` builds a palette from one hue that passes by
construction. CLI: `python -S pysaiyanweboo.py --check-theme brand.json`.
Every rendered page carries `<meta name="generator" content="pysaiyanweboo <commit>">` (`generator_meta()`; the installed commit, `checkout` in a checkout), so a screenshot or a
GIF receipt says which PySaiyanWeBoo commit drew it; BrowserTestKit's `evidence_gif.py` records it as `generator`.
Layout is a preset too: the core reads `--ui-text` / `--ui-space` / `--ui-max`, `EXAMPLES["page-layouts"]` names four
(comfortable, compact, wide, device; 8 px spacing grid) and `write_bundle(..., layouts=spec)` + `layout_switch_html(spec)`
make them switchable without a reload — people and Playwright try each, and the [sweep](docs/layout-presets.md) keeps every
one that holds as a candidate.
A whole live-workshop design is a separate opt-in `pswb-design-presets/1` TOON/JSON object:
`{schema, scope, default, presets:[{id, label, labels, regions, vars}]}` with `labels` either `iconic` or
`words`. Validate via `validate_design_presets(spec, regions=("conditions", "observation"),
movable=("conditions",), variables=("--ui-space",))`; the trusted consumer supplies these closed vocabularies, not the
manuscript. `design_presets_css(spec, ...)` emits scoped checked lengths (same keyword arguments); no authored selectors, scripts
or markup. Put `data-ui-design-scope="simulation" data-ui-design="iconic"` on the root, then a native `draft_select` with one
preference key in a `data-ui-design-local` wrapper. Set `data-ui-design-workspace` on each layout container and mark its direct
children by `data-ui-design-region`; only the explicitly allowed movable child has `data-ui-design-movable`.
Use `design_label_attrs(label)` on text-only controls with the complete accessible label. The existing `records.js` export
`bindDesignPresets(root, validated, {chromeKey:"simulation-design", view:"simulation"})` shares the draft/keeper preference
with a common settings selector if present. It changes labels and existing node order, not application data or renderers, and
restores focus. Fixed regions never move; movable regions containing live canvas, iframe, video, audio, object/embed, Plotly or
`data-ui-design-live` are rejected (also at switch time). Keep a live result in a fixed region. Bind the root once; call its
returned disposer only when permanently removing that root, not when temporarily hiding or switching views — the disposed
root cannot be rebound. The legacy global layout and labels controls are unchanged. A design-local preference is excluded from outer draft binding, collection and import; only its own wrapper owns it. Resetting or exporting an editor’s drafts cannot reset or include that workspace design.
📄 A whole page from data: `page_document(spec)` renders a `pswb-page/1` JSON — title, description, icon and blocks
(`heading`, `text`, `output`, `table` (↔️ in its own scroll box, as a Markdown table), `card`, `section`, `links`, `image`, `kv`, `badges`, 🗂️ `tabs` — 2..8 `{label, blocks}` switched by radios with no script, e.g. 🎞 GIF demo / 🧩 features — 🔬 `runbook`, below — and 🧾 `journal`) — as one self-contained page,
every string escaped and every link relative or HTTPS, with a brand theme (`theme_css`) and switchable layouts
(`layouts=`). `python -S pysaiyanweboo.py --example page` prints a spec; `--page spec.json [--brand brand.json --layouts
page-layouts.json]` renders it from the shell or Node, so a report script owns only its data. 🏠 `--repository OWNER/REPO`
puts the way back first (🏠 portfolio · 🐙 GitHub); `add_back_nav(page, "OWNER/REPO")` gives a page built some other way the same nav.
### Python-authored browser modules

Use arbitrary HTML tags and an existing ES-module export instead of writing
a dedicated Python wrapper for each JavaScript library.

```python
from ironlib import html_structure as h
from pswlib import browser
import pswlib.theme

body = browser.mount_html(
    "ol", h.tag("li", "First"), h.tag("li", "Second"),
    id="steps", module="./js/current-item.js",
    entry="setCurrentItem", args=[1],
)
page = pswlib.page.render_document(trusted_html=body)
```

Image operations load two fixed-SHA sources on demand. CaChereCyCle supplies PNG I/O and opaque nearest-neighbour home icons. The studio sets a 4 MP decode budget and translates input errors. BrowserTestKit’s [RGBA operations](https://github.com/myon-bioinformatics/BrowserTestKit/blob/main/btklib/rgba.py) are held as `pswlib/rgba.py` (thumbnail sampling, RGB/alpha comparison) for callers that compare images. Both modules ship in the wheel and sdist. When copying a checkout by hand, use the complete standalone runtime layout above.

🏷 `ironlib.html_structure` (`tag`, `trusted_html`) is a fixed-SHA vendor copy of [Ironmate](https://github.com/myon-bioinformatics/Ironmate)'s
`ironlib/html_structure.py`, the owner of HTML structure; change it there. PSWB owns the page and browser side.

The browser calls the supplied export with the root element followed by
JSON arguments. The caller serves the existing module at the given relative
path; the module handles behavior and cleanup. PSWB does not acquire,
version, cache, package or discover it. Third-party modules without the
root-first contract use a caller-provided adapter, not a new PSWB engine.
The normal HTML trust boundary and inline module CSP rules apply.

### RenderMarket: rich Markdown with TOON input

`page_fragment(blocks)` renders the existing static `pswb-page/1` block list
without a document wrapper. The `stats` and `progress` blocks delegate
to `stat_tiles` and `progress_html`; a fold is an `accordion` (one item is enough); ordinary cards, sections, tables,
links and CSS-only tabs still use the same page renderer. Full `page_document`
also accepts these new block kinds. Script-dependent runbooks and journals are
not accepted inside static fragments.

These static blocks began as `ui-mock` pictures in ascii_artist and are real parts here: native HTML and CSS, no script.
In every `items` an empty cell is a field left out, so rows that differ still fit one TOON table (`items[3]{text,note,href}:`).
An `href` is relative, `#id` or `https:`; blocks nest at most 4 deep; an unknown field or word is refused.

| `type` | Fields (`?` optional) | On the page | In a terminal |
| --- | --- | --- | --- |
| `output` | `text, theme?` (`auto`, `dark`, `light`, `green`, `amber`, `blue`) | a terminal's text; `auto` takes the page's own colours, the others keep their ground on any page | the text, indented |
| `notice` | `text, title?, tone?` (`info`, `warn`, `block`) | the `notice()` callout | `ℹ️ title：text` |
| `stepper` | `steps, current?, label?` (a step: text or `{label, note?}`)`, look?` (`timeline`: up to 30 from top to bottom, each with an optional `time`; without `current` no step is marked) | an ordered list; the current step, counted from 1, carries `aria-current="step"`, earlier ones show ✓; one past the last means all done | `✓ 1 入力` / `▶ 2 確認 — note` |
| `list` | `items{text, icon?, note?, value?, href?}` | rows; one with `href` is one link at least 48px tall; `value` is a short text or number at the end | `• text — note  value <href>` |
| `checklist` | `title?, items{text, checked?, note?}` | checkboxes a reader ticks; CSS counts them, nothing is stored | `title 1 / 3`, `☑ text — note` / `☐ text` |
| `accordion` | `items{text, note?, open?, blocks?}, one?, id?` | `<details>` rows; `one: true` keeps one open | `▾ text`, its content indented |
| `gallery` | `label?, items{title, note?, art? or src?, href?, blocks?}` | cards in one row that scrolls sideways; a card may hold `blocks` (its `href` is then on the title alone) | `📄 title — note <href>`, its content indented |
| `switch` | `label, on?, note?, blocks?, off?, id?` (at least one of `blocks`, `off`) | `switch_html()`'s switch; `blocks` show while it is on, `off` while it is off; both, each under its word, in print and where CSS has no `:has()` | `🔘 label：オン — note`, then `▸ オン` / `▸ オフ` with what each holds |
| `filter` | `tags` (1..8)`, items{text, icon?, note?, value?, href?, tags?}, label?, one?, id?` (an item's `tags`: `a\|b`) | chips that narrow the rows by CSS: none chosen shows all, several show any of them, `one: true` picks one after `すべて`; the count shown, `🈳` when a chosen tag has no row | `🏷️ label  [a] [b]`, each row with its `[tags]` |
| `tally` | `items{text, icon?, note?, value?, most?, count?, off?}, label?, unit?, one?, choices{text, value}?, note?, id?`; `look: cells` with `columns?` (1..12, else 6) for a seat map, where an empty item is a gap | rows a reader chooses from: a tick, a pull-down of 0..`most` (≤ 9), or with `choices` (2..9) one shared answer and its points; CSS counts what is chosen and adds up the whole-number `value`s, ↺ goes back to the start; nothing is stored or sent | `[2] 🍱 text — note  680 円` / `☑` / `☐` / `×`, then `計 2  合計 1360 円` |
| `dialog` | `title, label?, note?, id?, blocks?` | a button (`label`, else the title) that opens a `popover` | a `🪟 title` box, shown open |
| `screen` | `title, chrome?` (`window`, `phone`, `browser`)`, note?, blocks?, close?` | a frame around real blocks; `close: true` adds a real ✕ that takes the screen off the page (a checkbox and CSS `:has`, no script), so a card can be put away where it stands, between `bubbles` for example, with no popover; `close: fold` keeps the bar as one line and hides the body, and the same box (↩) brings it back | a box; ✕ after its title |
| `breadcrumb` | `items` (2..8: texts or `{label, href?}`)`, label?` | a `<nav>`; the last item is the page itself (`aria-current="page"`, never a link) | `ホーム <../> › 道具 › 計算` |
| `nav` | `items{label, icon?, href, here?}, label?` | links in one row that scrolls sideways; `here: true` (one at most, its `href` may be left out) is `aria-current="page"`; `look: sticky` keeps it at the top, `look: sections` shows one of the sections it leads to at a time | `▶ 🧮 label <href>`, one per line |
| `menu` | `items{text, href, icon?, note?}, label?, id?` | a button that opens the links beside it (`popover`: Esc, outside or the button closes it) | `▾ label`, its links indented |
| `pager` | `prev, prev_href, next, next_href, up?, up_href?` (one of the first two pairs is enough) | 前へ / 次へ of a series (`rel="prev"`, `rel="next"`) and the page above | `次へ → title <href>` |
| `search` | `action` (`https:`, no query)`, label?, name?` (else `q`)`, placeholder?, value?, button?, hidden{name, value}?` | a GET form to that site's search, in a new tab; it says where the words go | `🔍 label <action?hidden&name=>` |
| `bubbles` | `items{text, who?, side?, reaction?}` (`side`: `left`, `right`) | a conversation; `right` is the reader's side | `who：「text」👍`, the right side indented |
| `rating` | `items{label, value, note?}` (1..10)`, maximum?` (3..10, else 5) | rows of a `<meter>`, stars (decoration) and `3.5 / 5`; steps of 0.5 | `★★★☆☆ 3.5/5  label — note` |
| `divider` | `text?` | a rule, with a word in it | `── text ──` |

`look` dresses `card`, `section`, `details`, `accordion`, `list`, `checklist`, `gallery`, `dialog`, `screen`, `switch`, `filter` (its rows) and `tabs`: `clear` (see-through),
`strong` (a thick accent edge) and `shadow`, in any mix with spaces between. `tabs` also take `segments` (joined labels) and
`select` (a native pull-down in place of the row; printed, every panel shows under its name), `links` take `buttons`, and
`gallery` takes `wide`: cards for reading (480px, at most 88% of the row) that show a picture at its own aspect.
A `card` has a `note` and an `action` with its `href`, too. `tabs`, `progress`, `dialog`, `accordion`, `switch`, `filter` and `menu` make their own id from what they
hold; name one (`id`) only when two on a page are identical. `filter` is for one short list written in the page and needs no script;
rows searched by typed words, a status or several keys at once are `data-ui-filter`'s (`facet_filter()`, the `tool-screen` patterns).
A `nav` takes `sticky` and `sections` as well; it keeps its ground with `clear`. With `sections`, the document around the first such `nav` is cut at the headings its links name by the host (`render_market.nav_sections`, on a document whose headings have ids): one shows at a time, 📖 全部開く and paper show them all, and no script runs. A `menu` link to a place on the same page closes the menu where `sheet.js` is loaded (`views_html` pages with a menu, pages with a bottom sheet);
elsewhere a tap outside does. A host whose Content-Security-Policy has `form-action` must allow the `search` action's origin there, and a sandboxed frame needs
`allow-forms allow-popups`: without them the browser blocks the form. `page_document` sets no such policy.

The round face is a static block too: `face` (`{wear?, colors?, size?, label?}`) draws `round_face_shapes()` as one `<svg>`.
`wear` lists what it has on, from `round_face_wear()`: `glasses` 👓, `sunglasses` 🕶️, `brows` 🤨, `mustache` 🥸, `beard` 🧔, `hat` 🎩, `cap` 🧢, `crown` 👑, `ribbon` 🎀
(drawn over the face in the order given). Headwear (`hat`, `cap`, `crown`, `ribbon`) sits small on the upper right;
`hat-left` puts it on the upper left, `hat-eyes` pulls it down over the eyes and `hat-full` wears it full size on the top of the head. `colors` paints a part (`head`, `cheeks`, `eyes`, `mouth`) or a worn item by its id
with a `#RRGGBB`. `expression` gives it a named look from `round_face_expressions()` (`happy` 😄, `calm` 😌, `wink` 😉, `love` 😍, `star` 🤩, `sleepy` 😴,
`surprised` 😲, `neutral` 😐, `sad` 🙁, `worried` 😟, `dizzy` 😵, `eyeroll` 🙄, `smirk` 😏, `tongue` 😜, `grimace` 😬, `silent` 😶, `zipped` 🤐),
and `eyes` / `mouth` name either part on its own from `round_face_looks()` (`eyes` also `oval`, a tall eye in the eye color); `cheeks` is `round` or `none`. Looks, wear and colors combine. Three more things to wear
go with them: `tear` 💧, `sweat` 💦, `mask` 😷. `emoji` shows one emoji as text in the face's place instead (any face the platform's
font has; no wear, colors or look). In a terminal it is `😃👓🎩 label`, with the expression's emoji for the head. `shape` gives a drawn face another outline around the same features (`round_face_heads()`: `round`, `blob`, `cloud`, `flower`, `square`,
`triangle`, `diamond`, `heart`, `drop`), and `monocle`, `bowtie`, `headphones` and `beret` (a headwear: `-left`, `-eyes`, `-full`) join the wear. `badge` puts one small emoji at the lower right of any face (💤, 💬, 🔔), and a `kaomoji` face takes `colors` for `head` (a tinted ground
behind the text), `eyes` and `mouth`. Every field of `face` is optional: a bare `type: face` is the round face. `style` draws the same face another way: `solid` shades it as a ball (the outline drawn again in two lighter steps toward the upper left, with no id to share, a shine and a
ground shadow; `round_face_shapes(style="solid")`), `kaomoji` writes it as text, one glyph per eye and for the mouth
(`round_face_kaomoji()`: `(・ω・)`, `(＾▽＾)`, `(TДT)`; sweat `;` and a tear `｡` go inside the bracket, a heart after it), in the
page and in a terminal alike. An `emoji` the round face can draw (`round_face_emoji()`: 28 of them, each an expression plus what it wears, 😅 = `happy` + `sweat`)
is drawn and takes wear, colors, `eyes` and `mouth` on top. Which feelings and scenes an emoji suits is TaxOntOy's vocabulary
(`taxolib.emoji_moods`), not kept here: the Market renderer takes it as `moods=` (a `word -> emoji` callable such as
`emoji_moods.emoji_for`) and then a `face` block may say `mood: 号泣` instead of an emoji. A marked head
in a figure takes `look-happy`, `eyes-wide` or `mouth-frown` among its `face_wear` names. A head an ascii_artist `ui-mock` image marks (`faces`) is the same face,
with the image's `face_wear` and `face_colors`.

```python
import markdown as md
import toon_format
import pswlib.theme
from pswlib import render_market as market

blocks = [{"type":"stats", "items":[["全体",24],["成功",21],["残り",3]]},
          {"type":"progress", "id":"done", "label":"処理状況", "value":21, "maximum":24}]
source = md.section("処理状況", ["\n", md.code_block(toon_format.dumps({
    "blocks": blocks,
}), "toon")], level=1)
body = md.markdown_to_html(source, fence_renderers=market.fence_renderers(
    markdown=md, toon=toon_format))
page = pswlib.page.render_document(title="処理状況", theme="github-like", trusted_html=body,
                          css=pswlib.theme.core_css("github-like") + pswlib.page.page_fragment_css(body))
```

For hand-authored mathematics, write values without opening and closing tags:

````markdown
```toon
math:
  frac[2]:
    - sub[2]: x,1
    - 2
```
````

This renders the fraction with numerator `x₁` and denominator `2` as native
MathML. A `toon` fence with no key can hold one formula line instead, such as
`x_1/2` or `"H"_2"O"`. Bare letters are italic and quoted text is upright.
`~~...~~` draws a line through a cancelled unit.
A name with a parenthesis right after it is one operand: `ln(2)/T` is `ln(2)` over `T`. So is what is written together: `T1/T2`, `e^-x`, `10⁻³`, `1.5e-3`.
Python can pass the same data directly to
`ironlib.mathml.formula({"frac": [{"sub": ["x", 1]}, 2]})` or
`ironlib.mathml.formula_line("x_1/2")`.
∑ `vendor/ironlib/mathml.py` is a fixed-SHA vendor copy of Ironmate's `ironlib/mathml.py`, the owner of MathML construction and validation. The names it reads after a backslash and its raised and lowered characters are TaxOntOy's table, held beside it as `vendor/ironlib/math-notation.toon` (shipped in the wheel) and read with `ironlib.json_structure`; copying `mathml.py` alone is no longer enough.
The build-time source definition is owned by [MAKIMONO](https://github.com/myon-bioinformatics/MAKIMONO/blob/9aec4c65a80eb605195eb236ddf70901ae910137/makimonolib/render_sources.toon). Markdown's `toon_fence_renderer` owns the single-name record, bounds and dispatch; PSWB supplies selected HTML callbacks and embeds the completed HTML.

Build headings, tables, disclosures and fences with Markdown's `section`,
`table`, `details` and `code_block`. For explicitly trusted authored layouts,
`markdown_to_html(..., raw_html=True, attr_list=True, fence_renderers=...)`
also builds nested `markdown="1"` containers, preserving provider HTML and
entities. Pass that finished fragment to `pswlib.page.render_document(trusted_html=...)`;
the resulting document can join an existing PSWB `views` component. See the
[authored layout example](docs/render-market.md#markdown-owned-document-structure).

The host explicitly supplies the official `toon_format` codec; PSWB does not
automatically import it or add a mandatory package dependency. Machine callers
use its `dumps()` to write array counts and quoting. A single display name selects
the value: `math`, `blocks`, and the existing figure kinds such as `diagram` and
`bar` when their providers are selected. Authors do
not repeat `renderer`, `value`, `schema`, `kind`, `data` or `args`.

The host registers trusted callbacks explicitly; TOON input cannot specify code,
imports, CSS or HTML. Progress IDs and tab IDs should be unique in the host
document. The static fragment needs no JS. `page_fragment_css()` adds only
existing page/block styles (no copied CSS). Keep the numerical/graph layouts
with DRAgoWing and the diagram schema with ascii_artist; Markdown owns document
construction and structured transport. See [RenderMarket composition](docs/render-market.md)
for the optional `pswlib/render_market.py` composition module. The existing CI
assembles and validates card flows, number lines, bar charts and spine graphs.
There is no standalone demo or examples source directory. RenderMarket takes
canonical provider modules explicitly and supplies callbacks; it has no
Markdown parser, automatic discovery or new Pages route. The PSWB main module
remains independently usable without any external renderer.

📘 `--page docs/guide.page.toon --site _site [--repository OWNER/REPO]` (`guide_site`) builds a repository's whole guide as the Pages workflow does — `index.html` and `guide.page.json`, the 🧩 機能全一覧 from the repository's own module unless `--features` / `--features-config` name others (`feature_modules`; `--features -` for none), 🤖 the `run: true` steps run, 📲 the home-screen icons when the icon is there — so a laptop builds what CI publishes. `guide_inputs(root)` reads the words the repository gives the Pages workflow (`guide_page`, `guide_assets`, `guide_brand`, `guide_features`, `guide_features_config`, `guide_dir`, `guide_hosted_modules`), so `guide_site(site=…, **guide_inputs())` copies the same assets and ♻️ brand icons (CaChereCyCle's `sync`) in and builds the same guide; BrowserTestKit's `evidence_gif.py --guide` records it.
🧪 `--overlay report|strict --output-dir DIR` (`guide_site(…, overlay=DIR)`) lays the guide's 型 (`guide_model`: the icon, title, description and badges, the tabs 🧩 · 🔬 · 🎞 then the rest, 🧩 opening with 📥 取得 · ▶️ 実行 then the repository's own sections, the links — placed the same for every repository; `guide_site` sorts the tabs and 🧩's sections that way) over the built guide in Chromium at 360 and 1280 px (`page_overlay`) and writes `overlay-<width>.png` (🟩 lies on it · 🟥 off) and `overlay.md`: 🌐 the language, 🧱 the order, 🏷 the words as shown, 📐 each box beyond 8 px, and 💥 two parts of the 実物 that lie on each other (the children of one parent in the flow; a bar fixed or sticky over the page is the hit test's). `overlay_frame(page)` reads a page already open in Playwright (one whose Python a stand-in answers, a case chosen first) and BrowserTestKit’s `btklib.element_overlay.overlay_collisions(frame["groups"])` says ①. `strict` exits 1 where they part (the Pages workflow on a pull request), `report` only says so (on `main`). `name_overlay(name, page)` checks that a page's `<title>` holds its one name and its heading is it (every component page's `COMPONENTS` title, a 🧰 card).

The overlay serves the published files over HTTP with BrowserTestKit's `btklib.evidence_gif.serve`. Both pages use the same URL in separate browser contexts; only the model's main document is replaced by a route, leaving relative images, CSS, JavaScript modules and their imports at their published paths. Pass the actual page as a `Path` and keep its containing site as `site_root`:

```python
from pathlib import Path
import pswlib.theme

# spec is the definition used to build this guide.
findings = pswlib.guide.page_overlay(
    pswlib.guide.guide_model(spec, "example/widget"),
    Path("build/site/guide/index.html"),
    site_root=Path("build/site"),
    pictures=Path("build/overlay"),
)
```

The actual file must be inside `site_root`; the default is its parent directory. `guide_site` supplies the published `index.html` automatically and defaults to the original `site` root, before adding `dir` (`--guide-dir` on the CLI). For a guide built within a larger published tree, use `guide_site(…, overlay_root=…)` or `--overlay-root DIR` (CLI default: `--site`). This preserves parent-relative and root-relative asset references. `guide_model(..., module_base=...)` uses the same hosted-module paths as the built guide. The source HTML and assets are not changed by the comparison.

Overlay checks need the optional Playwright client, Chromium, and BrowserTestKit (`browsertestkit`); normal page generation retains no runtime dependencies. A BrowserTestKit checkout's `tools` directory on `PYTHONPATH` also supplies the existing server. For example, with Chromium installed:

```sh
uv run --with playwright \
  --with 'browsertestkit @ git+https://github.com/myon-bioinformatics/BrowserTestKit@main' \
  python pysaiyanweboo.py --page docs/guide.page.toon --site build/site/guide \
  --overlay strict --overlay-root build/site --output-dir build/overlay
```

HTTP errors such as 404, failed asset requests, JavaScript exceptions and images that fail to load are findings even when the model and actual page have the same boxes. Script and stylesheet load errors also count, including a module refused for its MIME type despite an HTTP 200 response. `strict` exits 1 for these failures; `report` retains the diagnostics and exits 0. Missing browser tooling is also reported as an unsuccessful comparison.

When another build command changes the publication after `guide_site`, save the model during guide generation and run the
overlay once after that command. `--model-output FILE` (`guide_site(..., model_output=FILE)`) writes the model HTML from the
same processed spec used for the page, after feature discovery, generated tabs, runbook execution and home-screen processing.
It opens no browser. The model remains the guide's structural template; it does not copy the full contents of every tab.
Keep this reference outside the public tree so a later build cannot replace it along with `guide.page.json`.

```sh
python -m pysaiyanweboo --page docs/guide.page.toon --site build/site/guide \
  --overlay-root build/site --model-output build/reference/guide-model.html
# Run the repository's additional build command here.
python -m pysaiyanweboo --overlay-model build/reference/guide-model.html \
  --site build/site/guide --overlay-root build/site --overlay strict --output-dir build/overlay
```

The second command needs the same Playwright, Chromium and BrowserTestKit tooling as the combined command above. It reads
the saved model and the existing `index.html`, and calls `guide_overlay(model_html, Path(index), site_root=..., output_dir=...)`.
It does not regenerate the guide, rerun runbook commands or replace published assets. `guide_overlay` shares the report writer
with the existing `guide_site(..., overlay=...)` path and uses `page_overlay` for the browser comparison. Missing or empty
model files, missing `index.html`, generation options mixed into `--overlay-model`, and model or evidence paths inside the
public tree are usage errors in either mode. `--overlay strict` fails on findings; `--overlay report` retains them and exits 0.

For a hosted guide, `--hosted-modules` publishes the runbook modules under `vendor/pswb/js/` next to the HTML and imports them from there. Set `guide_hosted_modules: true` on the shared Pages workflow for the same output in CI.
📲 `--home-screen DIR` (`home_screen(spec, DIR)`) makes the spec's icon into square, opaque `icon-180/192/512.png` and a `manifest.webmanifest` next to the page, and writes the spec back with `home` — the short name, the source's SHA-256 and each size as Base64 (a cache Python reads without decoding again) — so "Add to Home Screen" and shortcuts show the repository's own icon (iOS: `apple-touch-icon` 180 px · Android / desktop: the manifest). No Pillow: nearest-neighbour scaling keeps pixel icons crisp.

🧰 With the way back, `--repository` now gives the page the header, side and foot every page of the site carries, so a repository's
guide looks and moves like the portfolio's pages: 📟 a board that says what the page is (its description, else a line any page can
carry) and where the links lead, 🫧 the round face that follows the pointer, then 🔗 ⭐ ⚙️ 🏠 on every page: 🔗 holds where the site
leads (🐙 the repository, a link emoji of the page is a row of it), and 🏠 offers the top and what else helps (a guide's: 🏠 the
portfolio, 🧰 ツール (tools), 🗂️ its projects; `home` as 1..8 `{label, href}`, the first the top; one place stays a plain 🏠 link). The side
holds 🗒️ where the page is and its contents (each h2, and each h3–h4 the page gave an id, indented; a preview frame's headings with an id too, read again as 🗒️ opens), 📂 💾 📋, 🚪 where the page points outside itself (the papers and OSS it cites, read from its own
links by `page_doors`, so a link added to the page is a door, then 📜 the OSS a site names in `add_site_chrome(site={"doors": …})`, as MAKIMONO's `oss()` lists them — a guide's are `repository_oss(root)`: what its `vendor.lock.json` pins and its `package-lock.json` locks, each its name and where it is developed (an npm package's repository on any git host, else its homepage; one that names neither is left out). The menu reserves space for these explicit rows within its 32-link limit) and ⋯, and the foot 📌 this page with 📦 its size. ⭐, 🌐 and 🎨 are kept per origin, so
the guides and the portfolio share them. `add_back_nav(page, back, chrome=True)` and `add_site_chrome(page, links, title="GUIDE", site=None, views=None)` (a site of its own says its 🏠, emoji, board lines, names, 🚪 and foot in `site`, and on each of its pages `here`, which of 🚪's pages it is; what the page declares is placed; `board_sentences` reads a description as the board does) give
them to a page built some other way; a page that has them keeps them, and without `chrome` the page is what it was.

💾 is on every page: this page as a file, made in the page and sent nowhere. 📝 Markdown is what the view shows
(`pageMarkdown`: headings, lists, GFM tables, code fences, links, math and figures by their text or label; hidden parts and the
chrome are left out), 🌐 HTML is the page itself with a `<base>`, and 🧾 JSON (`pswb-page-save/1`) holds the Markdown and, on a site
with a `spell`, the registered keys (of the groups ticked in ⚙️'s 📜). 📂 (the menu beside 💾) takes a saved JSON back
under the same rules as 🔮 (same scope, registered keys only, all or nothing, then a reload). A page adds formats of its own with
`save` rows (`{"label": "🎼 MIDI", "key": "midi"}`; it answers `ui-chrome-action`), a screen's view with its own `save`, and a 💾
that a page listed among `tools` joins the same menu. A row keyed `markdown`, `html` or `json` stands in for the chrome's.
A host or an individual view can declare `page_formats: []` to suppress generic page snapshots and their JSON restore,
or a subset of `markdown`, `html`, `json` when a page snapshot is intentional. The settings spell stays in ⚙️ and is not
included in artifact-mode exports (including page-derived formats). A page or view can declare
`artifact_spell: {"scope": "adventure", "keys": ["world:hero", "world:state"]}` in its chrome rows.
📜 then appears only in that artifact's 💾 menu (write) and 📂 menu (cast), using the existing spell codec and
registered-key restoration. A different scope or an unregistered key is rejected before changing storage.
Different scopes must have disjoint keys; views may intentionally share the same artifact scope with exactly the same
key set (e.g. worlds sharing a hero). Site settings remain separate, and changing views removes the previous
artifact's actions and invalidates pending artifact restoration. Other document or native export formats do not
implicitly carry the spell. `open` rows declare native input actions (camera, clipboard); `save` rows declare
native output actions, including Base64. A row with `native: True` sends only key, title and saved directly, without
reading the DOM or serializing settings. The image/slide workbench derives those rows from its existing toolbar and hides
its duplicate import/export controls only when hosted.
The existing `workbench_pages(shell, presets, layout=...)` can also accept an authored layout mapping (for example from TOON).
The optional whole-workbench `design_presets` may add the closed `--ui-workbench-rail` variable to **every** preset:
`0px` keeps the existing layout, `400px` uses the existing toolbar groups as cards with a fixed desktop side rail.
The latter stacks the same stage, page grid and controls vertically at 960px or narrower; no model, editor, export or DOM
controller is added. Two-variable designs (gap and padding only) retain their current output.

`page` orders `canvas,deck`; `deck` orders `library,editor,pager,status,toolbar,paste,pixel`; `toolbar` orders the groups of
`workbench_toolbar()`. Each list must contain every existing name exactly once. Reordering does not add markup or action handlers;
the canvas and its alternate grid are kept together, and the toolbar's layers, pages and inspector keep their owning group.
Omit `layout` for the original layout. The shared header rows, file/model data, CSP and editor assets remain the same.

For related tools on a single screen, pass `groups=[("document", "convert"), ("image", "gif")]` to
`component_parts("views", ...)`. Each group uses the existing `view_tabs` links; only its active tab strip is shown.
The first view is the group's Door-to-Door destination when the other members have no individual Door row.
The selected hash switches the whole lazy work area and its chrome rows, not just the tab highlight.
No second routing table, nested view engine or new HTML entrance is needed.

📂 is the other way: what a page takes in. A page's own way in and out moves into the header without a row being declared:
a file input it marks `data-chrome-io="🖼 画像"` is listed in 📂, and any other control so marked (a save link, a download
button) in 💾, while that page or view shows; the page's own control is put out of sight, and the row works it (the chosen
files are given to the input, whose `change` the page hears as ever; the save control is pressed). The page's script does not
change, and with no header it keeps its controls. A 💾 row is there only while its control could be used; 📂 shows only while
it has a row. The GIF maker and the HTML import mark theirs.

📋 Copies have their own menu beside 💾, the same way 📂 💾 take a page's files. ⋯ holds what this screen does: 🔝 🔚 ↔️, 📌 this page
(its ⭐), 🖨️ print, ⛶ full screen and 📲 the device's share sheet where the browser has them, then 📤 copy the address, copy a quote,
post it on X, then the page's own rows; so the side reads 🗒️ 📂 💾 📋 🚪 ❓ 💡 ⋯ (🚪 where the page cites something). A page marks
`data-chrome-copy="label"` on what it copies:

- 📝 a `<textarea>` or `<pre>`: the row copies its live value or text with `ui.js`'s `copyText`; the source stays visible;
- 🔗 a link: it leaves the page for a row that opens it as the page did (🔗) and copies its address (📋 beside it);
- 🔘 a button (the page works out what to copy, as a map's point link): it leaves the page and its row presses it;
- 👯 `data-chrome-twin` puts out of sight a page control that a row already does (a "copy the address" button beside its link).

🕘 Below the rows, every text the page copied with `copyText` (which says `pswb-copied` on its document, framed views too) and
what was typed into a text field when it changes (not the chrome's own, a read-only one, one marked `data-chrome-private`, or one whose
`autocomplete` says it is a password, a one-time code or a card; a bare `autocomplete="off"` only turns suggestions off and is kept), newest first under `session_clip_save`'s rules (30 texts, 100,000 characters each, a repeat moves to the top): press one to
copy it again, 🧹 forgets them. Hidden or disabled sources are not listed, and other elements (including password inputs)
are not accepted. It is kept in this browser (keeper): a reload or another page of the site keeps it, 🧹 lets it go,
and nothing is sent. The coordinate tool (open
links, point link, share text) marks its own.

🧱 Such a row hears what is shown with its key: `ui-chrome-action`'s detail carries `title`, `saved`, `markdown` (the
Markdown file without its title line) and `blocks`, that Markdown read into plain words (`markdownBlocks`; Python's
`markdown_blocks` is the reference): `heading`, `text`, `quote`, `item`, `table`, `code`, `rule`. So whoever owns a
format only writes that format. Office files (docx, pptx, xlsx) and audio are not made by the chrome: a Word, an Excel
or a PowerPoint file is Ironmate's (`ironlib.page_ooxml.page_file(kind, blocks, title, saved)`), asked by the page or
its host when its row is pressed.

⚙️ holds what every page shares: ⏯️ stop the board, 🌐 the language (11), 🎨 the colors (the page's own, or one of the themes for
every page of the origin), then the rows a page adds (another layout, a mode). A site can opt in to 📜 復活の呪文 with a
`spell` spec (on `chrome_html` or in `add_site_chrome`'s `site`): `{"scope": "project-id", "keys": ["ui-world:village"]}`.
Choose a scope unique to the site, and register only the exact keys it intends to transfer. Shared settings such as language and
theme are included only when explicitly registered; other Pages projects on the same origin may have their own data. 📜 exports
registered values as a spell in the selected alphabet (`save_state(text, kinds)` reads `{"📜": {key: value}, "scope": "project-id"}`).
🔮 rejects a different scope or any unregistered key before changing storage, rolls back any successful writes on failure, and
reloads only on success. A spell that is not one of these is refused (⚠️): nothing is passed on to the page.

`keys` can also be groups, `{"🎨 設定": ["pswb-theme"], "📝 下書き": ["pswb-drafts:my-site*"], "📋 コピー履歴": ["pswb-clip"]}`: each is a ☑️ (those in
`private` start unticked), a key ending in `*` is every key that starts so, and `without: ["🎙️ 録音"]` names what never travels. With
`module`, the address of a module the site joins (`drawQR([[text, mode], …])` → SVG or null, `readQR`, `zlibSync`, `unzlibSync`: MAKIMONO's `qr`,
drawn by DRAgoWing's `QR_SVG_JS`), 🔳 shows the ticked groups as **one**
QR code: the page's address, `#spell=` and the spell in digits, so a phone's camera app opens the site on it (a browser never sends what
follows `#`). The default QR output remains legacy digits. Selecting **Digits (v2, checked)** explicitly emits `#spell=v2:<digit-count>:<digits>`; the version/count stay in the Byte segment and the legacy digits plus one Damm check digit use Numeric mode. Both old addresses and explicit v2 are readable; a malformed v2 envelope is never retried as legacy. 📷 reads a code with the camera (asked for at the press, stopped once read), 🖼️ from a photo or from 💾's file; every picture stays
in the page. Whatever was read waits in the box and changes nothing before 🔮. Groups are added in their order while one code holds
them (up to about 2.9 KB deflated); the rest is named beside 🚫, and 💾 takes everything. When the module also exports `dictionary`, a
string of what such saves often hold, spells are deflated with it and come out at about half; keep that string as it is for good, since a
spell written with another one cannot be read. 🌐 changes every word these parts put on the page —
the chrome's tooltips, the board's "in N min", 🫧, the foot's 🚪 and 📦, the way back's ポートフォリオ and GitHub リポジトリ (catalogue
words, found by their words) and the stand-in line of a page that says nothing of itself — and every word this module writes into the page's
own body, found by its words (a format such as `⌨️ x.py · 全 3 コマンド` by its shape): a runbook's labels, states, 🤖 and copy messages,
🧩 the full list's titles and headers, and the tabs and headings every guide shares (🧩 機能一覧 🔬 検証ガイド / 検証結果 🎞 GIF デモ 🔗 リンク 📥 取得
▶️ 実行 🐍 Python から呼ぶ). A page carries only the words it holds (`add_part` keeps them, whoever adds the chrome). A site's own names
join them through the chrome's `words` (`{"GIF工房": ["GIF studio", …]}`, the ten other languages in order): on the board, in 🗒️ and 🚪,
on a card, alone or with an emoji or an arrow around them.
`shell_js(words, page)` is the script a world's shell and the chrome share (the catalogue, 🌐 `addWords` `sayIn` `sayAround`, the
board, the menus, the cache): `chrome.js` builds on it, and a world's script starts with it, so a word is written once. A path of
names (`🌍 村 › 🌲 森`) reads name by name. The page's own words stay as written (the browser's own translate
reads them) and `<html lang>` says their language (`page_language` of what the page says of itself: its name and description, not a table of English docstrings). A door relabels its pull-down; a page of its own hears `ui-lang`
on `document`. The browser tests switch all eleven languages and fail on any word of these parts left behind, on the chrome and on a
guide with a runbook and the full list.

![🧰 site chrome on a guide page: the board, 🫧, 🗒️ the page's sections, 🚪 the foot](docs/evidence/site-chrome.gif)
![🌐 ⚙️ open, language by language: the board, 🎨, the door's 📌 (current) follow](docs/evidence/site-chrome-languages.gif)

🧩 `--features FILE` (`add_features(spec, FILE)`, repeatable) puts the full list at the top of the 🧩 機能一覧 tab — one tab, above the hand-written highlights: ⌨️ every argparse command with its help and options (the file runs only up to its first `parse_args`, nothing after it) and 🐍 every name in `__all__` — or, without it, each public function and class — with the first line of its docstring (read without importing). The list comes from the code at build time, so it never misses a command or a function; a hand-written 🧩 機能一覧 that already names everything gets no full list, each file keeps its own sections (titled with its name and 全 N: several `--features` add up in order, a second run replaces only that file's, in place), and a file that cannot start keeps its 🐍 list.

For an explicit inventory, run `--page docs/guide.page.toon --features-config docs/guide.features.json` from the checkout root. Give the config a JSON array of source objects. This example includes the root parser, a dispatched command, a wrapper backed by a separate API source, and an API-only source.

```json
[
  {"source": "example.py", "cli": [[], ["share"]], "namespaces": true},
  {"source": "pkg/graphs.py", "entry": "tools/graphs.py", "cli": [[]]},
  {"source": "pkg/readers.py"}
]
```

Omit `cli` for an API-only source. `namespaces` includes public members declared as keyword arguments to `SimpleNamespace`. CLI probes stop before argparse consumes arguments. Keep parser setup independent of command execution, and make any dependencies needed to reach the parser available in the renderer's environment. A missing parser, startup failure, or timeout fails an explicitly configured build. The single-file `--features` mode can still show the API when its CLI cannot start.

🎞️ `gif.js` (`UiGif`) turns canvas frames into one animated GIF89a with no dependency: the browser decodes, resizes, zooms and
captions the images it is given (`Composer`), and the module adds only what browsers lack — a bucket histogram while frames arrive,
one global palette (exact for at most 255 distinct RGB colours when the selected palette fits them, else bucket median cut + refinement), each frame as its tight changed rectangle (transparent where
unchanged when that is smaller), 12-bit LZW, delays ≥ 2 cs on the real timeline, and a byte budget (`maxBytes`: fewer colours, then
fewer burst frames). RGB changes are compared before quantization; input alpha is ignored, so composite onto the desired
background first. Exact colours are not promised when a smaller palette or budget requires quantization. Delays use centiseconds,
rounded on the timeline with a 20 ms minimum per displayed state; shorter inputs can lengthen playback. Holds over 655350 ms
split into repeated GIF images without losing duration (`report.frames` counts these physical images).
`maxBytes` is a best-effort encoded-byte target, not a memory limit or hard output cap: colours halve down to 16 (or start lower
if requested), then grouped bursts keep every 2nd, 4th or 8th state plus their endpoints. Dropped states donate their time to
retained states. If none fits, the smallest attempt is returned with `report.overBudget: true`; callers requiring a hard cap must
check that flag before saving. Timing continuation images also count toward this budget. Non-finite or unsafe-integer centisecond durations are rejected;
very long finite recordings can still require substantial memory and output.
`gif_recorder_document()` is the blank page a browser driver opens to use it — screenshots go in once, the GIF
comes out once; BrowserTestKit's `evidence_gif.py` is that driver. The encoder (`UiGif.Encoder`) also runs in Node from the file
`--site` writes; `tests/test_media.py` runs it in Node and reads every GIF back in Python (its own block walk, Pillow's LZW), `GifBrowserTests` in each engine with Pillow.

GIF input: `UiGif.readGifFrames(blob, visit, limits)` uses the native secure-context `ImageDecoder` to visit full composited
frames in source order (the visitor borrows the VideoFrame until its callback returns). The maker accepts mixed GIFs and stills,
retains the decoder's per-frame durations for animated GIFs, and applies the chosen still delay to stills or a single-frame GIF.
Forward/reverse/pingpong act on the flattened frame sequence, keeping each state's duration. The existing Composer/Encoder
composites alpha onto its background, merges identical rendered states, quantizes if required, and rounds delays (20 ms minimum);
this is not a lossless GIF copy or a preservation of the input's loop count. Other formats still use the single-bitmap path.
If GIF decoding is not supported, the maker reports an error rather than quietly reading just the first frame.
The maker bounds the selection to 32 MiB, 256 input frames, 64 million decoded source pixels (GIF checked before frame decoding;
other image dimensions checked after bitmap creation), and 32 million prepared output pixels before ordering. No new runtime
dependency or independent GIF decoder is needed.

🎞 `gif_maker_html()` is the same encoder for people: 📂 pick images → 📐 size / ⏱ delay / 🏷 file-name captions → ▶ one looping GIF
in the page → ⬇ save; nothing leaves the browser (gif.js's `UiGif.bindMaker` binds it). `gif_maker_html(text_labels=True)` adds words to the icon-only native input labels without changing the encoder or IDs.
`gif_maker_document()` is a page of one
(the portfolio's 🎞 GIF工房). 🔁 Its order control plays the pictures forward, in reverse or there and back (pingpong); `gif_frame_order(n, order)` and gif.js's `frameOrder` give the indices, and `btklib.gif_recorder.encode_gif(shots, order=)` does the same for recordings (#269 idea B). 👆 One pointer overlay goes over every frame with its hotspot on X %, Y % of the picture: its asset is any picture, SVG or text (`UiGif.pointerAsset({image | svg | text | preset, hotspot, size, x, y})`), and the finger emoji, the arrow and the callout with its words are only presets (`UiGif.POINTERS`), next to the visitor's own picture. 📱 `home_label(page, label, icon=, touch_icon=)` names any page's home-screen shortcut (a long title
is cut off under the icon) and swaps its icons, for pages other generators made.

<img src="docs/demo/page-gif-maker.gif" width="240" alt="GIF工房 on a phone: two images picked, a size, a delay and file-name captions, then one looping GIF to save">

🧩 `parts_document()` (`examples/parts.html`, `--parts`) is the regression baseline: every block of the `page` example under every
theme (`PARTS_THEMES`, plus a `--brand`), each in its own sandboxed frame with the layout radios inside. BrowserTestKit
records it in this repository's GIF evidence; a consumer compares its own page against the frame that uses its theme.

The core also carries `@media print` (white page, `.ui-no-print` / `.ui-print-only`), `prefers-reduced-motion` (animations and
transitions off) and `theme="auto"` (the dark modern palette, or github-like when the browser prefers light).

🏷️ The Pages build line is assembled and shown here too: `build_meta(gh_identity.checkout_head(root), status=gh_identity.git_status(root), version=..., ignore=("_site",))`
returns the flat `version` / `sha` / `shortSha` / `ref` / `committedAt` / `subject` / `commitUrl` / `dirty` record (identity only from
the checkout, never from Actions refs; an unobserved or truncated status is `dirty: null`, never clean), and `build_meta_html(meta)`
renders it as one `<p id="build-meta" class="ui-muted">` line. Consumers (markdown, MAKIMONO) collect with gh_identity and write the record
as `build_meta.json` themselves.

🩺 The repository-diagnostics page itself is one function: `pswlib.diagnostics.repository_diagnostics_page("owner/repo")`
returns the self-contained HTML (bundled CSS and `repository-diagnostics.js` embedded, nothing from a CDN) that
reads `./repository-diagnostics.json` next to it via `RepositoryDiagnostics.mount`. Consumers (markdown,
ascii_artist, MAKIMONO) write their own JSON/JSONL with gh_identity and call this for the page, pinning
this repository as a git dependency (`uv lock --upgrade-package pysaiyanweboo` to move the pin).
They remain optional browser utilities under the lightweight JS bar in
[docs/lightweight-js.md](docs/lightweight-js.md). Python cannot replace
browser-side interaction merely by generating HTML. Live DOM checks of published
pages stay on an agent `/js` lane documented there. The wrapper preserves the v1
classes and theme attributes without changing those existing assets.

See [Pages ownership and execution](docs/pages-ownership.md) for the separation
between static discovery and execution evidence.

### Single-file embedded ES modules (experimental)

The browser modules (`ui.js` and the rest) are Python data inside `pswlib/`; `python -S pysaiyanweboo.py --site DIR` writes them under `DIR/js/`.
No npm, pip dependencies or runtime download is needed. JavaScript remains opt-in.

```sh
printf 'Hello' | python -S pysaiyanweboo.py --embed-ui > demo.html
python -S -c 'from pswlib.page import render_document; print(render_document("Hello", embedded_modules=("ui.js",)))' > demo.html
```

The output HTML contains the ES module body. The module exports `setText`,
`prettyJson` and `copyText`; embedding it alone does not invoke them.
The same Python file exposes `module_asset("ui.js")`, returning bytes and
`text/javascript; charset=utf-8` for caller-owned HTTP routing. The Python
wrapper does **not** run a web server. To avoid inline code, use
`module_mode="data"` for a base64 data URL, with a CSP that explicitly permits
`data:` scripts. Data URLs do not support relative module imports.

Inline modules need an appropriate CSP nonce or hash (or a relaxed policy).
`module_nonce="..."` supplies a caller-generated nonce;
`module_csp_hash(EMBEDDED_UI_JS)` gives the CSP hash expression.
Do not generate a static, predictable nonce as a security measure.
These modes are not a JS sanitizer: source must be trusted and audited.
Module bodies containing HTML `</script>` terminators are rejected.

**Deployment comparison:** existing local module `src` references require a
separate served JS file; embedded inline/data mode creates one HTML artifact;
`module_asset` allows a single Python source to serve a separate JS response.
CDN dependencies stay a deliberate consumer choice. Local module `scripts=` and
`shared_scripts()` reject remote URLs. See
[docs/lightweight-js.md](docs/lightweight-js.md).

Plotly figure JSON is mounted through the existing `pswlib.browser.mount_html()`
and MAKIMONO's `renderFigure` export. The caller supplies the local module path,
figure dimensions, fonts and configuration; PSWB only composes the HTML and
module call. See the [figure mounting example](docs/lightweight-js.md#figure-json-with-caller-supplied-browser-modules).

Run `python -m unittest tests.test_embedded_modules -v` or `uv run pytest`. Browser
verification should check the resulting module in Chromium under the chosen CSP;
unit tests alone do not establish browser execution.

### Common controls in one line

`button`, `select`, `input_field`, `textarea`, `checkbox`, `badge`, `card`, `details`, and
`section_browser` now emit labeled native controls and components from Python. A local,
explicitly loaded `controls.js` binds section selection to text output; native
controls and disclosure work without JS. See [one-liners and the Markdown
boundary](docs/python-controls.md).

### Components from Python, in this repository or another

`COMPONENTS` names every component that has an HTML builder, a stylesheet and a module (`dial`, `seed-dial`, `seed-roll`, `theme-switch`, `labels-switch`, `toolbar`, `coordinates`,
`door`, `playground`, `screens`, `patterns`, `imagestudio`, `shelf`, `tempclip`, `source`, `chat`, `curl`, `showcase`,
`front`, `repository-diagnostics`, `table`, `steps`, `scroll`, `stage`, `status`, `pager`, `chrome`, `tabs`; `components()` lists them as data), and two calls wrap them:

```python
import pswlib.components                        # in another repository: pinned by commit in pyproject.toml (uv)
parts = pswlib.components.component_parts("dial", "volume", maximum=11, label="Volume")   # {"html", "css", "js"}: place them where your page wants them
page = pswlib.components.component_document("dial", "volume", maximum=11, document_title="Volume")  # or one single-file page: bundled_css() + the stylesheet, the HTML, the module inline
```

`parts["css"]` is what the component needs beyond `bundled_css()`; `parts["js"]` is the module source, which binds its own elements when the page loads it
(`[data-ui-dial]`, `[data-ui-door]`, …), so a page lists it once with `module_script()` or `render_document(embedded_modules=...)`. A spec goes first for the
components that take one (`door`, `source`, `showcase`); keyword arguments reach the builder (`heading_level=`, a dial's `minimum=`/`maximum=`/`step=`).
From Node or a shell, the same calls by name: `python -S pysaiyanweboo.py --component dial --set name=volume --set maximum=11 --part json` prints the three as
JSON (`--part page|html|css|js|json`, `--spec FILE` or `--spec -` for a spec, `--set KEY=VALUE` with JSON values, `--component list` for the table);
from Node, `require("./vendor/py_launch.cjs").run("vendor/pysaiyanweboo.py", ["--component", ...], {noSite: true}).stdout`.

🐍 `pylab` is the desk of a Python lab: Pyodide runs a module in the shared room (`async-task.js`'s `pythonRoom`) beside the files of a JSON
`{file: text}` (`sources`), and each call — `load(text)`, `tick(n)`, `reset()`, `view(dims, focus)`, `retune(index, value)`, `pick(seed)`,
`stimulate(item, 1)` — answers one JSON (`figures` for Plotly, `status`, `details`, `items`, `focus`, `knobs`, `text`) that the page draws: 📚 presets,
📜 the definition (typed or 📂 a file), ▶️ ⏭ 🔄 🎲 ⚡ 🧊 (`actions` picks them), 📊 one display per item that says what it holds (`[value, label, shown]`) and 🎛 one input per knob,
both on one grid of equal cells (a case with more tanks or pipes adds cells, not a layout). Calls go one at a time (`aria-busy` while any
waits); ▶️ does not tick while the lab is hidden. The module is the lab (github.io's 🌊 flow lab: FFSS's engine with DRAgoWing's figures):
`component_parts("pylab", sources="python.json", module="flow_lab", pyodide="https://cdn.jsdelivr.net/npm/pyodide@…/full/", renderer="./vendor/plotly.js", renderer_options={"inheritTheme": True}, presets=[…])`.
The caller serves the MAKIMONO-built renderer (`plotly.js`, the official full Plotly.js bundle, minified) and chooses its options. PSWB passes each figure and the same JSON options to the module's
`renderFigure(root, figure, options)` export. It has no Plotly CDN URL, classic script loader, global runtime or library-specific layout adapter.
The existing task boundary cancels pending imports and rendering when the page is left; late work cannot replace the next experiment's nodes.

💬 `chat` is a log of bubbles, a box that sends on Enter (Shift+Enter: a new line; never while an IME composes), chips that send their text and 😀＋ emoji
reactions on every bubble. The answer is the page's own: `pswbChat.bindChat(document, {respond})[0]` gives the controller (`say`, `bubble`, `ready`,
`status`, `react`), and `respond(text, reply)` returns trusted HTML or writes through `reply.text()` / `reply.html()` while it streams.
⏳ `status(text, part)` shows a gauge under the line while something loads: `{value, max}` says how far, `{}` only that it is at work (no made-up
percentage), and `status(text)` takes the gauge away. The gauge is the shared progress bar (`progress_html`'s look, busy.css); the status line is its label. Reactions stay in
the page (`chat_react` in Python is the rule, `chatReact` in chat.js its twin) and every change is a `ui-chat-react` event, for a relay to share.
🔗 `chat_html(share=True)`: your bubbles get 🔗, which puts the link to that message in the address bar and on the clipboard (✅, or 📋 where copying is
refused) with a `ui-chat-link` event, and a page opened as `chat_link("chat.html", "/onto ギター")` (`chat.html#%2Fonto%20…`, `chatLink` in chat.js) sends
the message once, when the bot is in (`ready()` with a `respond`).
💾 `chat_html(keep=True)`: the conversation is kept in this browser the way the journal keeps its entries (keeper `ui-chat:CHAT_ID`,
`{"version": 1, "messages": [...]}`, best effort) and comes back on a reload. Each message is `{"who": "you" | "bot", "text", "at"}`, `at` the exact
moment as `toISOString` writes it (`chat_message` in Python, `chatMessage` in chat.js); an answer is kept once it is done, as its text. ↓ JSON
(`{"kind": "ui-chat", "id", "version": 1, "exported_at", "messages"}`) and ↓ Markdown (`chat_markdown`, `chatMarkdown`: each message in a backtick fence longer than any run of backticks in it, so a message never becomes Markdown structure) download it through
records.js's `downloadText`, and 🗑️ (pressed twice) forgets it (an answer still on its way is dropped). A stored value that cannot be read says ⚠️ and is written over by the next message;
storage that is off, full or private keeps nothing and says ⚠️ (↓ JSON still works). Off by default.

🔊 `chrome_html({"tools": {"🔊": {"label": "読み上げ", "label_en": "Read aloud", "read": "./voice.mjs"}}})` reads the page aloud. One press starts from the
first text on the screen, marks the text being read and keeps it in view; 📍 (from what is on the screen now) ⏮ ⏯ ⏭ ⏹ stay in a bar at the foot of the screen, 🙊 counts what could not be read, ⚠️ says a voice did not load or play
(▶️ tries again). It reads what is shown, sentence by sentence, a `<ruby>` by its reading; code, `<small>`, buttons, `aria-hidden` and closed `<details>` are left out.
`read` is an ES module with `speak(paragraphs, {skip})` (MAKIMONO's `voice_module()`: Japanese), fetched on the first press and not before. A page in another
language is the browser's `speechSynthesis`, only with a voice on the device.

🐍 `chat_html(python={"runtime", "sources", "module", "setup", "reply", "warm"})`: a Python module answers, in the shared room, with no script
on the page. Each message goes to `reply` (default `"reply"`), with `chat.context()` as keyword arguments when the page sets one; `chat.python(name,
args, kwargs)` calls any other function (a page with its own `respond`, `reply: None`, routes with it). `setup` runs once after the import, a
`{"url": …}` in it arrives absolute, and a str it returns follows the version on the status line: ⏳ 🐍 (a gauge with no number), ✅ 🐍 3.x · …, or
⚠️ 🐍 … when the worker is lost — then 📤 starts a new one. `warm` is how early it starts: `"open"` (the chat opens or its box is touched),
`"hover"` (default: also a hand near 💬, the box or a link to it), `"idle"` (also when the page is idle) or `"now"`; hover and idle wait on a
data saver or a 2G line. 📤 waits until Python is in.
🔥 `chat.warm({ask, run})`: what is heavy (a model's weights) can start before the first question, only with a yes — the first time the chat
opens, a bot bubble asks `ask` with 🔥 温める / あとで (the box takes text meanwhile); 🔥 runs `run()`, あとで takes it away for the page. `local-model.js`'s `warm(messages, show, tools)`
is such a run: the weights, then one token of the messages a question would send, so the first question reads only what is new (a question
asked meanwhile waits for it).
🧠 `createLocalModel(runtime, {nCtx, memory, leanGb, refuseGb, judge})` guards memory before it reads weights: `memory()` (default
`deviceMemoryGb()`: the smaller available estimate from the `navigator.deviceMemory` bucket and the JS heap limit, rounded only toward a lower positive estimate, except desktop Chrome's 4 GiB ceiling within 256 KiB) below `leanGb` (4 GiB) reads `runtime.lite`
when configured. Half of `nCtx` (2048 tokens) applies only when the same full weights stay loaded on a lean device, so 🔧 tools stay off. A lighter GGUF keeps `nCtx` (halving 2048 to 1024 tokens would drop a ~1349-token prompt). Below `refuseGb` (1 GiB) or when neither estimate is available (as on Safari),
only an explicitly configured `runtime.lite` can load; otherwise no answer model loads. `plan()` says what the next load would read (`{level: "full" | "lean" | "none", gb, model, n_ctx}`). ⚖️ `judge`
(a `createNliJudge()`) starts with the weights (on a lean device once they are in; if known memory refuses the LLM, the judge alone).
With unknown memory and no lite model neither starts. `nCtx` must be an integer >= 2 (tokens); tools need a full plan and at least 2048 loaded tokens.
`unload("llm")` releases only the answer engine, `unload("nli")` closes only the judge, and `unload()` releases both.
A selectively closed judge is not awakened by a pending LLM load. Page departure cancels a loading engine or releases idle models;
active LLM inference is not interrupted. No added Safari package: unobserved memory remains conservative; actual Safari/WASM behaviour is unverified.

![🐍 a chat that Python answers: nothing loads until a hand comes near, then ⏳ 🐍 and ✅ 🐍; a message with the page's context; a lost worker says ⚠️ and ➤ starts it again; the header's 💬 starts it when it opens](docs/evidence/component-chat-python.gif)
Publish `nli-judge.js` alongside `async-task.js` for opt-in local entailment scoring in chat.
`createNliJudge().score(question, hypotheses)` accepts a map of family names to hypothesis text and returns entailment probabilities.
The first nonempty request (or `warm()`, the weights alone) loads the multilingual MiniLMv2-L6 model in a worker. Call `close()` when the page is released.
🗜️ `createNliJudge({dtype, source})`: `"q8"` (default, 107 MB, fixed community export) or `"fp32"` (428 MB, pinned original export).
`source: "community"` with fp32 gives the same repository revision as q8 for a controlled comparison.
The pinned community revision also supplies experimental `int8`, `uint8`, `fp16`, `q4`, `bnb4`, `q4f16`; file presence does not guarantee WASM support.
q8 and int8 are byte-identical at this revision. None of the experimental candidates is selected implicitly or silently falls back to fp32.


🧩 `add_part(page, parts, at="top" | "bottom", scope=".root")` puts a component on a page that is already built: the HTML after `<body>` or at its end,
the stylesheet in `<head>`, the module last, once (run it twice, it is added once). A page that does not carry this module's tokens (another repository's
own sheet) gets them under `scope`, with the rules out of `@layer` so its own plain rules do not outrank them; a page whose Content-Security-Policy lists
its scripts or styles without `'unsafe-inline'` gets the two hashes added to that list, nothing wider.

| | |
|---|---|
| 🧰 `chrome` | `chrome_html({"id", "lang", "board", "home", "places", "tools", "settings", "screen"})`: the header and side of a page that is not a world. 📟 a board (title, a scrolling line, the clock `hh:mm:ss`, "in N min"), 🏠, ⭐ starred places of every page that shares the id (a page stars its own places too, a world's spots or a map's pins: `ui-chrome-fav` `{href, label, on, managed?}` adds or drops one, a path on the site or `https://` only. ⭐ shows the latest 32 saved entries. A star button removal emits `ui-chrome-fav-remove` `{id, href}` with the chrome ID and normalized URL. With `managed: true`, removals are remembered across pages and replayed when the owning page next publishes the entry. The owner clears its own favorite and acknowledges with `on: false, managed: true`), ⚙️ (⏯️ stops the board, 🌐 every word the chrome brings in 11 languages, 🎨 the colors, opt-in 📜 復活の呪文 of keys registered by this site, the one way they travel: a spell it cannot read is refused), 🗒️ this page (itself 📍, its `h2`, the rows it gives; on a screen of views, the view that shows — `ui-chrome-view` `{name, root}` — under its own `#name` and its own `h2`, a section without an id becoming `#<view>-part-N`, which ⭐ and links open through `#<view>`; once bound it says `ui-chrome-ready`, and a screen that already showed its view says it again), ⋯ (⬆️ ⬇️) and up to 8 emoji of the page's own (`href`, `links`, `body`, in the head or the side). A row is `{label, href}`, `{label, key}` or `{label, key, options}`: a key row is an action, the chrome sends `ui-chrome-action` (`detail.key`) and the page answers, so one 💾 can offer every format it saves; an `options` row is a pull-down beside 🌐 and 🎨 (`detail.value` too; the page sets `[data-chrome-choice=key]` to what is in effect, such as a notation); a page declares its rows once (`chrome_rows_script`, read by `chrome_rows_of`) and a host places them with `chrome_hosting(spec, page, views)`: its own rows from the start, and on a screen of panels each view's rows while it shows (`ui-chrome-view` with the panel or the framed document, which also gets its keys), hiding what they `replaces`; a view that holds PySaiyanWeBoo's 💻 ⇄ 📱 switch gets its ⋯ row without declaring it, and a framed view follows ⚙️ 🎨; `settings` and `screen` are rows the page adds to ⚙️ (another layout, a mode) and ⋯ (a temporary shelf). A settings row `{"label", "key", "on": true}` is a switch for what is only on or off, listed under the header's own 🔘 button beside ⭐ and ⚙️ (it shows while there is one): the header keeps it, says it on `<html>` as `data-ui-off` / `data-ui-on` (the keys; a framed view hears it too) so CSS alone can follow, and sends `ui-chrome-action` with `value` `"on"` or `"off"` (a page whose switch is more than the press says what is in effect with `ui-chrome-switch`, the same `detail`); a switch may carry `icon`, a pixel grid (`ironmate-pixel-grid/1`, 8 to 16 dots a side) drawn before its track in place of its emoji; where a view holds 💻 ⇄ 📱 (`labels_switch_html`) or a screen design's labels (`design_label_attrs`), 🔘 brings 🔤 テキスト風 on its own: on shows words everywhere, off shows icons, or what the screen design says; `add_site_chrome`'s `site["settings"]` gives every page of a site the same switch. ⭐, 🌐 and the switches are kept in this browser; nothing is sent |
| 🧰 `views` | `views_html([{"source", "document", "name", "title", "about", "framed", "repository"}, …], at="tools/index.html", site=…, home={"title", "heading", "about"}, reserved=…)`: one page of many views. 🏠 `#home` lists them, `#name` shows one, `#section` opens the view that holds it. A view is an inert `<template>` until first opened, then its scripts run in the page's order; 💤 a view not shown is `hidden` and `inert`, its styles off, its dialogs and popovers closed, its audio and video paused, and a framed one goes back to its `<template>` (its frame unloads until it shows again); ♻️ a joined one leaves the document once its scripts have run and comes back as it was left, its scripts not run again, so switching adds no `<style>`, `<script>`, canvas, image, id or listener (one holding a nested frame stays, hidden); links are rebased from where each document was written (`source`) to the page (`at`). `framed` (by default: a document with its own Content-Security-Policy) runs an app that owns its document (its CSP, its ids) in an `<iframe srcdoc>`: its files load from the site's root, its #links stay in it, its links to the page's views open them. The tab shows the view's title, 🚪 points at it, 📟 the board says what it is (`about`), the chrome hears which view shows (`ui-chrome-view`). 🆔 One owner per id: a joined view that shares one stops the build, unless it names its `repository` (⏸ in its place). The host hears `ui-view-frame` {name, frame} when a framed view loads and moves with `uiViews.show(view)`. 🪶 `deferred={name: address}` leaves a heavy view out of the page: an empty `<template data-src>` whose markup (`view_files(…)`, same arguments, for the host to publish at that address) is fetched when the view is first opened; its ids stay in `data-routes`, so `#section` links still open it, and ⏸ stands in if the file cannot be had. |
| 🔗 Hosted modules | Use `page_document(spec, module_base="./vendor/pswb")` for runbooks or `component_parts("pylab", ..., module_base="./vendor/pswb")` for Python labs. Publish the matching `ui.js`, `records.js` and `async-task.js` under `<module_base>/js/` for the features you use. Resolve the base from the final page, including when `views_html` joins documents. Omit `module_base` to embed the scripts. |
| 🗂️ `tabs` | `tabs_html([(label, html), …], id="profile")`: 2..8 tabs with no script (radio inputs and labels). The labels stay on one row that scrolls sideways; the picked one comes to the middle and the far edge fades while more follow. A panel's animations start each time it is shown, so a bar can grow on its own when its tab opens. The page spec's `tabs` block is the same markup; a page that links its own sheets adds `tabs_css()` |

```python
page = pswlib.page.add_part(page, pswlib.components.component_parts("chrome", {"home": "../../index.html#tools", "board": {"title": "TOOLS", "items": [{"text": "🎞 GIF"}]}}), at="top", scope=".ui-chrome")
page = pswlib.page.add_part(page, pswlib.components.component_parts("door", door, foot=True, links=[{"emoji": "🐦", "label": "X", "href": "https://x.com/me"}], size=True), scope=".ui-door-foot")
page = pswlib.doors.stamp_page_size(page)   # Door-to-Door lives in pswlib.doors
```

![🧰 chrome and 🚪 the door's foot: ☆ a section, 🌐 English, the door to the next page keeps both, ⭐ leads back, ⋯ ⬇️](docs/evidence/component-chrome.gif)

![🧰 chrome on a screen of views: 🗒️ is the view that shows and its sections, ☆ keeps a section and ⭐ opens its view from a framed one; a short view keeps the foot at the window's foot](docs/evidence/component-chrome-views.gif)

💬 A chat among the header's emoji: a tool of kind `chat` (`chat_html`'s `placeholder`, `chips`, `status`, `ready`, `python`, `keep`; one per chrome) opens a conversation
in the shared bottom sheet (`sheet_html`'s dialog, the tool's emoji and name as its heading). On a phone that is the sheet as it is: modal, at the
window's foot; ✖️, Escape or a tap beside it shuts it. From 960px it is a column beside the side bar that stays open while you work beside it: a click on
the page does not shut it; ✖️, Escape, its own emoji or another menu does. The conversation is still there when it opens again. `component_parts("chrome", spec)`
brings the chat's and the sheet's styles and scripts with it, and the page answers as any chat's does. `ui-chrome-chat` (`{open, box}`) says when it opens or shuts, so a page
starts a heavy answerer (a Python in a worker, a model) only then. Its address is its box's id, `#<chat_id>` (`#tools-chat` by default): a link to it on
the page opens it where you are (the address does not change, so a screen of views keeps its view), and a page opened at it starts with it open.
Its emoji wears the first sign of the chat's status line (💤 → ⏳ → ✅, ⚠️), so what the chat is doing shows while it is shut, too: start the status
with the sign.
💾 `keep` (true or false, off by default) is `chat_html(keep=True)` in the header's sheet: the conversation is kept and comes back on a reload,
with ↓ JSON, ↓ Markdown and 🗑️ under the box. Set `chat_id` in the chat spec to a distinct identifier (e.g. `front-chat`, `tools-chat`)
when conversations must be separated. Its box id, anchor, export identity and `ui-chat:<chat_id>` storage key all follow that identifier.
If omitted, the box id is `<chrome id>-chat` (default `tools-chat`). Pages that use the same chat id on one origin intentionally share a
conversation. The chrome id still controls ⭐ and 🌐; do not change it to separate chats. Messages saved before the page starts its answerer
(💤, 📤 off) still come back.

```python
chrome = {"tools": {"💬": {"label": "チャット", "label_en": "Chat", "slot": "side", "chat": {"placeholder": "やり方を聞く", "ready": False, "status": "⏳"}}}}
page = pswlib.page.add_part(page, pswlib.components.component_parts("chrome", chrome), at="top", scope=".ui-chrome")
# in the page: document.addEventListener("ui-chrome-chat", e => { if (e.detail.open) start() })   // start(): pswbChat.bindChat(document, {respond})[0].ready()
```

![💬 chat in the header: 💤 on its emoji, it opens and the page starts its answerer (⏳ a gauge, then ✅), Enter and a chip send; the shared bottom sheet on a phone (a tap beside it shuts it, and the conversation is still there), a column beside the side bar on a desktop, where a click on the page leaves it open](docs/evidence/component-chrome-chat.gif)

![💬 chat: Enter sends, the answer streams, 😀＋ reactions toggle](docs/evidence/component-chat.gif)
![🔗 chat share: #message waits for the bot, then 🔗 copies a link](docs/evidence/component-chat-share.gif)
`css_source(name)` and `js_source(name)` stay the raw sources by file name; `write_js()` still writes the modules out for pages that link files (`python -S pysaiyanweboo.py --css-bundle` the stylesheets).
MAKIMONO is the model consumer: it vendors `pysaiyanweboo.py` through the parent repository's `vendor_sync.py` (`vendor-consumers.json`, `vendor.lock.json`)
and builds its Pokémon panel from `source_panel_html(spec)` + `css_source("source.css")` + `js_source("source.js")`; `component_parts("source", spec)` is the
same three in one call. `tests/test_pages.py` renders every entry.

`repository-diagnostics` is `repository_diagnostics_page()`'s body (`repository_diagnostics_body()`, the page ascii_artist, markdown and
MAKIMONO each wrote by hand; markdown already calls the page). `repository-diagnostics.js` stays a classic script (`"classic": true` in the
table, so `component_document()` inlines `<script>`, not a module) and the mount line is `RepositoryDiagnostics.mount(document, "./repository-diagnostics.json")`:
one `no-store` GET fills `#metadata`, `#summary` and one escaped card per observation (a link only for an `https://` URL), and a failed GET says
"Diagnostics could not be loaded."

`table` is the report table Ironmate (`browser_matrix.py`, `image_digest.py`), markdown (`real_world_pages_report.py`) and BrowserTestKit
(`app_digest.py`) each build by hand, and the one the showcase sections already used: `table_html({"columns", "rows", "caption", "row_headers",
"missing"})` is `table()` (the one table renderer, `.ui-table`) from a JSON spec, in its own horizontal scroller, no script; `table(headers, rows,
row_headers=, missing=)` takes the same rich cells from Python. A cell is text (line breaks kept), a finite number (right-aligned, `data-num`), `null` (the `missing` text, muted) or
`{text, href, image: {src, alt, width, height}, status, num}`; `status` is a token written as `data-status` for the page to color, hrefs and image
sources are relative paths or http(s) addresses. `python -S pysaiyanweboo.py --component table --spec table.json --part html` from the shell or Node.

`steps` is a runbook (olnm's guide and Component Ops' operations steps had one each, written by hand): `steps_html({"key", "steps": [{id, title,
command, expect, needs, trouble: {seen, check, fix}}], "statuses", "source"})` gives one card per step with its command (📋 `code_block()`,
copied by ui.js's `bindCopy`), what to expect, what it needs and what to check when it fails (`<details>`), and a record kept in this browser
(state, date, actual output, note: records.js drafts under `key:id:field`). The toolbar searches the cards (`filter_input`), filters them by
state (`status_filter`) and saves or loads the records as JSON (`records_io`); the board's `source` (a commit) goes into the file, and a file
from another version comes back with its states reset. States are tokens (`todo`, `pass`, `hold`, `block`) with your labels, coloured by the
theme. A showcase section takes `steps`, `notice` (`notice(text, tone=)`) and `stats` (`stat_tiles`), so a whole operations page, one view per
method or tab, is one `pswlib.showcase.showcase_document(spec)`.

🧾 A `journal` block (`journal_html`, also `component_parts("journal", block)`) is a log a person keeps in the page: a form of typed fields
(`text`, `note`, `choice`, 📍 `state`, `datetime`, `count`, `link`; `required`, `wide`, one `facet`, and `when` to allow a value only for one choice),
kept in this browser under `ui-journal:ID` beside the page's own 📌 `entries`, with 🏷️ 🔎 ↕️, ratios of two counts (`of/per (xx.xx%)`), a 🆚 `pairs`
table (the latest entries per `by` key, two columns of a choice side by side), ✏️, 🗑️ (two taps) and ↓↑ JSON. `journal_entry(spec, entry)` and
journal.js `checkEntry` give the same result and message for the same entry.

<img src="docs/demo/component-journal.gif" width="240" alt="A journal on a phone: an entry refused until its run is done, recorded, the pair table filled, filtered, edited, kept over a reload, saved as JSON, deleted with two taps and read back">

🔬 A published usage guide with recorded runs opens the verification tab as 検証結果. It shows the counts and actual output
for every method together, including failures. The exit code, duration, date, commit and machine identify each run.
An expected stdout fragment must also match for that step to pass. Missing evidence and manual steps have separate counts.
Open 手元で再現する for commands, troubleshooting, local records and JSON import/export. Without recorded runs, 検証ガイド
opens directly on the instructions. Search and status filters belong to the standalone `steps_html` board.

The `runbook` block (`runbook_html`) accepts `books` with a `label`, optional `intro` and `runbook` per method.
With multiple books the browser remembers the local method (`choice`, default 実行方法). An optional `env` selector
(`{label?, options: [{label, note?}]}`) switches environment notes. Use `notice` for shared guidance and `layout: "side"`
for a sticky column on wide screens. `--page guide.page.json --run-steps` runs commands marked `"run": true` with
`bash -e -o pipefail -c` before rendering. Mark only commands that need no network or input. A failed command leaves
a result on the page. Each transcript retains up to the last 4000 characters.
Use `sed -n '1,8p'` instead of `head -8` to preview lines while consuming the producer's complete output.
Set `expect_stdout_contains` to a nonblank literal fragment to require it in the full UTF-8 stdout of a command that exits 0.
The check is case-sensitive and runs before truncation. For these steps the transcript shows stdout followed by stderr.
The existing `expect` field supplies the displayed example.

<img src="docs/demo/page-verify-guide.gif" width="240" alt="A phone shows all verification results, then local commands and environment options">
<img src="docs/demo/component-steps.gif" width="240" alt="A runbook on a phone: copy a command, record a step as verified, filter by state, switch view, reload, import a record from another version and see its state reset">

The rest of an operations page is parts too: `page_heading(title, eyebrow=, lead=, chips=[label | (label, href)], stamp={label, value, note})`
(the dated stamp beside a heading, such as the day the evidence was checked; a showcase section takes `eyebrow`, `links` and `stamp`),
`download_json(data, id=, filename=)` (the data the page was built from, carried in the page with every `<` escaped, saved by records.js),
and `row_statuses=` on `table()` so `status_filter()` narrows table rows as it does runbook cards.
🏷️ Facets narrow the same list together with the text and the state: items carry `data-facet-KEY` (`facet_value(values)`, or
`row_facets=[{key: values}]` on `table()`), `facet_filter(target, key, options, id=, label=)` is a select and
`facet_toggle(target, key, id=, label=, off=)` a checkbox ("🕰️ show the past too" is `off="now"`). `draft_select(..., status=True)` makes
a select the state of its card or table row. records.js binds each element once (once per page, even when two copies of the module run), and a board inside a `views_html` view mounts
when the view first opens (load records.js before views.js); the parent's 🛰️ audit dashboard is built this way.

<img src="docs/demo/component-operations.gif" width="240" alt="An audit view on a phone: a heading with its stamp, a notice, the table narrowed to failed rows by the state filter and by search, then the green and purple themes without a reload">

`stage_html(html, label=, ratio=(16, 9), pin=True)` is a fixed display area 🖼️ (a slide's SVG, a canvas, a photo): it keeps its ratio, is
never taller than `--ui-stage-room` (64dvh; a phone on its side: the whole height) and, pinned, stays at the top while what is under it scrolls.
svg, img, canvas and video fill it; other children are overlays the page places. CSS only, no module.
`artifact_tabs_html(label=, rail_id=, rail_label=None, add=None, listing=None, wrap_layout=False)` is one named rail for completed artifacts.
Use `artifact-tabs.css` and `bindArtifactTabs(root,{read,select,close?,move?,add?,list?,wrap?})` from `artifact-tabs.js`.
The host supplies unique string item IDs, labels and its selected ID (or null when empty); optional item name/closeLabel and host edit availability
remain in the same host. Movable artifacts include a host revision to refuse obsolete drags. Selection and the existing pager call the same host
operation; the rail keeps no deck, history, or persisted active index. Arrow keys/Home/End navigate; `wrap_layout=True` wraps the rail for fixed-width
read-only page navigation rather than scrolling horizontally. Optional add/list/close/move controls exist only for hosts that supply those actions.
`operation_bar_html(html, label=, pin_label=None)` wraps a page's existing controls (one group, no clone). Load `operation-bar.css` and call
`bindOperationBar(element)` from `ui.js`; its returned function takes the owner's active flag. Active controls float at the bottom safe area in a native
manual popover; inactive controls return inline with their original listeners and focus. Without popovers they stay inline. Only the latest explicit owner floats; the previous surface returns inline without changing its operation. The owner owns playback,
clock, routing and stopping; this surface only closes when a view leaves or the page hides. For page navigation, an optional pin label enables an
explicit pressed toggle (hidden without popover support), keeping the existing pager in charge of its index. The rotation player uses this without a new clock.
`status_html(text="", tone=, id=)` is one line of news 📣 (what the page just did — pinned, copied, saved — or, with `tone="error"`, what went
wrong): a polite live region (`role="status"`; an error is a `role="alert"` in the danger colour), text never markup, and the line keeps its
height while empty so the page does not jump. Pages write later messages with `textContent` on `[data-ui-status-line]`. CSS only, no module.
`pager_html(count, variant=, words=, wrap=, keys=)` is page controls 🧭 in six variants (`pager_variants()`): `arrows` ⬅️ 1/N ➡️, `ends`
⏮️ ⬅️ 1/N ➡️ ⏭️, the cross-key `dpad` (⬆️ first, ⬇️ last), `dots` (one ● per page), `slider` and `dial` (the dial component). Every variant is
in the markup and `PAGER_PARTS` is the one table of which parts each shows, so setting `data-ui-pager` switches it with no reload. pager.js
sends `ui-pager` ({index, count}); `pagerSet(el, index, count)` follows a change the page made itself (a page added); `pager_index()` is
the same steps in Python. A tap does not take the focus, so a text field being typed in keeps it.

<img src="docs/demo/component-stage-pager.gif" width="240" alt="A slide pinned at the top of a phone while the page scrolls; the pager switches between arrows, cross-key, ends, dots, slider and dial without a reload, and on its side the slide takes the whole height">

<img src="docs/demo/component-table.gif" width="320" alt="A browser matrix table on a phone: the themes change its colors, then it scrolls sideways inside its box while the page stays still">

The GIFs come from the browser tests (`PSWB_GIFS=docs/demo python -m pytest tests/integration/pages_browser.py -k "TableBrowserTests or StagePagerBrowserTests"`).
`PSWB_GIFS` takes the recorder's output options too, parsed by the same argparse definitions: `PSWB_GIFS="runs --suffix=-chromium --timestamp --git-commit"`
writes `runs/component-table-chromium-20261108T113412Z-288cbed.gif` (the suffix after the base name, then when the run started, in UTC, and the commit it ran, in the order given), so repeated runs keep every file without `--force`.

### Named tool-screen patterns (社内ツールの画面の型)

Ask for a screen by pattern name. `tool_screen_patterns()` lists twelve layouts built from the
existing parts (`card`, `table`, `stat_tiles`, `revision_html`, `draft_*`, `facet_*`, records boards).
Markup and CSS only — no animation, no plotting engine (Gantt bars are percentage widths), and no
domain actions (approve, save, drag, dependency shifts stay with the consumer).

| Pattern | Helper | Built from |
| --- | --- | --- |
| kanban | `kanban_html` | status columns of `ui-card` items |
| gantt | `gantt_html` | CSS bars over a date range |
| calendar | `calendar_month_html` | month grid + day events |
| timeline | `activity_timeline_html` | newest-first event list |
| master-detail | `master_detail_html` | radios + `:has()` detail pane |
| inline-table | `inline_table_html` | `table` + `draft_input` / `draft_select` |
| inbox | `inbox_html` | cards with approve / reject buttons |
| wizard | `wizard_html` | radios + `:has()` step panels |
| dashboard | `dashboard_html` | `stat_tiles` (+ optional host HTML) |
| facets | `facet_checks` | checkbox facets with counts (OR in `records.js`) |
| bulk | `bulk_html` | row checkboxes + `:has(:checked)` action bar |
| history | `history_html` | `revision_html` before → after log |

`tool_screen_html("kanban", spec)` and the `tool-screen` page block call the same helpers.
`python -S pysaiyanweboo.py --example tool-screens` prints the sample project list in all twelve shapes.

### Records boards from Python

`stat_tiles`, `table`, `filter_input`, `draft_textarea`, `draft_select`, `records_io` and
`records_board` build a read-only record board (PR / Issue queues, audit tables) from Python
data (`table()` with an `id`; `row_ids=` puts `data-ui-row` on each row); the optional `records.js` module adds a text filter, browser-local drafts
(`data-ui-draft`, kept by `keeper`) and JSON export/import of those drafts. No fetch
and no HTML from data: GitHub or other observations are gathered by the Python producer.

```bash
python -S -c 'import pswlib.parts, pswlib.page, pswlib.forms, pswlib.sources, pswlib.bundles
rows=[("Aoi", "#1", pswlib.parts.badge("失敗")), ("markdown", "#2", pswlib.parts.badge("成功"))]
body=pswlib.forms.stat_tiles((("PR", len(rows)), ("CI失敗", 1)))+pswlib.parts.filter_input("prs", count_id="n")+"<span id=n></span>"+pswlib.parts.table(("repo","PR","CI"), rows, id="prs", trusted_html=True, row_ids=("Aoi#1","markdown#2"))+pswlib.parts.draft_textarea(key="Aoi#1:notes", id="notes", label="メモ")+pswlib.parts.records_io()
print(pswlib.page.render_document(trusted_html=pswlib.parts.records_board(body), css=pswlib.sources.bundled_css(), scripts=pswlib.bundles.shared_scripts(".", names=("records.js",))))' > board.html
python -S pysaiyanweboo.py --site .   # writes js/records.js next to it
```

### 📦📜 A saved state as text (`save_text`, `spell_text`, `bits_pack`)

Python uses the locked [CaChereCyCle](https://github.com/myon-bioinformatics/CaChereCyCle) module in `pswlib/cacherecycle.py` for spell checksums and alphabets. PSWB supplies the page-specific kana selection, JSON tags and the whitespace rules shared with records.js. The default Base64URL save and page rendering still work with the single Python file.

So a page can go on where it stopped on another device, or after its browser storage is gone. No DOM and no storage: the page decides
what its state is, these turn it into text and back. Python and records.js can read each other's save text. The checksum covers the original JSON bytes.
Numbers must be finite and between −(2⁵³−1) and 2⁵³−1. Use strings for larger exact values rather than rounding them in JavaScript.

| | Python | records.js | for |
|---|---|---|---|
| 📦 | `save_text(state)` / `save_state(text)` | `saveText` / `saveState` | a portable JSON value as one base64url line (copy it, keep it in a file) |
| 📜 | `spell_text(data)` / `spell_bytes(text)` | `spellText` / `spellBytes` | a few bytes as a spell to write down and type back (ふっかつのじゅもん): 64 kana, 6 bits each, lines of 5 7 5 |
| 🧮 | `bits_pack(layout, values)` / `bits_unpack(layout, data)` | `bitsPack` / `bitsUnpack` | whole numbers packed into those few bytes (JSON is too long to type) |

```python
import pswlib.parts, pswlib.page, pswlib.forms, pswlib.sources, pswlib.bundles
layout = [("version", 4), ("level", 7), ("gold", 16), ("hp", 10), ("mp", 10), ("items", 24), ("flags", 25)]   # 96 bits: 12 bytes
spell = pswlib.parts.spell_text(pswlib.parts.bits_pack(layout, {"version": 1, "level": 12, "gold": 3456, "hp": 87, "mp": 30, "items": 45, "flags": 126991}))
# ういむつむ ふあうぐえごあ あかるいび
# あび                                           19 kana
pswlib.parts.bits_unpack(layout, pswlib.parts.spell_bytes("ウイムツム ふあうぐえごあ あかるいび あび"))["gold"]   # 3456 (katakana and any spacing read too)
pswlib.parts.save_state(pswlib.parts.save_text({"schema": "world-save/1", "bag": ["🍠"]}))                    # the whole state, as it was
```

Both texts start with a 16-bit check (CRC-16/CCITT-FALSE), so a spell with one wrong kana or two swapped neighbours is never read
(`ValueError("じゅもんが ちがいます")`), nor a save line that was cut. The kana leave out を ん and the small ones; put a version first in
the layout, so a later layout can still read an old spell.

**📜 Four character sets.** `spell_text(data, kinds)` / `spell_bytes(text, kinds)` (`spellText` / `spellBytes`) draw from
four explicitly selected sets, and `10` writes the legacy digits for a QR code. `"decimal-v2"` is explicitly selected, never the default. The header defaults to hiragana (64); the larger alphabets and the checked decimal format are opt-in. Legacy decimal conversion can produce a CRC-16 collision after a single changed digit. Decimal-v2 adds an explicit version, exact count and Damm digit to the old encoded payload; single decimal digit substitutions, insertions and deletions are refused. This is not authentication.

| `kinds` | characters | a character carries | 12 bytes, in characters | an 11.7 KB JSON, in characters | for |
|---|---|---|---|---|---|
| — (the line) | A–Z a–z 0–9 - _ | 6 bits, 1 byte | — | 15,570 | files, URLs (the fewest bytes for short states) |
| 10 | 0–9 | 7 bytes in 17 digits | 34 | — | legacy QR or address |
| `"decimal-v2"` | version/count + digit payload | same + 1 check digit | 41 | — | opt-in checked QR or address |
| 64 | hiragana | 6 bits, 3 bytes | 19 | 4,616 | writing down and typing back |
| `"kana"` | hiragana + katakana (128 distinct characters) | 7 bits | 17 | — | no Latin letters |
| 128 | hiragana + katakana + A–Z | 7 bits | 17 | 3,957 | a little shorter to read |
| 4096 | all（＋漢字）, the 128 alphabet plus JIS kanji | 12 bits, 3 bytes | 10 | 2,309 | pasting: notes, a user dictionary, the browser's storage |

```python
data = pswlib.parts.spell_bytes(spell)   # the 12 bytes of the spell above
pswlib.parts.spell_text(data, "kana")  # hiragana and katakana only, 17 characters
pswlib.parts.spell_text(data, 128)     # けヨだあに ヨSああぬをみ あびちのを             17 characters
pswlib.parts.spell_text(data, 4096)    # 越碍わ擢あ ホみた唖搭                           10 characters
text = pswlib.parts.save_text({"schema": "world-save/1", "bag": ["🍠"] * 40}, 4096)   # the whole state in all mode, deflated when that is shorter
pswlib.parts.save_state(text, 4096)                                                   # … as it was
```

`save_text(state, kinds)` / `save_state(text, kinds)` write the state as such a spell: a format/compression byte followed by the JSON, deflated if shorter (0/1 for the numeric modes, 2/3 for `"kana"`; 5/7 when it was deflated with a preset `dictionary`). This distinguishes the two 128-character alphabets during automatic restoration, and is
what makes a long JSON short (the line itself is not deflated, and stays as it was). In records.js `saveText(state, kinds)` and
`saveState(text, kinds)` are then Promises (browsers deflate asynchronously); without `kinds` they return at once, as before. The 128
add を ん, the katakana no hiragana looks like (no ウ カ キ セ ヘ モ ヤ リ ヲ ン) and A–Z. The `"kana"` alphabet uses the first 102 symbols of the 128 alphabet, followed by 26 voiced or semi-voiced katakana in place of A–Z.
The all（＋漢字） alphabet uses the 128 alphabet followed by the first 3968 JIS X 0208 kanji in JIS order. Both languages generate those characters from EUC-JP. Previously issued 4096-mode spells use this same order. A spell of `"kana"`, 128 or 4096 is the bytes,
the check and a 1, so its end is known: one wrong character or two swapped neighbours never pass in 128 either; any other change
(and any in 4096, which is for pasting) passes once in 65,536. Not for secrets: whoever has the text has the state.

## Focused test discovery

See [standard-library discovery commands](TOOLING.md#focused-standard-library-test-discovery) for
validated `python -S -m unittest discover` recipes, filename/name filtering,
and the boundary with the full pytest suite.


### 運用ビューの状態

手順カードと状態フィルタは共通の `STEP_STATUSES` を使用します。`todo=調査中`、`doing=着手中`、`pass=完了`、`hold=保留`、`block=ブロッカー` の5種類です。従来JSONの4つのトークンと保存キーは維持し、版が違う記録の状態リセットも維持します。GitHubのopen/closedやCI結果とは別の利用者の作業状態です。

### pylab range knobs

A Python lab can supply a knob with `control="range"`, finite `min`/`max`,
positive `step`, aligned `value` and optional `unit` (text). Up to 10000
steps are allowed; invalid range definitions fail before rendering instead of
being clamped by the browser. Moving the slider previews its value; committing
it calls the existing `retune(index, value)` in the same Worker queue. Rejected
values restore the last accepted value and readout. No extra Worker or math
engine; ordinary numeric knobs keep their existing behavior.
