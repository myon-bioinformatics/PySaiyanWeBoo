# Consumer-owned catalogs

`catalog_document(spec, theme="modern")` is a small, standard-library-only
assembly entry, not another site framework. It reuses `card`, `badge`, `details`
and `render_document`, returns an HTML string and never reads consumer files,
fetches data, executes Node, or writes a site. Consumers own collection,
provenance, transformations, output paths, tests and publication.

## Input and output

The `pswb-catalog/1` object has these fields; unknown fields are rejected:

- Required `schema`, `title` (nonempty text, at most 200 characters), `items`.
- Optional `description` (text, at most 4,000 characters).
- `items`: at most 512 objects. Required unique ASCII `id` (letter first,
  then letters, digits, hyphens or underscores; at most 128 characters) and `title` (200 characters).
- Optional item `summary` (4,000 characters), `category` (100 characters),
  `details` (16,000 characters),
  `links` (at most 32 objects), and `component` with `state` (together; see Component state samples).
- Each link has exactly `label` (nonempty, at most 200 characters) and `href`
  (nonempty, at most 2,048 characters).

Text is escaped, not trusted HTML. Control characters other than newline/tab,
unpaired Unicode surrogates, duplicate IDs and invalid field types fail closed.
Titles supply the native disclosure labels and index link names. Categories are
badges, not a filtering database. Input order is preserved; the input is not
modified. The HTML uses stable, prefixed anchors, a single h1, native links
and native details, so navigation and disclosure work without JavaScript.

Links allow relative paths (including `../`, query strings and fragments) or
credential-free HTTPS URLs. Root-relative paths, protocol-relative URLs,
backslashes, whitespace and other schemes are rejected. Percent-encode spaces.
The renderer does not check whether a destination exists or is trustworthy and
makes no requests. Consumers must validate their evidence files and choose
external destinations appropriately. Links open in the same tab.

There is no base URL rewriting: `./evidence/result.json` stays beside the generated
page under `/repo-a/` or `/repo-b/nested/`. Consumers must emit the referenced
files at the corresponding paths. A copied `pysaiyanweboo.py` is sufficient; the output
embeds only core CSS and its selected theme, and requires no PSWB gallery,
brand image, CDN, JavaScript, Python server or storage at runtime.

## Two examples, one entry

Synthetic analysis-report and project-directory input lives in the existing
Python `EXAMPLES` registry; it is not duplicated repository metadata or measured
research. Both use the same API:

```python
from pathlib import Path
from pswlib.parts import catalog_document; from pswlib.site import example_data

for name in ("catalog-report", "catalog-projects"):
    page = catalog_document(example_data(name))
    Path(name + ".html").write_text(page, encoding="utf-8")
```

Or use the thin CLI:

```sh
python -S pysaiyanweboo.py --example catalog-report > report.json
python -S pysaiyanweboo.py --catalog report.json > report.html
```

`--site` retains its existing role and page set: it writes PSWB's own gallery.
Render these consumer examples explicitly through `catalog_document` or `--catalog`.
`--site` is **not** a consumer site-config reader. The `site.config.json` proposal in
`pages-ownership.md` remains a draft and is not silently implemented here.
Example evidence links are illustrative; the example generator does not invent
research outputs or documentation at their targets.

## Component state samples

A third example, `catalog-states`, names the component state samples the front page's 🧩 Parts shows
(`state_catalog()`; `python -S pysaiyanweboo.py --example catalog-states`). Its items carry two more optional fields,
`component` and `state`, which go together: the item's card then holds that component in that state
(`state_sample_html`). `component` is `card`, `field` or `list`; `state` is `empty`, `error`, `long-title`
(a very long title, Japanese too, with an unbroken token) or `narrow` (a frame 320px wide at most). Unknown values and a repeated
component and state fail closed. Items without them are unchanged, and the sample sheet (`css_source("states.css")`)
is added only when an item names a sample.

Every sample is one element with a stable id and data attributes, so a browser check can find it and measure it:

```
#state-card-empty       data-ui-component="card"  data-ui-state="empty"
#state-field-narrow     data-ui-component="field" data-ui-state="narrow" data-ui-width="320"
```

`state_samples()` is the machine-readable list (`id`, `selector`, `component`, `state`, `width`: 12 entries, one per component
and state). On the front page they are under `#states` (open `ui.html#parts`), with an index `[data-ui-state-index]`
whose links name each sample in `data-ui-sample`; in the catalog each item's section is `#catalog-item-` plus the same id.
Each sample holds real text and controls (a heading or label, a message, a button, an input or links), every control is at least
44px high and wide, the error message is an alert (a field's message is tied to its input with `aria-describedby`),
and nothing is wider than its frame at 320px. `tests/integration/pages_browser.py` delegates contrast (4.5:1 for every text size) and tap-target quality (40px) to the pinned BrowserTestKit `ui_contracts` API. Each named sample must have nonempty, complete observations; the existing PSWB-specific direct-control minimum (without label or inline exceptions), exact sample identities and frame overflow remain product assertions. The existing Chromium lane covers every theme at 320, 390 and 1280px on both pages and rejects deliberately low-contrast and undersized controls before restoring them.

## Adoption boundary

A future markdown consumer can adapt its existing report rows and retain
statistics, image availability, revision metadata and evidence paths. A future
portfolio consumer must first adapt its older `shared_stylesheets()` integration
to Python-generated assets; simply changing its currently consistent old pin
would break that API contract. Neither consumer nor its Pages deployment is
changed by this work. World, motion, flow and local-note behavior is unchanged;
flow generation remains owned by ascii_artist.

## Verification

`python -m unittest discover -s tests -p test_pages.py -v -k CatalogTests` tests schemas,
Unicode/escaping, link validation, deterministic output, source immutability,
portable paths and an isolated `python -I -S` single-file CLI.

The opt-in Chromium `tests/integration/pages_browser.py` suite also tests
both catalogs at mobile/desktop widths over HTTP project subpaths and `file://`,
with JavaScript disabled. It checks native keyboard/repeated disclosure,
Back/Forward, evidence navigation and lack of external requests. Its HTTP
screenshots are written to `build/gradio-dom` for local evidence. The former
Local Gradio DOM CI lane has been retired; these cases can be invoked by Aoi/BTK.
Capacity and installation/runtime speed improvements are not claimed.
