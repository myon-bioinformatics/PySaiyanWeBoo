# RenderMarket composition

Use the existing producers and explicit Markdown delegation. RenderMarket is
not another layout, Markdown, chart, cache or browser engine. All values in the
CI report are fixture inputs, not live measurements or CI status. The acquisition and
queue figures are actual local API execution records. Its responsibility spine is
an illustration of roles, not a measured dependency graph.

| Fence | Canonical owner | Existing implementation |
| --- | --- | --- |
| `ascii-figure` | ascii_artist | existing checklist, card flow, grouped card DAG and number-line/axis renderers via one canonical figure entry |
| `dragowing-figure` | DRAgoWing | bar, series, matrix, graph/spine |
| `pswb-blocks` | PySaiyanWeBoo | page blocks, stats, progress, revision, card, accordion, tabs |
| `mathml` | Ironmate / browser-native MathML | bounded presentation MathML vendored by PSWB, no TeX parser or JS |
| `toon` | markdown / official `toon_format` / selected providers | Markdown owns the bounded single-name record and dispatch; the codec decodes; providers validate their own values |
| Ordinary Markdown | markdown | prose, headings, lists, tables, existing syntax |

For `pswb-blocks`, both HTML and terminal rendering accept up to 256 KiB of
UTF-8 text. Each call decodes the input once with Ironmate's `parse_json` and
checks the blocks with PSWB's `page_fragment`. The wheel and sdist include the
pinned parser. If copying files by hand, include `vendor/ironlib/json_structure.py`
for these fences. Rendering a page directly from Python blocks still works
with `pysaiyanweboo.py` and `pswlib/` beside it.

`pswlib/render_market.py` is the reusable, optional PSWB composition module. It accepts
canonical provider modules explicitly; no provider is imported or discovered by
RenderMarket. `fence_renderers()` supplies PSWB blocks and adds only the
selected providers. `fence_renderers(..., blocks=False)` omits page blocks and
does not import `pysaiyanweboo`; a lightweight editor needs only the existing
`pswlib/render_market.py`, Ironmate's `ironlib/html_structure.py` and `ironlib/mathml.py` (held in `vendor/ironlib/`, installed beside `pswlib`) plus its selected providers.
`market.prose_options(units=None, terminal=False)` is the one set of switches a sentence is read with: words with a look
(`[大事]{赤 太字}`), `==marker==`, ruby, `$...$` and, given a function that answers whether a text is a unit (Aoi's `unitcalc.is_unit`),
units that stand out by themselves (`5 kg`, `速さ [m/s]`). Pass it to `markdown_to_html` or `markdown_to_terminal`, and the same function
as `units=` to `fence_renderers` / `terminal_fence_renderers`: formulas (`5*"kg"`) and the texts of the page blocks then follow it too.
A formula inside a sentence is written `$...$` (one line; `\\(...\\)` too): Markdown finds it and hands it to Ironmate through its
`inline_math` option, `ironlib.mathml.formula_inline` for HTML (inline MathML) and `inline_math_text` for a terminal (one line of text,
`kg/m³`). The text is Ironmate's handwritten formula line (`v_sep = gT/2`, `T = 2π√(m/k)`), and the TeX spellings people type by habit
(`\\frac{1}{2}`, `\\sqrt{x}`, `x_{ab}`, `\\pi`) are read as that line. Prices (`$5 and $10`), code spans and anything Ironmate refuses
stay as written.

Markdown builds the document's headings, tables, disclosures
and authored containers; `pswlib.page.render_document(trusted_html=...)`
embeds the completed HTML. The existing CI workflow runs the isolated integration
regression to assemble reports from SHA-verified providers and test-only inputs.
There is no examples directory, standalone report generator, or demo CLI.
Do not copy the provider implementations. The existing staging path reads
[MAKIMONO's pinned provider definition](https://github.com/myon-bioinformatics/MAKIMONO/blob/9aec4c65a80eb605195eb236ddf70901ae910137/makimonolib/render_sources.toon),
checks its Git blob identity before parsing, and verifies the selected source
files with gh_identity. PSWB owns fixture-only inputs and HTML composition;
Markdown owns `toon_fence_renderer`, including its transport limits.

The existing tooling CI also builds the wheel and sdist once on Python 3.15.
`tests/test_distribution.py` reuses CaChereCyCle's SHA-verified
`cccclib/distribution.py` inventory API, checks required library paths and
rejects shipped test/example/report sources. It compares installed module
bytes with the checkout and uses `cli_args` to install the wheel without
dependencies into a temporary directory. An isolated interpreter outside the
checkout must import the installed PSWB and pswlib, not the source tree;
rendering through the pinned Markdown provider must match the checkout.
The distribution contract requires the exact approved Python payload, verifies
wheel and sdist source bytes against the checkout, and rejects runtime
dependencies in wheel metadata. A disposable mutated wheel renames the market
module to the retired root path and adds an unapproved module and example input;
the same CCCC-backed contract must identify each defect. The mutated archive
is never installed. No independent CLI, runtime dependency or new workflow is introduced.

```python
import markdown as md
import ascii_artist as aa
import dragowing as dw
import toon_format
import pswlib.theme
from pswlib import render_market as market

body = md.markdown_to_html(source, fence_renderers=market.fence_renderers(
    markdown=md, ascii_artist=aa, dragowing=dw, toon=toon_format))
page = pswlib.page.render_document(title="RenderMarket", theme="github-like", trusted_html=body,
                          css=pswlib.theme.core_css("github-like") + market.fragment_css(
                              body, ascii_artist=aa, theme="github-like"))
```

The host supplies the official `toon_format` module when it chooses TOON input.
It is an optional provider, not a PSWB package dependency; importing PSWB or
RenderMarket does not import it. Without this provider, a `toon` fence remains
ordinary escaped code. Callers needing only PSWB blocks or mathematics can omit
ascii_artist and DRAgoWing. The host may instead use the returned callbacks with
its own document wrapper. Use `market.fragment_css()` on the already-rendered
fragment to include only the needed page, flow and static chart styles. A
DRAgoWing SVG image remains at native width in a local scroll region; its
labels are not shrunk to fit the page. The helper neither parses Markdown
again nor changes provider output, and `render_document()` uses the same path.

### Markdown-owned document structure

Use Markdown's `section`, `table`, `details` and `code_block` builders for
generated prose and structure. Trusted authored layouts can also place that
content in `markdown="1"` containers. Markdown compiles the whole fragment,
including selected rich fences; PSWB receives the HTML for publication:

````python
source = """<div class="ui-grid" markdown="1">
<article class="ui-card" markdown="1">
### Fraction {#fraction}

```toon
math:
  frac[2]: x,2
```

Caption &lt;source&gt; &amp; value.
</article>
</div>
"""
body = md.markdown_to_html(source, raw_html=True, attr_list=True,
    fence_renderers=market.fence_renderers(markdown=md, toon=toon_format))
page = pswlib.page.render_document(title="Report", theme="github-like", trusted_html=body,
                          css=pswlib.theme.core_css("github-like") + pswlib.page.page_fragment_css(body))
views = pswlib.components.component_parts("views", [{"source": "tools/#report", "document": page}],
                           at="tools/index.html")
screen = pswlib.page.render_document(title="Tools", theme="github-like",
                            trusted_html=views["html"], css=views["css"])
screen = pswlib.page.add_part(screen, {"js": views["js"]})
````

`raw_html` and `attr_list` are explicit trusted-input options; ordinary
conversion still escapes raw HTML. Provider-returned HTML remains unchanged
by Markdown's prose entity handling, so MathML and escaped token text survive
inside the authored containers. The existing distribution regression exercises
this path with the declared Markdown and official TOON sources, then compares
the complete fragment, document and view bytes from the checkout and installed
wheel outside the repository. No extra renderer or runtime is required.

## Compact workshop inspector

Hosts that expose intermediate data and per-target appearance can compose
`pswlib.element_appearance.studio_inspector_html()` in the same preview
workspace. Its native `details` starts closed; pass only markup produced by
reviewed renderers. A host supplies its own read-only projections (for example,
original cells versus evaluated values) and its existing save/open actions.

Use `element_appearance_controls_html()` and its binder for the supported
target, native color picker, offered font choices, size, and local reset.
Use `reset_all=False` if reset is scoped to the selected target. Read and
write only the appearance fields; never replace the host's domain record with
the appearance projection. Keep the Markdown + TOON original authoritative
and only transfer appearance to other formats where it can be represented.

Prose may use one named `document-block` per TOON fence. Give it a stable
`id`, Markdown `text`, and optionally one `appearance` with `color`
(`#RRGGBB`), `font`, `size` (px), `bold`, and `italic`. With no override,
text color follows the theme, and the browser uses Meiryo with a system
fallback. HTML and paged HTML can render the appearance; terminal output
keeps the Markdown text and does not promise screen typography. Other Office
formats do not implicitly acquire support.

## TOON input for rich blocks

Authors use a `toon` fence with exactly one display name. Its value is the
content for that display. `math` takes expression data, `blocks` takes a PSWB
block list, and selected figure providers add their existing kinds:

| Provider selected by the host | Display names |
| --- | --- |
| Native mathematics | `math` |
| PSWB page blocks (`blocks=True`) | `blocks` |
| PSWB static caption composition | `caption` |
| PSWB montage of several blocks | `montage` |
| ascii_artist | its `FIGURE_KINDS` (`flow`, `axis`, `tree`, `terminal`, …) |
| DRAgoWing | its `FIGURE_KINDS` (`bar`, `series`, `matrix`, `graph`, …) |
| The host's own owners (`kinds=`) | names the host passes, e.g. `ffss` for an FFSS circuit drawn by DRAgoWing |

Write `diagram:` or `bar:` with the corresponding fields indented under that
name. There are no `renderer`, `value`, `schema`, `kind`, `data` or `args`
wrappers in authored TOON. An axis gets its machine schema internally. A panel's
`figures` list contains the same single-name records, for example `grid` and
`axis`; the existing owner still rejects a panel nested in another panel.
Conflicting names from selected providers are rejected rather than overwritten.
`kinds={name: callback}` lets a host route one more display name to the
provider that owns it: the callback receives the decoded value and returns
trusted HTML. RenderMarket only composes; it neither computes nor draws.
The display name is explicit: numeric fields do not guess a chart type.
The old two-field TOON envelope is rejected. Existing JSON figure fences retain
their separate machine interchange contract.
These names select existing constructors; the host's chosen revision and source
subset still control availability. `multi-series` and `gif-series` need a
DRAgoWing revision that implements them. GIF output also needs its optional GIF
module, and newer numeric matrix validation needs its selected SakAnalytics source.
The compact adapter does not fetch missing modules or substitute another
implementation. A live editor may retain refused input as escaped source.

For example, a card with text can be written without JSON braces or quoted keys:

````markdown
```toon
blocks[1]:
  - type: card
    title: 進捗
    blocks[1]{type,text}:
      text,入力形式をTOONに変更しました
```
````

### Nine-slice decoration

Wrap one Markdown fragment or one selected block such as `math`, `bar` or
`caption` in `frame`. The document supplies its own image.

````markdown
```toon
frame:
  image: /assets/trim.png
  slice: 8
  markdown: "**確認** 内容に合わせて高さが変わります。"
```
````

The browser keeps the corners and tiles the edges with CSS `border-image`.
`slice` sets the source cuts and visible border widths in pixels (1–64).
Use `slice[4]: 8,12,8,12` for top, right, bottom and left in CSS order.
`repeat` defaults to `round` (whole tiles). Choose `repeat` for unscaled tiles,
`stretch` to extend each edge or `space` to distribute gaps.
The center is transparent unless `fill: true` is set.

Use a local PNG, GIF, WebP, JPEG or SVG path (ASCII letters, digits, dot,
underscore, slash and hyphen), or a quoted raster data URL with Base64
within the TOON fence limit. No external URLs or custom CSS. Markdown uses
the provider's default escaping. Nested frames and montages inside frames
are rejected. A terminal renders the content without decoration.

### Static captions (no animation)

Use one `caption` value rather than a different block for every typographic
preset. The `figure`/`figcaption` pair is native HTML; the image, when present,
is delegated to Markdown's image converter and its URL policy (an embedded PNG aside, below). The browser
handles the native CSS layout, wrapping, outline, paint order, and aspect ratio.
Use ordinary Markdown or existing card/table/list/bubble/flow components for
structured information instead of putting diagrams or slide layouts in captions.

````markdown
```toon
caption:
  surface: translucent
  position: bottom
  runs[2]:
    - text: "編集は "
    - text: 5分
      tone: yellow
      size: large
```
````

Use either `text` or 1–16 `runs` with `text`, optional `tone` (`normal`,
`yellow`, `red`, `blue`) and `size` (`normal`, `large`). Text is escaped,
newlines are preserved, and the combined text is limited to 600 characters.
Choose `surface` (`none`, `white`, `black`, `band`, `translucent`, `outline`,
`blue`), `outline` (`none`, `thin`, `thick`), `position` (`top`, `center`,
`bottom`), `align` (`start`, `center`, `end`), or `ratio` (`16:9`, `9:16`).
Optional `image` is a Markdown image, e.g. `![背景](frame.png)`, or a path
(decorative, empty alt). Markdown's URL policy refuses `data:` addresses, with
one form checked by PSWB itself: an embedded PNG, quoted, alone or as
`"![背景](data:image/png;base64,...)"`, under the image studio's rule for an
image layer (`data:image/png;base64,` then padded Base64 that starts with the
PNG signature, at most 12,000,000 characters). Any other `data:` address is
refused; a terminal names an embedded PNG by its alt text, or `PNG`.
Without an image the frame has a dark background.
Ratios are preferred; long captions may grow rather than being clipped.

`render_document` and `fragment_css` include the same caption CSS when the
rendered fragment contains a caption. A host accepting live edits can preload
`market.caption_css()` independently, including with `blocks=False`, so
newly typed captions receive the existing CSS even if none was in its initial
document. This does not import the full PSWB host to decode a caption.

BlueProbe checks emitted caption text, placement attributes and escaping.
BrowserTestKit checks the real layout at 320/1280 px in both existing themes,
allowing only the explicitly intended image/caption overlap; a displaced
caption must fail. The static style choices are not proof of pixel-perfect
reproduction, contrast on every photo, face detection or video export. There
is no media player, animation, timeline or new dependency.

### 🗂 Montages: several blocks side by side

`montage` puts several blocks of the same page on one responsive grid of
`.ui-card` cards, each with an optional corner `tag`. Every block is written with
the page's own display names (`graph`, `caption`, `diagram`, …) and is still
drawn by its owner; the montage only places the cards. Wide pages show up to
`columns` (1–4, default 3) cards per row; narrow pages fall back to fewer
columns through the native CSS grid, and DRAgoWing images shrink to their card
(scroll-strip packets stay on their edges because they are placed in percent).

````markdown
```toon
montage:
  title: ネットワークの動き
  columns: 2
  items[2]:
    - tag: L2
      graph:
        title: ARP
        nodes[3]: pc-a,sw,pc-b
        edges[2]:
          - [2]: pc-a,sw
          - [2]: sw,pc-b
    - tag: L3
      caption:
        text: DHCP
```
````

An item holds an optional `tag` (up to 24 characters) and 1–3 named blocks,
drawn in the written order; a montage has 1–16 items, an optional `title`, and
never contains another montage. In a terminal the cards follow one another as
`── ① [L2] ──` sections, each block in its own owner's text form.

The official codec owns indentation, quoting, arrays and strict decoding.
`[n]` declares the number of array items; its `dumps()` function writes these
counts for machine-generated input. Pass a Python value through that codec:

```python
blocks = [{"type": "text", "text": "処理が完了しました"}]
source = md.code_block(toon_format.dumps({
    "blocks": blocks,
}), "toon")
page = market.render_document(source, markdown=md, toon=toon_format)
```

Markdown's TOON adapter checks a 65,536-byte UTF-8 input limit before strict decoding and requires
exactly one registered display name. The provider's `object_hook` counts each completed
object plus its members, stopping above 8,192; this bounds repeated tabular
object expansion during decoding. The internal JSON transfer is capped at
262,144 UTF-8 bytes while encoding, including repeated column names. These are
composition limits; each existing renderer retains its own schema,
size limits and escaping. A document cannot select an import, raw HTML or an
unregistered renderer. RenderMarket supplies the existing figure envelopes
internally, then calls the original bounded figure callbacks. Chart constructor checks, schema checks and
interactive figure IDs remain with the same providers. JSON is the internal
transfer to those existing callbacks; no alternative parser or renderer is added.

The existing source acquisition stages the official
[`toon-format/toon-python` at `536a508`](https://github.com/toon-format/toon-python/tree/536a508d486847cb01ec1869cf21d1f7556b0db0)
and its license as SHA-verified test inputs. There is no copied TOON parser.
The existing Python 3.12/3.15 integration checks hand-authored input, official
codec round trips, output equality with each native renderer, invalid input,
both themes and shared interactive figure IDs. The distribution check renders
TOON from the installed wheel outside the checkout.

The static page uses DRAgoWing's pinned SVG renderer and needs no JavaScript.
For interactive output, the host explicitly supplies a trusted
`figure_renderer(spec, *, div_id)` callback. RenderMarket does not choose
a library, load a remote script or generate a chart initializer. For example,
use the existing generic HTML mount with MAKIMONO's delivered Plotly module:

```python
from pswlib.browser import mount_html

def mount_figure(spec, *, div_id):
    return mount_html("div", id=div_id, module="./assets/plotly.js",
                      entry="newPlot", args=(spec["data"], spec.get("layout", {}),
                                             spec.get("config", {})),
                      attrs={"class": "ui-panel"})

page = market.render_document(source, markdown=md, dragowing=dw,
                              figure_renderer=mount_figure)
```

The host serves the verified module and owns the rendering contract. A plain
Markdown viewer displays custom fences as code. The integration tests check
the generated local module mounts; actual library rendering is a browser test.

### Graph margins in a composed document

Pass graph margins (px) through the existing DRAgoWing fence; RenderMarket forwards
the same validated figure to its owner:

```python
source = dw.figure_markdown(
    "graph", nodes=["申請", "審査", "完了"],
    edges=[["申請", "審査"], ["審査", "完了"]], directed=True,
    margin={"l": 128, "r": 48, "t": 96, "b": 80},
)
page = market.render_document(source, markdown=md, dragowing=dw)
```

The shared integration pins DRAgoWing
[`fd0f3dc`](https://github.com/myon-bioinformatics/DRAgoWing/commit/fd0f3dc19c16713f564c626d4b4369398636bdd8)
and its SVG backend together, plus ascii_artist
[`0d2f74a`](https://github.com/myon-bioinformatics/ascii_artist/commit/0d2f74ad7cc7170b964012097e5f5ae7c03fc734).
It checks both themes through the actual Markdown/SVG path: all four margins
reach the plot bounds, graph labels and markers are outside the axis clip,
edges retain their clip, and negative/boolean margins are rejected. The
Python 3.12/3.15 topology evidence includes the chosen margins. These are SVG
structure checks; the consuming page still needs browser layout verification.
Review controls compose PSWB's existing `card`, `table`, `checkbox` and
`ui.js` `copyText`; BrowserTestKit owns measured geometry and overlap policy.

## The same document in a terminal

`render_terminal` is the terminal counterpart of `render_document`: the same
Markdown source and providers, drawn by Markdown's `markdown_to_terminal`.
`terminal_fence_renderers` gives each owner's text callback. ascii_artist draws
its figures as ANSI, or plain text with `color=False`, through `figure_render`
(the `ascii-figure` fence and the TOON figure names alike). DRAgoWing draws its
charts with `figure_fence_text` (█ bars, ▁▂▃ series, shaded grids, edge lists),
PSWB draws page blocks with `pswlib.page.page_fence_text` (boxes, ruled tables through
ascii_artist's `render_table` — emoji-aware widths, centred headers — ▕██░░▏
progress) and captions with `caption_text` (tone colors only with `color=True`),
and math reads as one line through Ironmate's `mathml_text` (`x₁/2`, `E = mc²`),
for the `mathml` fence and TOON `math` alike. Each text form is checked by the
same function as its HTML form first. A DRAgoWing without `figure_fence_text`
keeps its charts as source (`None`). A caller's `kinds` callback returns text
or `None`.

```python
text = market.render_terminal(source, markdown=md, toon=toon_format,
                              ascii_artist=aa, dragowing=dw, width=80)
print(text)
```

## Compare independent graph records

The optional `cards=[(title, markdown_source), ...]` argument to
`render_document()` accepts up to eight cards. It reuses PSWB's existing
responsive `ui-grid` and `card`; card titles are escaped, bodies go through the
same Markdown provider, and the normal source follows the cards. All fragments
share a single renderer registration, so interactive figure IDs remain unique.

The existing CI combines the SHA-verified TaxOntOy relation table, TopOntoLogy
summary, ONTO and OnTautoLogy graph APIs, DRAgoWing graph/SVG renderer, Markdown
and native MathML. Two synthetic graphs (diamond and directed cycle) both have
independent cycle count 1, but only the latter has a directed hierarchy cycle.
The producer's actual report determines the displayed status and colors;
RenderMarket does not classify or calculate topology. The integration checks
original node IDs, edge order, directed arrows, actual SVG paths/markers,
MathML structure and both themes. It publishes topology JSON and HTML for
Python 3.12 and 3.15 to the existing runtime evidence artifact and verifies
semantic parity. No browser-pixel equivalence or live CI topology is claimed.

## Comparison cards with observed values

Compose the existing bar figure and stat tiles in one responsive card. No
second bar renderer or percentage calculation is necessary. The following
numbers are fixed display inputs (not a new CI measurement). The producer
supplies both the observations and the reported difference.

```python
chart = dw.figure_markdown("bar", labels=["#201 統合後", "#202 統合後"],
                           values=[416, 369], orientation="h", value_suffix=" 秒")
stats = md.code_block(json.dumps([{"type": "stats", "items": [
    ["観測時間差", "−47 秒"], ["観測短縮率", "11.3%"]]}],
    ensure_ascii=False), "pswb-blocks")
page = market.render_document(
    "固定表示例。ランナー負荷を統制した比較ではありません。",
    markdown=md, dragowing=dw,
    cards=[("Python 3.15・JUnit テスト工程", chart + "\n\n" + stats)])
```

The same fences are usable inside a trusted Markdown card container with
`markdown="1"`. DRAgoWing owns the numeric axis and SVG; PSWB owns the card,
stats and local scrolling; Markdown owns prose and tables. The fixture tests
the actual pinned renderers on Python 3.12/3.15 and checks the card and local
scroll with the existing BTK Chromium lane at 320/1280 px and both themes.
No new page, runtime API, dependency or rendering engine.

## Native display mathematics and composed diagrams

Use expression values for authoring. A fraction with the subscripted numerator
`x₁` and denominator `2` is:

````markdown
```toon
math:
  frac[2]:
    - sub[2]: x,1
    - 2
```
````

A matrix uses ordinary rows of values:

````markdown
```toon
math:
  matrix[2]:
    - [2]: 1,0
    - [2]: 0,1
```
````

A `toon` fence with no key draws one formula line, for example `x_1/2` or
`"H"_2"O"`. Bare letters are italic and quoted text is upright. The existing
`math:` tree stays valid for notes that already use it.

The same values are directly usable from Python:

```python
from ironlib import mathml as m

expression = {"frac": [{"sub": ["x", 1]}, 2]}
mathml = m.formula(expression)
source = md.code_block(toon_format.dumps({
    "math": expression,
}), "toon")
```

`formula()` returns validated display MathML. Strings become identifiers and
finite numbers become numeric tokens. Each operation is a one-key dictionary:

| Operation | Value |
| --- | --- |
| `frac`, `sub`, `sup`, `root`, `under`, `over` | exactly two child expressions, in MathML order |
| `subsup`, `underover` | exactly three child expressions |
| `row` | a nonempty list of child expressions |
| `sqrt` | one child expression |
| `op`, `text` | a string or finite number for an operator or prose token |
| `matrix` | nonempty rectangular rows of child expressions |

For instance, `{"row": ["x", {"op": "+"}, 1]}` expresses `x + 1`.
Strings are literal tokens, not an infix language or executable expressions.
Python lists and tuples are accepted for child arrays. Booleans, null values,
unknown operations, incorrect child counts and ragged matrices are rejected.
Conversion bounds traversal to the same 256-node / 24-level limits as the
existing validator, including programmatic cycles; the resulting MathML has
the existing 16,384-byte limit.

The lower-level `mfrac`, `msub`, `matrix` and other tag functions remain useful
when composing ElementTree elements. `math()` validates and serializes them,
and a `mathml` fence accepts an existing MathML document. All authoring paths
share validation and escaping; arbitrary tags and attributes are not input
parameters. A rendered math block can be focused and scrolled horizontally
without reducing its native font size.
The browser owns typography; PSWB validates a bounded presentation subset:
identifiers, numbers, operators, text, rows, fractions, roots, subscripts,
superscripts and under/over limits. All arbitrary attributes and foreign elements,
DTD, processing instructions, and malformed structures are rejected. No TeX
conversion, inline dollar-math parser, mathematical evaluation or external assets.
The existing Markdown fence hook supplies the only transport. PythDRagoras owns
proposition evaluation, and execution owners supply actual timing/identity records.

The Chromium platform test generates fractions, subscripts, a matrix and a long
sum through TOON and compares the complete document with the native MathML
path. At 320px and 1280px in `github-like` and `terminal`, BrowserTestKit checks
leaf/cell geometry, readable size, containment and local scrolling. Deliberate
overlap and clipped overflow are rejected by the same checks. This establishes
the tested Chromium contract; it does not claim browser-independent glyph
metrics.

The existing CI exercises illustrative workflow rows, native column labels,
time intervals and the same matrix as cells and 3D height. The new math fixtures
exercise conjunctions, critical-path notation and aggregate propositions. The
ascii_artist pin in this branch is `2d4a6fe696e77e05a3253a792c51c2ba15c7b3e1`
(blob `18b5414c459878ed6be3e7843939713b814035a1`). Older cited pins describe
historical verification only. These fixture checks verify DOM identities,
colors and math elements. The separate Chromium checks above cover glyph
geometry; neither uses live CI timing as mathematical input.

Storage is independent: pass the Markdown string directly, read a file or
stdin, or use CaChereCyCle's verified temporary compression:

```python
from cacherecycle import temporary_compressed
import markdown as md
import ascii_artist as aa
import dragowing as dw
from pswlib import render_market as market
# source is Markdown supplied by the caller.
with temporary_compressed() as cache:
    cache.write(source.encode('utf-8'))
    with cache.restore() as raw:
        html = market.render_document(raw.read().decode('utf-8'),
                                      markdown=md, ascii_artist=aa, dragowing=dw)
```

PSWB's static page blocks reuse their existing validation and HTML helpers.
Only the host can register a renderer. The document cannot choose a Python
import, executable code, raw HTML or an arbitrary Plotly specification.
Script-dependent runbooks/journals require their existing page host. Progress
and tab IDs should be unique within a document.

The integration test uses the actual, test-only fixed source files from
Markdown, ascii_artist, DRAgoWing and QueRyu and compares the same document
rendered from a string, TemporaryFile and verified cache. The ascii_artist generic figure API is checked at merged commit `fd3e60c8b65e0815e6b0577d5f5d809a28e69129` (blob `68e8d49842d2f7e1895efa459c9705218e94a746`).
DRAgoWing is pinned by that MAKIMONO definition at `bf94e12d67bb5c53d21285b0cee531e462d0f2f0`, including its own stdlib static SVG renderer `dragolib/static_svg.py`; Markdown retains its existing test-only snapshot. CI checks the
exact Git blob for each staged file and exercises 3.12/3.15. No new runtime vendor.
RenderMarket registers one ascii_artist figure callback instead of separate flow
and axis callbacks; ascii_artist continues to own its independent producer APIs.

The same callback now also renders a grouped card DAG using ascii_artist #139.
The illustrative agent flow has explicit true/false relations and dashed
references to four supporting capabilities. The two unlabelled adjacent-row
connections use the canonical SVG route and arrowhead; named or nonadjacent
relations retain the canonical local-arrow representation. The sample does not
execute tools or infer permissions. BlueProbe observes exact node and edge
identities, arrowheads and styles in the real document; xprobe checks mutated
edges, missing heads and a dangling endpoint. No duplicate graph renderer,
new fence, page or dependency is introduced. Actual horizontal port routing,
interactive editing, and browser layout are not claimed by this integration.

The host repository already vendors `cli_args.py` for **test-side** command
construction. The integration regression imports it from `tests/support.py`
and uses `run_cli(..., python_options=("-I", "-S"))` for the isolated
subprocess. Tests compare direct string, file (including Japanese filenames),
UTF-8 stdin and verified cache inputs through the same API. No public report
CLI, local subprocess wrapper, shell or extra runtime dependency is needed.

This reuses the existing tested vendor at the SHA already recorded in
`vendor.lock.json`; there is no reason to repin solely to call `run_cli()`.
If a future requirement needs a CLI-args API missing from that pin, update the
approved vendor source and its recorded blob/license proof together, then
retest the real consumers instead of maintaining a second argument parser.

DOM/HTML/SVG contract checks are not a screenshot comparison or 3D browser run.

## 状態一覧・差分・変更前後の図

既存CIの統合回帰は、次の3種類を同じMarkdown入口から描画して検査します。

| 表現 | 再利用する部品 | 入力 |
| --- | --- | --- |
| 状態記号・名前・説明の一覧 | ascii_artist `checklist` | `label`, `state`, `note` |
| 削除・追加の文字列 | PSWB `revision_html()` | `old`, `new`, 任意の読み上げ用ラベル |
| 変更前後の箱と矢印 | ascii_artist `diagram`, `layout="cards"` | 明示した節点・行・辺、既存の `tone`, `icon` |

追加した機能は、既存の `revision_html()` を `pswb-blocks` と `pswb-page/1`
から呼ぶアダプターだけです。既存の削除線・強調・折り返し・読み上げ用ラベルを
そのまま使用し、`page_fragment_css()` が必要なCSSを選びます。
描画器・実行時依存・公開ページ・ワークフローは増やしません。

````markdown
```pswb-blocks
[
  {
    "type": "card",
    "title": "ファイルの移設",
    "blocks": [
      {
        "type": "revision",
        "old": "− scripts/bracket_chunk.py",
        "new": "+ talklib/bracket_chunk.py",
        "old_label": "削除",
        "new_label": "追加"
      }
    ]
  }
]
```
````

`old` / `new` は必須の文字列で、それぞれ4000文字以内です。空文字列も使えるため、
追加のみ・削除のみを表せます。任意の `old_label` / `new_label` は100文字以内の
空白だけではない文字列、`id` は既存の要素ID規則に従います。ラベルは読み上げ用です。
画面上にも記号を出したい場合は、上例のように `old` / `new` に `−` / `+` を含めます。
HTMLはエスケープされ、未知のキー・重複JSONキー・不正な入力は拒否されます。

### RFP・検証範囲

状態一覧と構造図は、既存のテスト用ascii_artist固定SHA
`fd3e60c8b65e0815e6b0577d5f5d809a28e69129` のAPIで表現できます。
追加前にmain `658744387c0e5a4270667f3f6a8942cdaab3c40e` と進行中の
status-grid変更を確認し、同じ機能を追加しない方針で既存のpinを維持しました。
PSWBの `revision_html()` / `revision.css` は基準SHA
`bd417d48e61e87f9b4c9f371d1887a0770848a37` に存在します。
数値描画はDRAgoWing、Markdown解釈はmarkdownの既存提供元に残ります。

既存の横断回帰は、実際の固定SHAの提供元で状態・文字列・節点・辺を観測し、
状態一覧の項目名改変、誤った移設先、矢印欠落の変異を拒否します。文字列・一時ファイル・
キャッシュ・標準入力の経路も同じテストで確認します。状態は固定入力です。

`tests/integration/pages_browser.py` の既存 `RevisionBrowserTests` は、
320px / 1280px・明暗テーマで新しいブロック入口を検査します。BrowserTestKitの
既存固定SHA `e787027a0a8e5dc952ec99184b1ee0b1ed923653` の
`layout_checkpoint` を使い、長い日本語やパス、削除線、読み上げラベル、
各カード内への収まり、意図的な重なり・画面外への移動と復元を確認します。
一覧・構造図の描画責務と既存のブラウザ検査はascii_artistが持ちます。

## HTML observations and acceptance tests

The shared integration test delegates static HTML observations (selectors, text,
attributes, chart counts and script presence) to BlueProbe's `HtmlTree`, and
uses xprobe's `boundary_cases` / `run_cases` for caller-defined expectations,
including escaped hostile text and invalid input to each registered renderer.
There is no local HTMLParser subclass. XML well-formedness remains with
ElementTree. BlueProbe is an observer, not a full HTML5 validator; xprobe is
not a browser or a sandbox. BrowserTestKit is the owner for actual rendering,
layout and interaction checks. Only test-only source blobs are staged; no
new runtime import or adopted vendor entry is introduced.

## Responsibility of regression tests

PSWB verifies the composition boundary: producer results are accepted by the
editor, rendered with preserved values/labels/missing data, and observed through
BlueProbe or BrowserTestKit. It does not repeat the providers' exhaustive
numeric or text-encoding tests. At the source pins already used in this lane:

- [DRAW heatmap validation and source detachment](https://github.com/myon-bioinformatics/DRAgoWing/blob/dc89355af896c448bef267183315c05bb9ad56b1/tests/test_figures.py)
- [TalkCompress integer widths 1–64 and signedness](https://github.com/myon-bioinformatics/TalkCompress/blob/7fabad65dbb48125515a92a2984b948e518c4245/tests/test_numeric_rows.py)
- [CaChereCyCle character alphabets 1–16 and verified cache](https://github.com/myon-bioinformatics/CaChereCyCle/blob/fef40f5bdf613baa831e4c1ffb421be01b43f51e/tests/test_cacherecycle.py)
- [PythDRagoras rejected approximation budgets](https://github.com/myon-bioinformatics/PythDRagoras/blob/b09e47688f9b2678835dfd485ef065e7cd071e14/tests/test_matrix_factors.py)

Keep representative restored matrix and approximation data and their rendering
contract, but not a Cartesian product of codec parameters that never calls the
page renderer. Aoi is the appropriate owner for provider-only cross-repository
experiments; actual UI interactions remain in the existing BTK lanes.

## Actual runner observation

The canonical `yourself.py` (test-only source at an explicitly recorded Git
commit and verified Git blob) now runs in the **same subprocess** as each 3.12
and 3.15 RenderMarket regression. The test checks that `runner_fingerprint()` reports both the actual interpreter
version and the available GitHub Actions image identity, reusing the same
Python facts in the evidence instead of calling `collect()` again.
`session_facts()` separately checks the executable and local observation time. The CI job exports its expected minor Python
version rather than assuming the image has it installed.

The `render-market-runtime/1` records now use the merged
`yourself.py` runner observation API (Git commit
`b5b12f9cdc449b677411e604c52a95b1170ca057`, verified Git blob
`9d29b7d2accf39e3996761566fe8cf86a98fb5ed`). The actual subprocess
checks the timezone-aware `observed_at_utc` and its allowlisted GitHub
repository, run ID, attempt, job and event SHA against the executing job.
The event SHA is explicitly not assumed to be checkout HEAD. The existing
vendored gh_identity `checkout_tree_identity()` observes the parent checkout
commit and root tree once, before either Python lane. The default Actions
checkout must agree with the event repository and SHA; missing or mismatched
identity fails before execution. Both subprocess records carry the same parent
`checkout` observation, and the orchestrator checks their equality with its
original observation. This identifies the committed tree, not clean or complete
worktree bytes. Both lanes' previous artifacts are removed before acquisition
or identity checks. The evidence contains the observed Python and runner image
information and checkout identity, not raw environment values. It is retained as a short-lived Actions artifact; missing version or
run identity fails the CI lane, while artifact upload on failure remains
best-effort. Username, hostname, raw DMI, package inventory and IMDS data are
not published.

`cli_args.run_cli` still owns command construction/execution,
`xprobe.run_cases` still owns finite case execution and reporting, BlueProbe
still owns HTML/DOM observation, and BrowserTestKit is required for browser
layout evidence. None of these components is replaced by a new local
implementation or long-lived compatibility adapter. This does **not** claim
that a successful run on one runner attests to another machine or future
run. The runner image can change between runs.


## Relative media timeline (music and video/GIF)

The same static PSWB block now renders tracks and clips on one integer-microsecond
time axis. `media_audio_track(notes)` projects a caller-supplied integer-microsecond
score; `media_frame_track(delays_ms, order=...)` uses the existing
`gif_frame_order` and requested frame holds. Gaps, unequal clip durations,
separate simultaneous tracks, and caller-provided playhead position are retained.
The display does not start an independent clock or claim that source holds are
encoded GIF timing. A single track is non-overlapping; use separate tracks for
simultaneous clips. No asset is opened or transmitted.

```python
from ssislib.signal import note_plan  # SciSeqInfSuites, pinned by the host
tracks = [pswlib.study_media.media_audio_track(note_plan("A4 C5 D5 E5")),
          pswlib.study_media.media_frame_track([200, 300, 500])]   # each frame's hold in ms
block = {"type": "media-timeline", "tracks": tracks,
         "duration_us": 1_000_000, "position_us": 500_000}
fragment = pswlib.page.page_fragment([block])
```

The existing `pswb-blocks` fence and page host supply CSS; no extra renderer or
script is required. This is the first shared timeline view/model, not a new
video encoder, scheduler, live editor, or replacement for the existing UTC
appointment timeline. Music/video hosts can later feed their actual player
position into the same contract. The sample and DOM checks are synthetic.

### Clock observations and digital display

Use yourself's `clock_facts()` (Unix seconds, UTC/local timestamp,
timezone and offset) on a Python host. `board_clock(unix_seconds,
offset_minutes)` is the digital projection and retains fractional minutes
for countdowns. A static website obtains the same fields from native
`Date` and `Intl.DateTimeFormat` on the visitor's device; a fixed-offset
world supplies an offset explicitly. The existing board reads exactly one
instant per update, including every zone and gauge. DRAgoWing can consume
the supplied local timestamp for its analog projection. Neither renderer
needs a separate clock or scheduler.

### Reading simultaneous clips

Use the same `tracks` and `duration_us` with
`pswlib.study_media.media_timeline_at(tracks, duration_us=1_000_000, position_us=500_000)`.
The result maps each active track ID to its clip ID. A clip is active on
`[start_us, start_us + duration_us)`. Gaps and the final endpoint select nothing.
Split a wraparound clip at the cycle boundary. The caller chooses whether to loop.
A foot contact, subtitle or job can occupy a lane just like a note or frame.

The existing browser `createMediaTimeline(host).position(us)` returns the same
mapping after `render` and sets `aria-current="time"` on the selected clips.
The host supplies one sample from its player or scrubber to update all views.
As before, overshoot clamps to the end and `null` resets the cursor to zero.
A stopped cursor selects nothing, whereas an explicit zero selects the first
sample. Static Markdown uses the TOON `blocks` list with `type: media-timeline`.
Terminal output lists all intervals in microseconds and marks the current ones
with an asterisk. The source retains the exact timing and labels.

## Numeric array composition and approximation

The existing RenderMarket CI integration now generates one grid and uses its actual matrix for ASCII/cells, heatmap and the optional 3D height graph. The existing dual-runtime regression exercises merged PythDRagoras #109, TalkCompress #258 and CCCC #47 using exact commit and blob checks in ci.yml. It preserves the exact source figure and numeric packet, stores the optional SVD factor record separately, validates the measured reconstruction error and rejects a corrupt cache and an over-budget approximation. It renders restored arrays through the original producers; no new solver, codec, cache, HTML parser, public page or workflow. This is a 3D coordinate spec/HTML host contract, not browser-rendered voxel evidence. The numerical packet encodes binary64, not arbitrary JSON types; shape and display metadata remain in the original figure. Since Aoi #535 the display-independent part of this handoff (numeric packet, separately cached factor record, changed-source and corrupt-cache rejection) runs in Aoi's C004 lane (`tests/test_canonical_package_integration.py::NumericCacheIntegration`); PSWB keeps only the ASCII/cell, heatmap and height projections of the same array and no longer stages TalkCompress.

### Standard basis and approximation panels

The existing report now calls PythDRagoras #112 `identity_matrix` / `matrix_approximation_view`, DRAgoWing #134 `matrix_colors` and ascii_artist #145 `panel`. The identity and approximate grids are ordinary figures; no separate numerical solver, equation renderer or page. Formula is plain Unicode text and the original remains authoritative. The integration also round-trips every explicit width from 1 through 16, signed and unsigned, through TalkCompress #261 packets, CCCC #50's existing byte cache, and an explicit alphabet of 2**width symbols. The 4-bit and 6-bit cases use hexadecimal and 64-symbol alphabets, and a separate 10-bit example retains integer values 0–999; leading-zero formatting belongs to the caller. These are exact byte/value round trips, not standard hex/Base64 wire formats or a guarantee of smaller UTF-8/token size. TalkCompress supports explicit integer widths 1–64; CCCC accepts explicit power-of-two alphabets up to 65536 symbols (1–16 bits per symbol), with the existing built-in 64/128/4096 alphabets unchanged. SHA pins and blobs are in the same existing CI lane. Tests observe real HTML cell coordinates, values and colors, not screenshot or 3D browser equivalence.

## Actual acquisition and queue record diagrams

The existing CI integration runs QueRyu #121 at the merged commit
`03b7b8196f07695a84f0f59db60e226010390a6d` with deterministic local fixture
inputs. It calls `acquire_required()` and a temporary SQLite `TaskQueue`
(failed attempt, explicit retry, succeeded attempt). This is a local
execution record, not a measurement of a live provider or an authorization
to repeat side effects. The existing renderer consumes the read-only
projections without replaying selection or claiming work.

For a caller that already has records, the same path is:

```python
from queryulib.diagram_records import acquisition_diagram_data, queue_history_diagram_data
import markdown as md
import ascii_artist as aa
from pswlib import render_market as market
source = aa.figure_markdown(aa.make_figure("diagram", **acquisition_diagram_data(report)))
source += "\n" + aa.figure_markdown(aa.make_figure("diagram",
    **queue_history_diagram_data(status, history)))
html = market.render_document(source, markdown=md, ascii_artist=aa)
```

Review fact keys and task IDs before publication. Projection omits source
values, result bodies, worker identity and lease tokens; it does not establish
dependency edges, truth, an atomic snapshot or the right to retry. Missing
attempts are not filled in. The existing test stages only verified canonical
QueRyu files, with exact Git blobs in ci.yml; it adds no runtime vendor.

For the same reviewed task and observation scope, the test keeps the before
and after figures separately using CCCC's existing `BinaryCache` with SHA-256
of normalized UTF-8 figure JSON as the caller's key. It checks restored
bytes against that digest, validates the figures using ascii_artist,
compares their HTML, and uses its existing `diagram_diff()` and
`compare_diagram_figures()` to observe added/changed/unchanged records.
BlueProbe inspects the actual document; xprobe checks incorrect edges,
attempt identity/state and cache corruption. The temporary cache is not a
new persistent evidence store or a guarantee of freshness; a production
caller must retain snapshot scope, source revision and authorization.
No new page, workflow, renderer, dependency or browser layout claim.


## 移設耐性・名前変異の報告図

[relocation_diagnostics.md](../tests/fixtures/relocation_diagnostics.md) は、最小チェックアウト、公開入口集約、ZIP名、CSS/DOM参照、資産移設、隔離実行、変異結果行列の固定作例です。既存の `ascii-figure` と `pswb-blocks` だけを使用し、数値・状態はCI実測ではありません。新しい描画器・依存・公開ページは不要です。

既存のCI内で固定fixtureを読み込み、固定SHAによる横断回帰で図の節点・辺・状態、35セル、明暗テーマのHTMLを確認します。ブラウザでの実寸・重なりはこのDOM検査だけでは保証しません。

## 仮説の原稿と計算後の時系列

`blocks=True`（既定）で `hypothesis` を使うと、計算前に計画名、物質・現象、条件、検証基準、軸と変数・引数の表を書ける。HTML と端末で同じ PSWB の定義リスト・表に展開する。計画名は見出しにせず定義リストの1行目（`検証計画`）に置くので、どの深さの節に置いても見出しの段が飛ばない。

```toon
hypothesis:
  title: 入力が止まってから在庫が半分になるまでの時間は変わるか
  phenomenon: 在庫の減少
  conditions: 流出量を変え、開始時の在庫を揃える。
  criterion: 半分以下になった最初の観測時刻を比べる。
  variables[2]{id,label,unit}:
    t,経過時間,min
    stock,在庫,個
  arguments[2]{id,label,value,unit}:
    initial,初期在庫,100,個
    rate,流出量,null,個/min
  axes:
    x: t
    y: stock
```

必須項目は `title`、`phenomenon`、`variables`、`axes`。物質を扱うときは `substance` を指定する。`arguments`、`conditions`、`criterion` は任意。各変数と引数の `id` は重複させない。軸は変数の ID を参照する。単位の省略は「—」、引数値の省略と null は「未設定」と表示する。引数は検証計画の記述用で、値や式を実行しない。

計算後はホストから、デコード済みの `plan`（`hypothesis` の中身）と同じ単位の観測行を渡す。既存の FFSS `timeline_views` に横軸・縦軸の列名とラベル、単位を一度だけ渡す。計算結果や仮説の採否を自動生成する処理はない。

```python
from fluidlib.timeline import timeline_views
from pswlib.render_market import hypothesis_records

records = hypothesis_records(plan, cases=observations, timeline=timeline_views)
source = "\n\n".join(markdown.code_block(toon_format.dumps(item), "toon") for item in records)
```

`observations` は条件名をキーとし、各条件で時刻順に並べた行のリストを値とする。上記の原稿なら各行に `t` と `stock` が必要。出力は標準の `blocks`、DRAgoWing の `multi-series`、ascii_artist の `terminal` の順となる。計画だけを既存のホストで使うときは `hypothesis_records(plan)` で `blocks` を取り出す。

## Interactive preview (standard / handheld)

The named TOON record `preview` is a PSWB host component (enabled with page
blocks). It places already-rendered provider screens inside either a plain
panel (`standard`) or an original handheld-inspired frame (`handheld`).
No game engine, physics solver, external JS, or new public page is required.
The first regression input is [three stick-figure poses](../tests/fixtures/interactive_preview.toon):
DRAgoWing's existing `spatial` figure draws the supplied lines and circles.
The fixed coordinates are artwork, not an FFSS gait calculation or a
measurement. Use FFSS / PythDRagoras / SSIS output instead when physical
observations are needed.

```toon
preview:
  layout: handheld
  revision: stick-pose/1
  seed: 0
  direction: true
  slider: true
  choices: true
  spell: true
  buttons[2]{action,label}:
    reset,リセット
    next,次へ
  frames[2]:
    - label: 直立
      screen:
        spatial:
          show_anchors: false
          elements[2]:
            - type: circle
              center[2]: 0,3
              rx: 0.4
              name: 頭
            - type: line
              points[2]:
                - [2]: 0,2.6
                - [2]: 0,0
              name: 体
    - label: 腕
      screen:
        spatial:
          show_anchors: false
          elements[1]:
            - type: line
              points[2]:
                - [2]: -1,2
                - [2]: 1,2
              name: 腕
```

Each frame has a label and one already-selected, non-composite provider
record. Use the official codec to serialize the complete stick-figure fixture:
`markdown.code_block(toon_format.dumps({"preview": spec}), "toon")`.
There are 1–32 frames; the four boolean controls default to true.
Previous/next wrap around, up/down advance/decrement the unsigned 32-bit
seed, and changing the seed selects `seed % frame_count`. The slider and
choices select the frame directly. Buttons declare a label and one of
`previous`, `next`, `reset`, `seed`. No author-provided JavaScript is evaluated.
The portable save uses the existing PSWB records.js `saveText/saveState`
kana codec. It records schema version, frame index, seed and a SHA-256
identity of the ordered frames and source revision. It does not contain the
screen data: the same source revision and frame definition must be available
when restoring, but the layout can differ. Invalid or foreign spells leave
the current state unchanged.

The terminal retains a static ordered view of all provider screens.
The HTML host includes a trusted local module for UI state binding; a
script-disabled host still shows the selected initial frame. As with other
interactive PSWB components, the host must permit the trusted inline module.
This finite-frame implementation does not interpolate, execute arbitrary
programs or provide a continuous simulation loop.
