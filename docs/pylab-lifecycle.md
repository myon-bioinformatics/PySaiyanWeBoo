# pylab の BFCache 復帰と保持量の検証

[Issue #331](https://github.com/myon-bioinformatics/PySaiyanWeBoo/issues/331) の追加検証。
2026-12-21 に所有者承認で `Local Gradio DOM` CI を廃止した。次の2本は Aoi/BTK から必要時に実行する opt-in の実験として残す。
本番コードの Worker、Pyodide、Python の計算、Plotly の描画を使い、失敗や途中経過も JSON に残す。
旧 CI の `gradio-dom-evidence` / `pylab-retention-evidence` は過去の観測（新規 CI 成果物ではない）。

## 再実行

リポジトリの root で、既存の依存グループと lock を使う。
固定 MAKIMONO（`700fd882f298fc630aa116ce08149bb6b7c99f16`）と、親の `main` に追従する js_adopt から、先に `build/browser-modules/plotly.js`（公式の全部入りを圧縮した Plotly.js）と build receipt を生成する。
親の revision は実行時に確認する。
取得・ESM化は同提供元の既存 builder に任せ、3本のブラウザ検査で同じ生成物を共有する。

```bash
uv run --locked --only-group world-test python -m playwright install chromium
uv run --locked --only-group world-test python tests/integration/pylab_bfcache.py
uv run --locked --only-group world-test python tests/integration/pylab_retention.py
```

実験用に通常 Chromium と既存テスト用の headless shell を用意する。
BFCache は `channel="chromium"`、保持量は `btklib.gif_recorder.launch_chromium()` を使う。
保持量のテストは BFCache と独立に実行し、成功・失敗にかかわらず観測ファイルを保持する。

ローカルに実ファイルがある場合は、既存の `CHAT_MIRROR` 形式を使える。

```text
pyodide/pyodide.mjs
pyodide/pyodide.asm.mjs
pyodide/pyodide.asm.wasm
pyodide/pyodide-lock.json
pyodide/python_stdlib.zip
```

`--mirror /path/to/mirror` または `CHAT_MIRROR` で指定する。未指定の Pyodide は jsDelivr を使う。
Plotly は常に前述の検証済み ESM をローカル fixture と同じサーバーから配信する。
`renderer_options` の `inheritTheme: true` は MAKIMONO が解釈し、PSWB は描画結果やテーマ処理を再実装しない。
CDN の保持量テストでは request interception を使わず、通常の HTTP cache を維持する。
`--chrome /path/to/browser` で既存ブラウザも指定できるが、BFCache では通常版が必要。
headless shell で BFCache が成立しない場合も skip にはせず、理由を記録して失敗する。

## 実 BFCache の3ケース

| ケース | 離脱前 | 実際の履歴復帰後に要求すること |
| --- | --- | --- |
| 環境対照 | 最小 HTML から同一 origin の別 URL へ移動 | document token が同じで、`pageshow.persisted=true`。通常の再読み込みは失敗 |
| pylab の実行中 | load と最初の tick が完了後、次の tick を実 Python 内で保留し、もう1つの tick を UI の queue に置いて移動 | 旧 Worker は終了1回、旧 commands/replies は増えず、queue が解消して `aria-busy=false`。ready なし、run/step 無効 |
| pylab の boot 中 | 実 Pyodide の初期化後、最初の Python sources の HTTP 応答を保留して移動 | 旧 boot が load に進まず、停止状態。遅れて返す sources が旧世代を復活させない |

アプリの2ケースでは、離脱前に編集した定義が復帰後も残り、明示的な「適用」だけで
新 Worker の `boot → load → tick` が走ることを確認する。新しい表示は tick 0 → 1、
実 Plotly の点の y 値も 0 → 1 となり、旧 queue が新しい実験へ流れ込んではいけない。

Playwright は BFCache 復帰後の Page lifecycle をサポートしないため、起動にだけ使い、
移動・履歴戻り・観測は CDP の `Page.navigate`、`Page.navigateToHistoryEntry`、
`Runtime.evaluate(returnByValue=true)` で行う。Playwright が付ける
`--disable-back-forward-cache` はこのテストの起動時だけ外す。
HTTP の GET 回数だけでは HTTP cache による再ロードと区別できないため、
必ず document token と `pageshow.persisted` を併せて検査する。

出力は `build/gradio-dom/pylab/bfcache.json`。対象 commit、ブラウザ・Playwright・
Python・Plotly の版、起動条件、ケース別 snapshot、Worker の履歴、
`Page.backForwardCacheNotUsed` の理由を含む。

## 60回の復旧と GC 後の保持量

`tests/support.py` の共通 Pylab fixture を Pages・BFCache・保持量検査が直接再利用する。別テストの import や AST 解析は不要。warm-up 6回の後に60回、
毎回明示適用、実 tick、5秒の連続実行、停止を行う。停止経路は合成 pagehide、
実 Python load 例外、実 Worker 内の未捕捉例外を順に回し、各20回を測る。
この合成 pagehide は停止処理の保持量測定用で、実 BFCache の証拠には使わない。

5回ごとに実行中と停止後を観測し、全停止経路の定点が得られる。各定点では
`HeapProfiler.collectGarbage` を50 ms間隔で2回実行する。

| 指標 | 測定と判定 |
| --- | --- |
| Worker | 各回の停止後 target 数0。初期・最終 heap snapshot の印付き Worker wrapper 数0 |
| main の JS heap | warm-up 後の基準からの増加が `max(2 MiB, 8 × warm-up 終盤3点の幅)` 以下。実増加量と回帰直線の傾きも JSON に出す |
| main の backing storage / embedder heap | 基準からそれぞれ256 KiB / 1 MiB以内 |
| DOM | 停止時 document 数1、listener 数が基準と同じ、node 数の増加8以内 |
| 新 Worker の JS heap / backing storage | 定点間の幅がそれぞれ1 MiB / 256 KiB以内。isolate ID はそれぞれ別 |
| Wasm | 各新 Worker の実メモリ容量が正の値で同じ。テスト用 view wrapper が `pyodide_js._module.HEAP8.buffer.byteLength` を数値だけ転記 |
| 対照試験 | 終了済 Worker 3個へそれぞれ4 MiBのバッファと数値配列を付けて意図的に保持。増加・snapshot 内の保持経路を検出し、解放後に wrapper 数0と保持量の復帰を要求 |

閾値は短い事前較正に対する回帰検知の余裕であり、小さい増加を安全と断定する基準ではない。
観測した増加量・傾き・定点列を併せて判断する。Wasm 指標は固定した Pyodide 版の
Emscripten メモリ容量であり、`Runtime.getHeapUsage.backingStorageSize` とは別。
後者は ArrayBuffer や external string の領域を含むので、Wasm の容量とは呼ばない。

計測器は通常区間で Worker を配列へ保存しない。Worker の debugger 接続は測定直後に外し、
結果を値として受け取る。heap snapshot では強い参照の経路を解析し、対照試験の
保持配列から Worker への経路も確認する。Worker を終了させる
`Memory.prepareForLeakDetection` は、製品の後処理を代行してしまうため使わない。

出力は `build/gradio-dom/pylab/retention/results.json` と4個の `.heapsnapshot`。
対象 commit、テストの SHA-256、測定条件、全 cycle、各定点、事前閾値、判定、
snapshot の SHA-256 と保持経路を記録する。`--cycles`、`--warmup`、`--seconds`、
`--checkpoint` で規模を変えられるが、短縮実行は60回検証の代わりにはならない。

この検証が扱うのは有限回の特定負荷と JS/Worker/Wasm の観測範囲である。
OS の RSS、GPU、数時間以上の利用、他ブラウザ、Portfolio 固有の全データ量について、
同じ結果を保証するものではない。

## 一次資料

- [Playwright の BFCache 制約](https://playwright.dev/python/docs/navigations#backforward-cache-bfcache)
- [Chromium の full / headless shell](https://playwright.dev/python/docs/browsers#chromium-new-headless-mode)
- [BFCache の lifecycle と persisted](https://web.dev/articles/bfcache#observe_when_a_page_is_restored_from_bfcache)
- [CDP Runtime のプロトコル定義](https://github.com/ChromeDevTools/devtools-protocol/blob/master/json/js_protocol.json)
- [Chrome の heap snapshot と到達可能なオブジェクト](https://developer.chrome.com/docs/devtools/memory-problems/heap-snapshots)
