# Switchable layout presets

Pixel values in a layout are choices, not facts. PSWB keeps them as **presets**: named
sets of CSS custom properties in one JSON file (`pswb-layout-presets/1`, for example
`pysaiyanweboo.EXAMPLES["layout-presets"]`; `python -S pysaiyanweboo.py --example layout-presets` prints it). Any preset may be the right one for a screen; the page
lets people switch, and tests try them all.

## The page itself is a preset too

The core reads three layout tokens: `--ui-text` (body font size), `--ui-space` (page, panel
and card padding; the 8 px grid: 8 / 16 px) and `--ui-max` (page width). `EXAMPLES["page-layouts"]`
(`python -S pysaiyanweboo.py --example page-layouts`) is the preset file for them — `comfortable`
(default), `compact`, `wide`, `device` — and the same `css` / radios switch them live. A consumer
ships them in its stylesheet with `write_bundle(..., layouts=spec)` (CLI `--layouts FILE`) and
puts `layout_switch_html(spec)` on the page; the sweep below then says which presets hold at
which widths. The presets API (`validate_layout_presets`, `layout_presets_css`,
`layout_switch_html`) lives in `pysaiyanweboo`; browser verification (`sweep`) lives in
BrowserTestKit (`btklib.layout_presets`).

## Switch live, without reloading

```sh
python -S pysaiyanweboo.py --example layout-presets > layout-presets.json
python -S -c 'import json, pysaiyanweboo as ui; print(ui.layout_presets_css(json.load(open("layout-presets.json"))), end="")'
python -S -c 'import json, pysaiyanweboo as ui; print(ui.layout_switch_html(json.load(open("layout-presets.json"))))'
```

`layout_presets_css` writes the default preset on `:root` and one
`body:has(input[name="ui-layout"][value="ID"]:checked){...}` rule per preset; `layout_switch_html` writes
the radio buttons. Choosing a radio changes the variables at once: no reload and no
JavaScript, also from `file://`. Python is the only implementation. Values are limited to `--ui-*`
lengths (`px`, `rem`, `em`, `%`, `vw`, `fr`), and every preset sets the same variables.

The 8 px grid is the default (`grid8`: 160px tiles, 8px spacing). Other presets are equal
citizens: `compact` (4px), `device` (195px, half of a 390px phone, 6px spacing) and `wide`.

## Sweep: every preset that holds is a candidate

```sh
python -m btklib.layout_presets sweep viewer.html --presets layout-presets.json \
  --items ".ui-matrix-tiles li" --widths 320 384 768 1280 --out candidates.json
```

For each width the sweep clicks each preset's radio like a person would, then checks the
layout: no horizontal overflow, and the `--items` boxes neither overlap nor leave the
viewport. The result (`pswb-layout-candidates/1`) lists, per preset, the widths where it
held or needs a look, and per width every preset that held. Several passing presets are
expected; the command fails only when some width has no preset that holds. A selector
that matches no rendered boxes fails with `no_items`, including when all matching
elements are hidden with `display: none`; an empty inspection is never a passing candidate.

Passing candidates go back into the page: `layout_switch_html(spec, candidates)` (and
`capture_matrix.py --candidates`) label each radio with "ok at …" / "check at …". Nothing is
disabled: a person who prefers another preset, or sees the layout looking off, can switch
and judge for themselves. A machine (Playwright) can do the same by clicking the radios.

## In the capture viewer

`tools/capture_matrix.py` uses the `layout-presets` example for its tile grid by default
(`--layouts` for another file, `--candidates` for sweep labels). the `matrix.css` source reads
`--ui-matrix-col`, `--ui-matrix-gap` and `--ui-matrix-pad`, falling back to the 8 px defaults.

## On the Pages front page

`index.html` carries a live demo in its 🎛️ Try it room (open `index.html#try`): the generated `<style>` (`layout_presets_css`) and the radios (`layout_switch_html`, labeled from the sweep result kept in `pysaiyanweboo._INDEX_LAYOUT_CANDIDATES`). `index.html` itself is
written by `pysaiyanweboo.example_pages()` (`front_document()` over the library's builders) and a test keeps them equal; unit tests keep the CSS and the radios equal
to the presets. After changing the presets or the page, run the sweep, update the labels, and regenerate:

```sh
python -m btklib.layout_presets sweep "file://$PWD/index.html#try" --presets layout-presets.json \
  --items ".ui-matrix-tiles li" --widths 320 384 768 1280 --out /tmp/candidates.json
python -S pysaiyanweboo.py --site build/site && cp build/site/index.html index.html
```

The theme radios beside it use `bindTheme()` from the `ui.js` module. Every theme ships in the same CSS, so the
switch is an attribute change; the choice is remembered in `localStorage` (best effort).
