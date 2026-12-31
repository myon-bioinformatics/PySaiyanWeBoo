# クイズとモード切替 (quiz / mode-panels)

題材を持たない汎用クイズ。単一選択・複数選択・数値・文字入力、即時正誤、段階的ヒント、解説スロット、進捗、スコア、リトライを出す。
問題の生成・モデル参照・習得判定・成績の保存は呼び出し側の責務。既存の一括採点演習は `study` のまま使う。

```toon
schema: pswb-page/1
title: 式の確認
blocks[1]:
  - type: quiz
    id: affine
    questions[2]:
      - question: Var(Y) は？
        choices[3]: "5","20","107"
        answer: 1
        hints[2]: 定数の加算に注目,分散は a² 倍
        explain: 2²×5=20
      - kind: number
        question: g は？
        answer: 9.8
        tolerance: 0.05
        unit: m/s²
        hint: 地球表面
        explain: およそ 9.8 m/s²
        model: free-fall
```

`python -S pysaiyanweboo.py --page spec.toon`（`.json` も可）、`pswlib.quiz.quiz_load`（JSON/TOON テキスト）、または `component_parts("quiz", spec)`。
`kind: multi` は `choices` と零始まりの重複なし索引配列 `answer` を受け取る。順序を問わず選択集合が完全一致した場合だけ正解。
`kind: text` は1行の文字列、または1〜20個の別表記の配列 `answer` を受け取る。大文字小文字、空白、Unicode表記を含め完全一致のみを判定し、意味・数式の同値性は判定しない。
数式の同値性や分野固有の評価は呼び出し側の責務である。

解説スロットは `[data-quiz-explain-slot]`。ホストが既存レンダラの HTML を足す。`model` は `data-quiz-model` に残し、描画しない。

JS 無効時も設問・選択肢・数値欄・文字欄・ヒント・折り畳み解説は読める。`ui-quiz-answered` と `ui-quiz-complete` は一回分の結果であり、習得確定ではない。保存も通信もしない。

## シミュレーション / 解説 / クイズ

`mode_panels_html({"simulation": "...", "explanation": "...", "quiz": "..."}, id="lab")` または

```toon
type: mode-panels
id: lab
panels[3]:
  - mode: simulation
    blocks[1]{type,text}:
      text,条件と観測
  - mode: explanation
    blocks[1]{type,text}:
      text,ノート
  - mode: quiz
    blocks[1]:
      - type: quiz
        id: affine
        questions[1]:
          - question: 2+2?
            choices[2]: "3","4"
            answer: 1
            explain: "4"
```

ラジオタブなのでスクリプトなしで切り替わる。各パネルは `data-ui-mode="simulation|explanation|quiz"`。

## 表示の揃え方と payload

本文は `--ui-font`（Meiryo）、コードは `--ui-font-mono`。`core_css()` と `bundled_css()` は同じトークンを使う。
折り返す分類ボタンは `.ui-choice-nav`、パラメータ行は `.ui-studio-row` のラベル間隔（8px）を使う。
`pswlib.quiz.quiz_css()` と `mode_panels_css()` は該当ページだけに足し、`bundled_css()` には入れない。
