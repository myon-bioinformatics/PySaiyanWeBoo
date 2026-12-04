# Representative Flutter pages and the multi-browser viewer

## Page table (`pysaiyanweboo.EXAMPLES["flutter-pages"]`)

`pswb-flutter-pages/1` lists the representative flutter_navigation_basic pages that
BrowserTestKit captures with caller-supplied adapter definitions: route, emoji key, label, the
published URL and the browser-test-kit adapter id. Routes and emojis follow
flutter_navigation_basic's generated page identities. The `pages` rows are a PSWB
route table, so `pysaiyanweboo.route_table` / `navigation.js` `routeTable` validate them and
`go("🗺️")` resolves by emoji. The adapter ids are the join key with the captures; the
set is checked against browser-test-kit's list by fixture, not by import.

## Viewer (`tools/capture_matrix.py`)

```sh
# browser-test-kit platform-apps artifacts -> BrowserTestKit sheet -> PSWB viewer
python -S pysaiyanweboo.py --example flutter-pages > flutter-pages.json
PYTHONPATH=../BrowserTestKit python -S -m btklib.app_comparison app-results --out matrix \
  --adapters path/to/adapter-directory --page 'flutter-*' \
  --runners-json '["ubuntu-26.04","macos-latest","windows-latest"]' # use the actual capture adapter directory and planned OS list
python -S tools/capture_matrix.py --pages flutter-pages.json \
  --report matrix/report.json > matrix/viewer.html
```

The viewer uses Flutter's representative pages; the explicit page filter belongs here,
not in BrowserTestKit's generic default. BrowserTestKit joins the measured observations before publishing the report, including
observations for missing screenshots. For screenshot-only input without measurements,
use its `btklib.browser_matrix` command instead. The viewer never joins a second dataset.

One section per page, opened from emoji links (`#/hub`). CSS `:target` shows the chosen
page and all pages are shown without a fragment, so the viewer needs no JavaScript and
works from `file://`. Each page shows one tile per environment (BrowserTestKit's
`tiles/<page>/<env>.png`, relative to `--tiles-base`), the tile difference from the
reference environment, and, with measured BrowserTestKit observations, pass/fail and the deployed
build commit that environment saw. Missing captures are marked, failures outlined. The tile column, gap and padding come from switchable [layout presets](layout-presets.md)
(default: the 8 px grid of the capture widths and BrowserTestKit tiles); the viewer offers them as radio buttons.

The viewer reads the `observation` of each captured or missing report row. BrowserTestKit
alone resolves environment identities and rejects ambiguous observations. Unmeasured
verdicts remain unknown; an absent screenshot never becomes an invented measurement.

Differences are tile-level hints from BrowserTestKit, not pixel-exact gates. Mobile profiles are
emulation. Inputs are trusted JSON from those tools; text is escaped, page URLs must be
HTTPS and asset/tile bases must be local paths.
