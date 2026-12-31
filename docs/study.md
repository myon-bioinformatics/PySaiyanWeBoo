# 学習ブロック (study)

題材を持たない学習用の薄い組み立て。カード・native radio・折り畳み解説を表示し、ページ送りは既存の `pager_html` / `pager.js`、回答数は既存の `progress_html` / `busy.js` に委譲する。
問題の選択・生成、復習間隔、習得判定、成績の保存は呼び出し側の責務。
ブラウザー内で回答と採点を行い、未回答と誤答を区別する。JS 無効時も具体例・数式・設問・選択肢・折り畳み解説は読める。

```toon
schema: pswb-page/1
title: 統計の演習
blocks[1]:
  - type: study
    id: variance
    questions[1]:
      - example: Var(X)=5、Y=2X+100
        formula: Var(aX+b)=a² Var(X)
        question: Var(Y) は？
        choices[3]: "5","20","107"
        answer: 1
        hint: 定数の加算に注目
        explain: 2²×5=20
        bound: 分散は非負
```

`python -S pysaiyanweboo.py --page spec.toon` または `component_parts("study", spec)`。
数式は当面 Unicode のプレーンテキストで、HTML/TeX の実行や外部 CDN は不要。
同じページで複数セットを置く場合は一意の id を指定する。
単一画面・長い選択肢は折り返し、ネイティブ radio、回答数の進捗、採点・誤答のみ表示、解説の開閉を提供する。
通常の1論点の復習は1問のセット、大量演習は任意の問題数（最大200問）を渡す。

`page_size` (1..200, default 10) controls the visible range, not the total number of questions. All questions remain in the static document for no-JS reading. Answered count and grades cover the whole set, even hidden cards. The `ui-study-graded` bubbling event contains `{id, correct, wrong, unanswered, answers: [{index, choice, state}]}` with zero-based indexes, `choice: null` for unanswered. This is an attempt result, never a mastery decision; no localStorage or network access is performed by the component.

表示範囲は共有 `pager` のスライダーとページ番号を使う。回答数と採点結果は独立し、ページを移動・誤答のみ表示に切り替えても設問の元データや全体の成績は変えない。`study.js` はページ送りの DOM や状態を独自管理せず、学習の一回分の回答を集計してイベントを通知する。学校の宝箱・経験値・合否・学習達成のような用途固有のルールは含めない。
