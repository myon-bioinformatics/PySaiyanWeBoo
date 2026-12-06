# 移設耐性・名前変異の報告図

提示資料に基づく固定の表示例です。CIの最新実績・検出率・耐性率ではありません。

~~~pswb-blocks
[
  {
    "type": "card",
    "title": "表示例の集計",
    "blocks": [
      {
        "type": "stats",
        "items": [
          [
            "期待結果",
            35
          ],
          [
            "変異要因",
            3
          ],
          [
            "新規描画器",
            0
          ]
        ]
      }
    ]
  }
]
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "不要な描画依存の撤去",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "old",
        "label": "変更前",
        "rows": [
          [
            "resolve-old"
          ],
          [
            "loader"
          ],
          [
            "drawing"
          ]
        ]
      },
      {
        "id": "resolve-old",
        "label": "Resolve Aoi"
      },
      {
        "id": "loader",
        "label": "vendor ローダー"
      },
      {
        "id": "drawing",
        "label": "描画本体への不要な依存",
        "note": "ModuleNotFoundError",
        "tone": "danger"
      },
      {
        "id": "new",
        "label": "変更後",
        "rows": [
          [
            "resolve-new"
          ],
          [
            "helpers"
          ],
          [
            "minimal"
          ]
        ]
      },
      {
        "id": "resolve-new",
        "label": "Resolve Aoi"
      },
      {
        "id": "helpers",
        "label": "cli_args · gh_identity"
      },
      {
        "id": "minimal",
        "label": "最小チェックアウト",
        "note": "期待: SHA取得成功",
        "tone": "success"
      }
    ],
    "rows": [
      [
        "old"
      ],
      [
        "new"
      ]
    ],
    "edges": [
      {
        "source": "resolve-old",
        "target": "loader"
      },
      {
        "source": "loader",
        "target": "drawing",
        "tone": "danger"
      },
      {
        "source": "resolve-new",
        "target": "helpers"
      },
      {
        "source": "helpers",
        "target": "minimal",
        "tone": "success"
      }
    ],
    "caption": "描画本体が存在しない最小環境でSHA取得を検証する作例。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "重複公開入口の撤去",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "before",
        "label": "変更前",
        "rows": [
          [
            "entry-a",
            "entry-b"
          ]
        ]
      },
      {
        "id": "entry-a",
        "label": "dragowing.py",
        "note": "load_overlap / stdlib"
      },
      {
        "id": "entry-b",
        "label": "draglib/overlap.py",
        "note": "load_overlap / native",
        "tone": "danger"
      },
      {
        "id": "after",
        "label": "変更後",
        "rows": [
          [
            "canonical"
          ],
          [
            "stdlib",
            "native"
          ]
        ]
      },
      {
        "id": "canonical",
        "label": "dragowing.load_overlap",
        "note": "唯一の公開入口",
        "tone": "success"
      },
      {
        "id": "stdlib",
        "label": "stdlib",
        "note": "標準ライブラリ"
      },
      {
        "id": "native",
        "label": "native",
        "note": "内部専門処理"
      }
    ],
    "rows": [
      [
        "before"
      ],
      [
        "after"
      ]
    ],
    "edges": [
      {
        "source": "canonical",
        "target": "stdlib"
      },
      {
        "source": "canonical",
        "target": "native"
      }
    ],
    "caption": "公開入口と内部処理の区別。内部実装の併存を公開APIの重複と混同しない。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "ZIPの元ファイル名を検査",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "zip",
        "label": "不正なZIP内パス",
        "note": "a\\b"
      },
      {
        "id": "filename",
        "label": "filename",
        "note": "a/b に正規化",
        "tone": "danger"
      },
      {
        "id": "orig",
        "label": "orig_filename",
        "note": "元の a\\b を保持",
        "tone": "success"
      },
      {
        "id": "miss",
        "label": "不正入力の見逃し",
        "tone": "danger"
      },
      {
        "id": "reject",
        "label": "ValueErrorで検出",
        "tone": "success"
      }
    ],
    "rows": [
      [
        "zip"
      ],
      [
        "filename",
        "orig"
      ],
      [
        "miss",
        "reject"
      ]
    ],
    "edges": [
      {
        "source": "zip",
        "target": "filename"
      },
      {
        "source": "zip",
        "target": "orig"
      },
      {
        "source": "filename",
        "target": "miss",
        "tone": "danger"
      },
      {
        "source": "orig",
        "target": "reject",
        "tone": "success"
      }
    ],
    "caption": "OSによる正規化と元の入力の違いを示す。実行結果ではない。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "HTML・CSS資産参照の協調変異",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "ok",
        "label": "正常な協調変更",
        "rows": [
          [
            "ok-html",
            "ok-css",
            "ok-class"
          ]
        ]
      },
      {
        "id": "ok-html",
        "label": "HTML"
      },
      {
        "id": "ok-css",
        "label": "移設先CSS"
      },
      {
        "id": "ok-class",
        "label": "新しいclass",
        "tone": "success"
      },
      {
        "id": "url",
        "label": "旧URLが残存",
        "rows": [
          [
            "url-html",
            "url-css",
            "url-class"
          ]
        ]
      },
      {
        "id": "url-html",
        "label": "HTML"
      },
      {
        "id": "url-css",
        "label": "移設先CSS",
        "tone": "danger"
      },
      {
        "id": "url-class",
        "label": "新しいclass",
        "tone": "success"
      },
      {
        "id": "selector",
        "label": "旧セレクターが残存",
        "rows": [
          [
            "selector-html",
            "selector-css",
            "selector-class"
          ]
        ]
      },
      {
        "id": "selector-html",
        "label": "HTML"
      },
      {
        "id": "selector-css",
        "label": "移設先CSS"
      },
      {
        "id": "selector-class",
        "label": "新しいclass",
        "tone": "danger"
      }
    ],
    "rows": [
      [
        "ok"
      ],
      [
        "url"
      ],
      [
        "selector"
      ]
    ],
    "edges": [
      {
        "source": "ok-html",
        "target": "ok-css",
        "tone": "success"
      },
      {
        "source": "ok-css",
        "target": "ok-class",
        "tone": "success"
      },
      {
        "source": "url-html",
        "target": "url-css",
        "tone": "danger",
        "style": "dashed"
      },
      {
        "source": "url-css",
        "target": "url-class",
        "tone": "success"
      },
      {
        "source": "selector-html",
        "target": "selector-css",
        "tone": "success"
      },
      {
        "source": "selector-css",
        "target": "selector-class",
        "tone": "danger",
        "style": "dashed"
      }
    ],
    "caption": "資産への到達とセレクターの一致は別々に観測する。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "DOM名とJavaScript参照",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "base",
        "label": "通常状態",
        "rows": [
          [
            "base-dom",
            "base-js"
          ]
        ]
      },
      {
        "id": "base-dom",
        "label": "DOM ID",
        "note": "action"
      },
      {
        "id": "base-js",
        "label": "JavaScript参照",
        "note": "action",
        "tone": "success"
      },
      {
        "id": "coordinated",
        "label": "協調変異",
        "rows": [
          [
            "coordinated-dom",
            "coordinated-js"
          ]
        ]
      },
      {
        "id": "coordinated-dom",
        "label": "DOM ID",
        "note": "probe_action"
      },
      {
        "id": "coordinated-js",
        "label": "JavaScript参照",
        "note": "probe_action",
        "tone": "success"
      },
      {
        "id": "stale",
        "label": "意図的な不整合",
        "rows": [
          [
            "stale-dom",
            "stale-js"
          ]
        ]
      },
      {
        "id": "stale-dom",
        "label": "DOM ID",
        "note": "probe_action"
      },
      {
        "id": "stale-js",
        "label": "JavaScript参照",
        "note": "action",
        "tone": "danger"
      }
    ],
    "rows": [
      [
        "base"
      ],
      [
        "coordinated"
      ],
      [
        "stale"
      ]
    ],
    "edges": [
      {
        "source": "base-dom",
        "target": "base-js",
        "tone": "success"
      },
      {
        "source": "coordinated-dom",
        "target": "coordinated-js",
        "tone": "success"
      },
      {
        "source": "stale-dom",
        "target": "stale-js",
        "tone": "danger",
        "style": "dashed"
      }
    ],
    "caption": "正当な協調変異と旧参照残存を区別する。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "宣言資産を含む隔離移設",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "original",
        "label": "通常配置",
        "rows": [
          [
            "old-roles",
            "old-chunk"
          ],
          [
            "old-asset"
          ]
        ]
      },
      {
        "id": "old-roles",
        "label": "talklib/bracket_roles.py"
      },
      {
        "id": "old-chunk",
        "label": "bracket_chunk.py"
      },
      {
        "id": "old-asset",
        "label": "tests/fixtures/pd_corpus",
        "note": "研究用コーパス"
      },
      {
        "id": "isolated",
        "label": "隔離した移設先",
        "tone": "success",
        "rows": [
          [
            "new-roles",
            "new-chunk"
          ],
          [
            "new-asset"
          ]
        ]
      },
      {
        "id": "new-roles",
        "label": "probe_pkg/bracket_roles.py"
      },
      {
        "id": "new-chunk",
        "label": "probe_chunk.py"
      },
      {
        "id": "new-asset",
        "label": "corpus/inputs",
        "note": "同一コーパス"
      }
    ],
    "rows": [
      [
        "original"
      ],
      [
        "isolated"
      ]
    ],
    "edges": [
      {
        "source": "old-roles",
        "target": "old-chunk"
      },
      {
        "source": "original",
        "target": "isolated",
        "style": "dashed",
        "label": "xprobe · 協調変異"
      },
      {
        "source": "new-roles",
        "target": "new-chunk",
        "tone": "success"
      }
    ],
    "caption": "配置・名前を変更し、正規ローダーの出力と計算結果を比較する。"
  }
}
~~~

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "diagram",
  "data": {
    "title": "変異実行の責務分離",
    "layout": "cards",
    "appearance": "tinted",
    "connections": "lines",
    "nodes": [
      {
        "id": "legacy",
        "label": "従来の構造",
        "tone": "danger",
        "rows": [
          [
            "custom"
          ],
          [
            "overwrite"
          ],
          [
            "restore"
          ]
        ]
      },
      {
        "id": "custom",
        "label": "独自変異スクリプト"
      },
      {
        "id": "overwrite",
        "label": "原本を直接書き換え",
        "tone": "danger"
      },
      {
        "id": "restore",
        "label": "pytest実行・原本復元"
      },
      {
        "id": "current",
        "label": "変更後の構造",
        "rows": [
          [
            "probe"
          ],
          [
            "temp"
          ],
          [
            "cli"
          ],
          [
            "domain"
          ],
          [
            "pass",
            "detected",
            "invalid"
          ]
        ]
      },
      {
        "id": "probe",
        "label": "xprobe",
        "note": "正規の変異生成"
      },
      {
        "id": "temp",
        "label": "一時領域",
        "note": "宣言済みファイルのみ"
      },
      {
        "id": "cli",
        "label": "cli_args",
        "note": "制限付き実行"
      },
      {
        "id": "domain",
        "label": "既存のドメインテスト"
      },
      {
        "id": "pass",
        "label": "正常",
        "tone": "success"
      },
      {
        "id": "detected",
        "label": "違反検出",
        "tone": "danger"
      },
      {
        "id": "invalid",
        "label": "検証不成立",
        "tone": "warning"
      }
    ],
    "rows": [
      [
        "legacy"
      ],
      [
        "current"
      ]
    ],
    "edges": [
      {
        "source": "custom",
        "target": "overwrite"
      },
      {
        "source": "overwrite",
        "target": "restore"
      },
      {
        "source": "probe",
        "target": "temp"
      },
      {
        "source": "temp",
        "target": "cli"
      },
      {
        "source": "cli",
        "target": "domain"
      },
      {
        "source": "domain",
        "target": "pass",
        "tone": "success"
      },
      {
        "source": "domain",
        "target": "detected",
        "tone": "danger"
      },
      {
        "source": "domain",
        "target": "invalid",
        "tone": "warning"
      }
    ],
    "caption": "基準失敗や未実行を検出成功扱いしない。原本を変異で書き換えない。"
  }
}
~~~

## 変異組合せの行列

M=モジュール名、F=関数名、A=資産配置。各値は期待分類です。

~~~ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "grid",
  "data": {
    "title": "変異検査の期待結果（35ケース）",
    "matrix": [
      [
        0,
        0,
        0,
        0,
        0,
        0,
        0
      ],
      [
        0,
        1,
        0,
        1,
        0,
        1,
        1
      ],
      [
        0,
        0,
        1,
        0,
        1,
        1,
        1
      ],
      [
        0,
        1,
        1,
        1,
        1,
        1,
        1
      ],
      [
        0,
        0,
        2,
        0,
        2,
        2,
        2
      ]
    ],
    "items": [
      {
        "value": 0,
        "char": "o",
        "color": "#32965d",
        "label": "耐性あり"
      },
      {
        "value": 1,
        "char": "x",
        "color": "#ce4b4b",
        "label": "実行失敗"
      },
      {
        "value": 2,
        "char": "!",
        "color": "#d99135",
        "label": "出力差"
      }
    ],
    "row_labels": ["正常実装", "古い関数名", "固定ファイルパス", "両方の違反", "出力へのパス混入"],
    "column_labels": ["M", "F", "A", "MF", "MA", "FA", "MFA"],
    "cell_style": "blocks",
    "show_values": true,
    "caption": "0=耐性あり、1=実行失敗、2=出力差。CI実測値ではない。"
  }
}
~~~
