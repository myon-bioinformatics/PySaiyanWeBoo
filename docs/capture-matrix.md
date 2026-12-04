# Representative Flutter pages and the multi-browser viewer

## Page table (`pysaiyanweboo.EXAMPLES["flutter-pages"]`)

`pswb-flutter-pages/1` lists the representative flutter_navigation_basic pages that
browser-test-kit captures (`adapters/flutter-*.json`): route, emoji key, label, the
published URL and the browser-test-kit adapter id. Routes and emojis follow
flutter_navigation_basic's generated page identities. The `pages` rows are a PSWB
route table, so `pysaiyanweboo.route_table` / `navigation.js` `routeTable` validate them and
`go("🗺️")` resolves by emoji. The adapter ids are the join key with the captures; the
set is checked against browser-test-kit's list by fixture, not by import.

## Viewer (`tools/capture_matrix.py`)

```sh
# browser-test-kit platform-apps artifacts -> BrowserTestKit sheet -> PSWB viewer
python -S pysaiyanweboo.py --example flutter-pages > flutter-pages.json
PYTHONPATH=../BrowserTestKit python -S -m btklib.browser_matrix app-results --out matrix   # default shot width-384
python -S tools/capture_matrix.py --pages flutter-pages.json \
  --report matrix/report.json > matrix/viewer.html
```

If a platform-matrix dataset is available, include its measured observations:

```sh
python -S tools/capture_matrix.py --pages flutter-pages.json \
  --report matrix/report.json --dataset app-matrix/dataset.json > matrix/viewer-with-observations.html
```

One section per page, opened from emoji links (`#/hub`). CSS `:target` shows the chosen
page and all pages are shown without a fragment, so the viewer needs no JavaScript and
works from `file://`. Each page shows one tile per environment (BrowserTestKit's
`tiles/<page>/<env>.png`, relative to `--tiles-base`), the tile difference from the
reference environment, and, with a browser-test-kit dataset, pass/fail and the deployed
build commit that environment saw. Missing captures are marked, failures outlined. The tile column, gap and padding come from switchable [layout presets](layout-presets.md)
(default: the 8 px grid of the capture widths and BrowserTestKit tiles); the viewer offers them as radio buttons.

When a report cell includes an `observation`, its verdict and build take precedence.
Otherwise the dataset is joined by structured OS, channel (or browser), and profile,
matching screenshot directory names without the headless/headed suffix. Legacy exact
environment IDs remain supported. Ambiguous records for the same tile are rejected
instead of silently selecting one observation.

Differences are tile-level hints from BrowserTestKit, not pixel-exact gates. Mobile profiles are
emulation. Inputs are trusted JSON from those tools; text is escaped, page URLs must be
HTTPS and asset/tile bases must be local paths.
