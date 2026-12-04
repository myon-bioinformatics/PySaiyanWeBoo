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

For measured observations, let BrowserTestKit join the actual capture records to
the planned matrix. Supply the adapter directory and the runner plan used during
capture (these values are examples):

```sh
PYTHONPATH=../BrowserTestKit python -S -m btklib.app_comparison app-results \
  --adapters path/to/adapter-directory --runners-json '["ubuntu-26.04","macos-latest"]' \
  --out observed-matrix
python -S tools/capture_matrix.py --pages flutter-pages.json \
  --report observed-matrix/report.json > observed-matrix/viewer.html
```

One section per page, opened from emoji links (`#/hub`). CSS `:target` shows the chosen
page and all pages are shown without a fragment, so the viewer needs no JavaScript and
works from `file://`. Each page shows one tile per environment (BrowserTestKit's
`tiles/<page>/<env>.png`, relative to `--tiles-base`), the tile difference from the
reference environment, and, with a browser-test-kit dataset, pass/fail and the deployed
build commit that environment saw. Missing captures are marked, failures outlined. The tile column, gap and padding come from switchable [layout presets](layout-presets.md)
(default: the 8 px grid of the capture widths and BrowserTestKit tiles); the viewer offers them as radio buttons.

BrowserTestKit is the only owner of observation joins and ambiguity checks.
The viewer reads the canonical `observation` on `cells` and `missing` rows of the
comparison report (missing-row support requires BrowserTestKit #262).
A measured verdict may be present even without a screenshot; an absent
observation is not a pass or fail. The plain screenshot-only matrix remains valid.

Differences are tile-level hints from BrowserTestKit, not pixel-exact gates. Mobile profiles are
emulation. Inputs are trusted JSON from those tools; text is escaped, page URLs must be
HTTPS and asset/tile bases must be local paths.
