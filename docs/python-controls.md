# Python UI one-liners

`pysaiyanweboo.py` remains one stdlib-only Python 3.12+ file. Copy it into the import
path or use the repository root. All labels, values and default bodies are
escaped. These helpers emit HTML, not a Python application server.

HTML generation does not require Node; tests start Node 26+ through the locked
`vendor/cli_args.py` (`run_node`), not through this module.

| Helper | Native behavior / use |
| --- | --- |
| `button("実行")` | `type=button` by default; use `type="submit"` inside a form |
| `busy_html("読み込み中…", trusted_html=region)` | Busy indicator for any region: a `role="status"` line beside an `aria-busy` region (a still ⏳, no spin); `busy.js` `setBusy(box, on, text?)` or a `ui-busy` event (`detail: {busy, text}`) |
| `progress_html("書き出し", id="export", value=3, maximum=8)` | Labelled native `<progress>` (`role="progressbar"`); `shape="bar"` (default), `shape="ring"` (a circle), `shape="ticks"` (tick marks, the first `value` lit: 7 of 10) or `shape="tank"` (a still liquid level, as tall as value of maximum); ticks count whole steps (an integer maximum 1 to 100, an integer value), a lit mark filled and an unlit one outlined; `value=None` is indeterminate (a still dashed ring plus `indeterminate`, default 不定, not a partial arc); "3 / 8" beside it as given, never rounded; `busy.js` `setProgress(box, value, max?)` or a `ui-progress` event (`detail: {value, max}`); `color="#rrggbb"` rides in `data-color` and busy.css reads it and the filled share with typed `attr()` (`type(<color>)` / `type(<number>)` over `value`/`max`), no inline style; browsers without typed `attr()` keep the native fill and the "3 / 8" text |
| `waffle_html("達成", id="done", value=72)` | Waffle: `value` of `maximum` (default 100, so 10x10) as dots in rows of ten, the first `value` filled; `progress_html(shape="waffle")`, so the same native progress, "72 / 100" and `setProgress` / `ui-progress`; whole steps only (1 to 100); still |
| `js_source("hand.js")` | ✋ Grab, move, spread, let go: `bindHand(surface, tool)` feeds `tool` from fingers, a mouse and its wheel, and leaves what `tool.grab(point)` refuses to the surface's own listeners (a 3D view's camera). `hand(tool)` is the same rule with no DOM (`down` / `move` / `up` / `cancel` with an id, a point and a time), so a camera or an XR hand can drive it. Nothing is sent or kept |
| `js_source("voice.js")` | 🎙️ Listen, only after a press: `voiceSession({root, lang, heard, changed, active, quiet})` hands each short sentence to `heard(texts, final, origin)`. `places` says beforehand where the sound can be recognised (`"device"`, `"outside"`, or nothing), and `start("device")` never falls back to `"outside"`. See [One explicit listening session](#one-explicit-listening-session) |
| `select((("a", "項目A"),), id="choice", label="選択")` | Native keyboard-accessible dropdown |
| `input_field(id="query", label="検索", type="search", error="形式が違います")` | Labeled input; `error` sets `aria-invalid` and a message next to the field, linked with `aria-describedby` (no shake); `input.js` `setInputError(input, message)` or a `ui-input-error` event (`detail: {message}`) |
| `textarea(id="source", label="原文")` | Multiline text |
| `checkbox("有効", id="enabled")` | Native checked state |
| `switch_html("通知", id="notify")` | On/off switch: a native checkbox with `role="switch"` (its checked state is the `aria-checked`), on/off words beside it; tap, click and Space work without JS, `switch.js` adds Enter (`component_parts("switch", ...)`) |
| `badge("新着")` | Tag / badge element (`.ui-tag`) |
| `count_badge_html("🔔", 3, label="通知")` | Icon with a count badge: the count as given (never rounded or capped); the accessible name is `name` (default `{label}、{count}件`) |
| `revision_html("100", "120")` | Old value struck through (`<del>`) and the new value (`<ins>`); visually hidden 旧/新 labels so a screen reader tells them apart (a space between del and ins) |
| `highlight_html("…この一言…", ["この一言"], shape="circle")` | ✍️ Still oval line around each phrase (no fill, on every line it breaks over); the default `shape="marker"` is the marker pen; `tone="warn"` uses the danger colour |
| `leader_html(button_html, "ここで保存します", side="right")` | ✍️ Leader line from a part (trusted HTML) to a short note (`role="note"`, escaped) on `right` / `left` / `above` / `below`, side by side in the flow; the line is `aria-hidden` and takes no pointer; when there is no room beside, the note moves to the next line |
| `brackets_html(button_html, label="大事なところ", block=True)` | ✍️ Corner brackets (かぎ括弧) at the four corners, drawn as the box's background (nothing laid over the content); `label` makes it a named group |
| `arrow_html("down", label="ここ")` | ✍️ Still arrow (right / down / left / up): an `aria-hidden` SVG in the accent colour, the label as readable text beside it; with no label the whole arrow is decoration (`aria-hidden`) |
| `card("本文", title="見出し", heading_level=2)` | Card container element (`.ui-card`); `heading_level` 1-6 sets the title tag; `text` and `trusted_html` are mutually exclusive |
| `skeleton_html(lines=3, media=True)` | Loading placeholder that keeps the outline (text-line bars, an optional 16:9 block): `aria-busy`, a visually hidden label, `aria-hidden` bars, no shimmer; replace it with the content. CSS only |
| `details("詳細", "本文")` | Expand/collapse without JS |
| `section_browser((("概要", "本文"),), full_text="全文")` | Heading selector and text output; pair with local `controls.js` |
| `toast_html()` | Transient notices: always-present live lines (`role="status"`, `role="alert"` for errors) and a list; `toast.js` `showToast(message, {tone, timeout})` or a `ui-toast` event shows one with a ✖️ (tap, click, Enter, Space, Escape); info goes after 6-20 s (paused on pointer, focus or a hidden page), errors stay until closed |
| `confirm_html(id="wipe", title="削除しますか", message="元に戻せません", open_label="削除")` | Confirm step: a button opens a bottom sheet (`sheet_html`) with confirm and cancel buttons (no swipe); ✖️, Esc and the backdrop cancel; `confirm.js` sends `ui-confirm` (`detail.confirmed`) |
| `coachmark_html("#save", "ここで保存します", id="hello", title="保存")` | Coachmark (はじめての案内): one target ringed at a time, the rest dimmed by a fixed box with `pointer-events:none` (the target still takes a tap or a click); the card is the bottom sheet's markup shown beside the page (`show()`, not modal) on the side the target leaves free; `step`/`steps` add `n/m` (`pager_html` dots); 次へ (`next_label`), OK (`ok_label`, last step), optional skip (`skip_label`), ✖️ and Esc close it; `coachmark.js` sends `ui-coachmark` (`detail: {action, step, steps}`); `dim=False` is a static 44px 💡 hotspot beside the target (outside its tap area) that opens it (ringed, no dim) only when pressed; a missing or zero-size target, or a selector the browser refuses, gives the card alone (no ring, no dim, no 💡) without stopping the page's other coachmarks. No transition, animation or hover-only control |
| `tour_html([{"target": "#save", "title": "保存", "text": "…"}, …], id="intro")` | Tour: the steps as coachmarks, one at a time (次へ, a dot, OK on the last, スキップ); sends `ui-tour` (`detail.action`: `done`, `skip`, `close`, `escape`, `replaced`); `open=False` waits for `startTour(element, step)` from `coachmark.js` |
| `compare_slider_html({"src": "before.png", "alt": "加工前"}, {"src": "after.png", "alt": "加工後"}, label="加工前と加工後", value=50)` | Before / after: the frame is the after image as drawn (its own size, smaller to fit the width and 70dvh, never enlarged; no letterbox) and the before image lies over it, cut at `value` percent of the photo's width (a still line, two tags from `words`); a native `<input type="range">` (0 to 100, step 1, named by `label`, both shares in `aria-valuetext`) moves the cut by a drag, a tap or a click on its track, or ←/→/Home/End; `compare.js` `setCompare(box, value?)` and a `ui-compare` event (`detail.value`); no hover, transition or animation; with no script the cut stays at `value` |
| `capture_overlay_html(step=1, steps=4, elapsed_ms=1234, images=[("phone.png", "Phone"), ("pc.png", "PC")])` | Capture overlay: ● LIVE, "Step n/m · m:ss.t", detection state, progress, 🎲 seed dial and a 2x2 image grid; 🙈 Hide, Alt+H or a `ui-capture` event (`hide`/`show`/`toggle`/`remove`, or `{step, steps, elapsed, detection, live, seed}`); no motion |

```sh
python -S -c 'from pswlib.page import render_document; from pswlib.forms import select, button; print(render_document(trusted_html=select((("a","項目A"),("b","項目B")),id="choice",label="選択")+button("実行")))' > controls.html
python -S -c 'from pswlib.page import render_document; from pswlib.parts import section_browser; from pswlib.bundles import shared_scripts; print(render_document(trusted_html=section_browser((("概要","概要の本文"),("詳細","詳細の本文")),full_text="全文"),scripts=shared_scripts(".",names=("controls.js",))))' > sections.html
```

Serve `sections.html` alongside the written `js/controls.js` (`python -S pysaiyanweboo.py --site DIR`) over local HTTP (for example
`python -m http.server`). Native controls/disclosures require no script;
section switching requires explicit local `controls.js`. With JS disabled,
full text stays visible and the section selector stays disabled. Supply
`css=bundled_css()` to embed the shared CSS.

`controls.js` also exposes `pswbControls.bindSelect(selectNode, outputNode)`.
Its `update(items, fullText, fullLabel)` accepts `{value, label, body}` objects;
`clear()` resets stale content and `destroy()` unbinds the listener. Values must
be unique and nonempty. Duplicate labels are allowed. It writes `textContent`
and makes no network calls. The caller owns parsing, caching, and custom button
actions; no inline event-handler strings are accepted by the Python helpers.

## Markdown / Pixiv boundary

Provider syntax belongs in the consumer adapter. `markdown.py` renders canonical
Markdown. `PSWB` receives HTML via explicit `trusted_html`, or text via the
safe default. It neither imports a second Markdown parser nor assumes that a
heading title uniquely identifies a section.

```python
from pswlib.forms import details; from pswlib.page import render_document
from markdown import markdown_to_html  # myon-bioinformatics/markdown.py
print(render_document(trusted_html=details("関連タグ", trusted_html=markdown_to_html(body))))
```

Unlike wrapping an entire table in Markdown's current `:::details` parser,
rendering the body first preserves its normal table/list/heading rendering.
Only pass output from a trusted renderer to `trusted_html`; arbitrary pasted
HTML is not sanitized by PSWB. The section selector deliberately displays
Markdown as text, matching the portfolio Wiki extraction view.

## Browser regression

The existing Platform matrix runs selected PSWB page contracts with pinned BTK.
The full `tests/integration/pages_browser.py -v` suite (including these controls)
remains available for Aoi/BTK opt-in integration, using the `world-test` group
and a pinned BTK checkout on `PYTHONPATH`. It is no longer a required PSWB CI job. This opens Python-generated HTML over loopback
HTTP and checks auto-mount, duplicate labels, change/full-text restoration, inert
hostile text, clear/destroy, zero external requests and the no-JS fallback.
Missing browser dependencies fail this explicitly invoked test instead of skipping.

## Help and recorded manuals in the shared chrome

Use the existing tour and sheet parts in each view. No chat, Worker or extra page is required.

```python
hint = component_parts("tour", [{"target": "#run", "title": "実行", "text": "ここから開始します。"}],
                       id="run-hint", open=False, chrome_help=True)
manual = component_parts("sheet", page_fragment([
    {"type": "image", "src": "manual.gif", "alt": "実行から保存までの操作"},
    {"type": "text", "text": "実行して結果を確認し、保存します。"},
]), id="run-manual", title="操作マニュアル", open_label="📖 マニュアル", chrome_help=True)
```

Place these parts using the existing page composition API. Give their IDs a unique scope per view. The chrome moves the opted-in openers into the side's ❓ (manuals) and 💡 (hints) for the displayed view, each shown only while the view has one, and with one it opens straight from its emoji; the original tour and sheet still own the dialogs. Leaving a view closes its guide. Without chrome, their ordinary openers remain. A manual is trusted host content; pass the reviewed BTK GIF and explanatory text rather than recording the browser at visitor runtime. The actual GIF capture and annotation remain BrowserTestKit's responsibility.


### Local camera lifetime and tracked input
`camera-session.js` exports `cameraSession({root,view,facing,width,height,active,changed})`.
Start only from an explicit control; stop on the same control, route departure,
hidden document/root, revoked permission or ended track. The camera only creates a detached hidden video and never draws, records, uploads or
stores a frame. QR code recognition uses this same lifetime and displays only its
confirmation status and decoded candidate. There is no live video backdrop.
A late grant belongs to its old request and all its tracks are stopped. There
is one active owner per document; the consumer supplies its own visible status,
`changed`, and calls `dispose()` when no longer mounted. A trusted local
detector can read `source` only while live; this part does not implement one.

### One explicit listening session
`voice.js` exports `voiceSession(options)` over the browser's own speech recognition
(`SpeechRecognition` / `webkitSpeechRecognition`). It adds no request, recording or
storage of its own, but **the browser may send the sound to its maker's service**.
`places` lists what to offer before anything is asked or opened: `"device"` (the sound
stays on it, after a one-time language download), `"outside"` (it may be sent; also every
browser that cannot promise more), or nothing at all. Show that to the reader, then pass
the place they chose to `start(place)`: `"device"` sets `processLocally`, asks
`available()` and `install()` only then, and ends as `missing` rather than sending
anything; `places` no longer lists it after that. The question is not asked on load because
it ends the whole page in Chromium-built browsers that lack the service.

Each sentence is a session of its own, restarted while it is on: `heard([text], false, "interim")`
while it is being spoken, then once `heard(texts, true, "final")`, the likeliest wording first.
If recognition disconnects without a final result, retained partial dictation text is passed as
`heard([text], true, "fallback")`. It is not confirmation: consumers that automatically act
on a recognized command must require `final && origin === "final"`.
`stop()` aborts, so nothing said before OFF arrives after it. It also stops by itself when
the document or `root` is hidden or leaves the page, `active()` says no, another session
starts, the page is left, or nobody speaks for `quiet` ms. `changed(state)` gives `idle`,
`preparing`, `fetching` (the language), `live`, or why it ended: `quiet`, `denied`,
`silent` (no microphone), `network`, `missing`, `unavailable`. The consumer shows the state and keeps the same operations
reachable by hand and by text.

`hand.js` exports `trackedHand(hand(tool), {project,...})` for transient normalized
points and their confidence/time, not a specific human hand. `start()` explicitly
arms; `sample({x,y,holding,confidence,timestamp})` accepts stable begin/release
and sends the existing hand's operations, while `tick(now)` from the owning
session cancels stale tracking and `stop()` disarms and cancels any uncommitted
movement. A loss or malformed/out-of-order sample never rewinds the session's
monotonic timestamp watermark; only an explicit `start()` resets it for a new session.
The host must tick even during missing detections, use one input mode
at a time and cancel/stop on every camera lifecycle exit. No detector/model,
camera auto-start, body data, or alternate shape/history renderer is supplied.
Consumers should keep ordinary keyboard, tap and pointer paths.

`marker-camera.js` exports `handCamera({root, view, detect, tracker, seen, mirror, active, changed})`, a bare hand before
the camera: the host passes its own on-device `detect(source, timestamp)` (21 points and aligned, reliable `Left` or `Right`
handedness categories, as MAKIMONO's `hand-landmarker` gives) and a `trackedHand`. Closing thumb and index finger takes,
opening the **same tracked hand** lets go (`pinchSample`). The thumb on the middle or ring finger, with the index
finger clearly off it, is a sign of its own: `seen` gets it as `other` (`12` or `16`, else `0`), and it never takes. Array order is not an identifier. Start with one labelled hand;
subsequent tracking requires palm continuity and sufficiently separated labelled detections. Foreign, ambiguous or
unlabelled hands are missed frames. The tracker alone
decides the allowed gap and cancels a lost operation rather than dropping it. Its `tick` returns whether it has cancelled
on loss, and `sample` returns whether tracking remains accepted, so camera pinch hysteresis is reset on cancellation.
If labels are unavailable, use the existing keyboard, tap or pointer paths. A single-slot detector cannot distinguish two
physically indistinguishable hands of the same handedness; no identity verification is implied. It starts at `start()` only,
shares `cameraSession`'s life, and passes on points, never a frame.
For two hands pass `tracker` a list of two `trackedHand(hand, {project, joins: true})` of the **same** `hand`: the first follows
the detector's `Left`, the second its `Right`, and `seen(sample, n)` says which. Whichever closes second is the other's second
finger, so the tool gets `spread({scale, turn})`; a second hand that is lost only lifts, and losing the last one cancels.

For handwriting,
`bindHandwriting(...)` returns `strokeTool`, the existing stroke capture as a
`hand.js` tool: `trackedHand(hand(strokeTool), {project})` with `project` mapping
normalized points into pad pixels draws into the same pad, `drop` keeps the ink
for the existing read/candidate-confirmation path, and lost tracking (`cancel`)
restores the canvas to before that tentative stroke only. Pointer and tracked
strokes exclude each other; recognition still runs only when the reader asks.

For an explicitly enabled single-hand pen/scroll view, use `handCamera({..., gestures: true, tracker: gestureHand(hand(strokeTool), {project, active, scroll})})`.
`gestureSample` uses the same normalized points, mirror and palm-relative pinch hysteresis. Either thumb+index or thumb+middle takes the pen; the first closing finger remains selected. One unambiguous extended finger may scroll only the viewport named by the host callback (`{dy,x,y,finger}`, with normalized delta/point). The host's `project` must return `null` outside the selected canvas, and `active` must reject hidden/changed/disconnected views; the host rejects points outside its explicitly selected scroll viewport. A mode switch waits for neutral samples, loss cancels a tentative stroke, and release uses its last ink point, not a new scroll location. No synthetic wheel/key, document scrolling, camera or microphone start, second tracker or model is added. This is a synthetic-coordinate-tested gesture policy, not a physical-device/recognition accuracy claim.

`trackingCursor(overlay, {active, project, changed})` paints only a host-owned positioned overlay: small currentColor SVG paths for closed pinch, open release, scroll and neutral. Use the same calibrated coordinates as the surface. `show(sample)`/`clear()` change no operation; missing/invalid points, inactive or hidden hosts hide it. Clear on camera idle/stop or view change; the host may update its existing accessible status from `changed(mode)` only on state transitions. The SVG is noninteractive and hidden from assistive technology; no browser-global cursor or synthetic clicks. Native touch, mouse and keyboard paths remain the normal fallback.
