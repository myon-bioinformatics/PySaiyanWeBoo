"""Compose existing rich Markdown renderers; no new rendering engine or page route.

Run with the canonical source directories on PYTHONPATH. The caller may
supply ordinary Markdown from a file, stdin, or a verified cache.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path

import ascii_artist as aa
import dragowing as dw
import markdown as md
import pysaiyanweboo as ui


def matrix_panel():
    """Caller-side composition of exact and approximate arrays, not a new renderer."""
    from pythlib.matrix_factors import (identity_matrix, matrix_approximation,
                                        matrix_approximation_view)
    identity = identity_matrix(3)
    source = [[1, 2, 3], [2, 4, 6], [3, 6, 9.05]]
    trial = matrix_approximation(source, rank=1, max_abs_error=0.1)
    view = matrix_approximation_view(source, trial)
    if not view["accepted"]:
        raise ValueError("example approximation exceeds its declared budget")
    approx = view["approximation"]
    return aa.make_figure("panel", title="標準基底と近似行列", columns=2,
        figures=[
            aa.make_figure("grid", title="単位行列", matrix=identity,
                colors=dw.matrix_colors(identity, color_range=[0, 1]), show_values=True),
            aa.make_figure("grid", title="低ランク近似", matrix=approx,
                colors=dw.matrix_colors(approx, color_range=[0, 10])),
        ], formula="A ≈ UᵣΣᵣVᵣᵀ",
        caption=f"架空データ。rank={view['rank']} · 最大絶対誤差 {view['max_abs_error']:.6g}。原本は別に保持。")


def sample_record_figures():
    """Exercise real QueRyu APIs with local fixture inputs, never a live service."""
    from tempfile import TemporaryDirectory
    from queryu import acquire_required
    from queryulib.diagram_records import acquisition_diagram_data, queue_history_diagram_data
    from queryulib.task_queue import TaskQueue

    def fetch(key):
        if key == "available":
            return {"state": "observed", "value": "record-hidden-value",
                    "source": "record-hidden-source"}
        if key == "unavailable":
            return {"state": "unavailable", "reason": "fixture unavailable",
                    "source": "record-hidden-source"}
        raise AssertionError("unexpected fetch: " + key)

    report = acquire_required(
        lambda _: ["prior", "available", "unavailable", "untried"], fetch,
        observations={"prior": {"state": "observed", "value": "record-hidden-value",
                                "source": "record-hidden-source"}},
        max_requests=2,
    )
    acquisition = aa.make_figure("diagram", **acquisition_diagram_data(report))
    with TemporaryDirectory() as directory:
        queue = TaskQueue(Path(directory) / "queue.db", clock=lambda: 1)
        queue.enqueue("sample-task", {"payload": "record-hidden-payload"})
        claim = queue.claim("record-hidden-worker")[0]
        queue.finish("sample-task", claim["token"], state="failed",
                     result={"detail": "record-hidden-result"})
        before = aa.make_figure("diagram", **queue_history_diagram_data(
            queue.status("sample-task"), queue.history("sample-task")))
        queue.retry("sample-task", expected_attempt=1)
        claim = queue.claim("record-hidden-worker")[0]
        queue.finish("sample-task", claim["token"], state="succeeded",
                     result={"detail": "record-hidden-result"})
        after = aa.make_figure("diagram", **queue_history_diagram_data(
            queue.status("sample-task"), queue.history("sample-task")))
    return acquisition, before, after


def report_samples_markdown():
    """Three report patterns composed from existing owners; statuses are fixtures."""
    checklist = aa.make_figure("checklist", title="部品ごとの状態一覧",
        caption="表示確認用の固定例です。現在の実装・CI状態を示しません。",
        sections=[{"heading": "機能拡張の担当", "items": [
            {"label": name, "state": state, "note": note} for name, state, note in (
                ("xprobe", "done", "配置・依存関係の変異と異常検出"),
                ("cli_args", "done", "実行環境・引数・入出力の制御"),
                ("NagoyAction", "done", "宣言型CI・横断検査"),
                ("Err-o-RoadRunner", "todo", "密結合による失敗の分類"),
                ("gh_identity", "todo", "検査対象・提供元のSHA管理"),
                ("CaChereCyCle", "todo", "キャッシュ有無による動作差の検査"),
                ("BrowserTestKit", "todo", "配信先・相対URL・Worker配置の変異検査"),
                ("BlueProbe", "todo", "HTML・DOM・資産参照の結合検査"),
            )
        ]}])
    changes = [{"type": "card", "title": name, "blocks": [
        {"type": "revision", "id": "report-change-" + str(index),
         "old": "− scripts/" + name, "new": "+ talklib/" + name,
         "old_label": "削除", "new_label": "追加"},
    ]} for index, name in enumerate(("bracket_chunk.py", "bracket_roles.py"), 1)]
    changes.append({"type": "text", "text": "移設を説明する作図例です。元と先の文字列をそのまま表示します。"})
    comparison = aa.make_figure("diagram", title="呼び出し口の整理（概念図）",
        layout="cards", appearance="tinted", connections="lines",
        nodes=[
            {"id": "report-before", "label": "従来の入口",
             "rows": [["report-callable", "report-removed"]]},
            {"id": "report-callable", "label": "汎用 callable"},
            {"id": "report-removed", "label": "generate_light 互換", "note": "削除",
             "icon": "−", "tone": "danger"},
            {"id": "report-after", "label": "統合後",
             "rows": [["report-entry"], ["report-render"]]},
            {"id": "report-entry", "label": "汎用 callable のみ", "tone": "success"},
            {"id": "report-render", "label": "ASCII描画・出力整形"},
        ], rows=[["report-before"], ["report-after"]],
        edges=[{"source": "report-entry", "target": "report-render"}],
        caption="変更前後の構成例。矢印は明示した接続だけを表します。")
    return "\n\n".join((
        "## 状態一覧・差分・変更前後の作図例",
        aa.figure_markdown(checklist),
        md.code_block(json.dumps(changes, ensure_ascii=False), "pswb-blocks"),
        aa.figure_markdown(comparison),
    )) + "\n"


def sample_markdown(*, interactive=False):
    """Illustrative data plus real offline producer records from fixture inputs."""
    acquisition, _, queue_history = sample_record_figures()
    summary = [{"type": "card", "title": "処理状況", "blocks": [
        {"type": "stats", "items": [["全体", 24], ["成功", 21], ["残り", 3]]},
        {"type": "progress", "id": "sample-complete", "label": "完了",
         "value": 21, "maximum": 24},
    ]}]
    disclosure = [{"type": "details", "summary": "判断の根拠", "blocks": [
        {"type": "text", "text": "すべて架空データです。21 / 24 = 87.5% は計算例です。"},
        {"type": "tabs", "id": "sample-tabs", "tabs": [
            {"label": "結果", "blocks": [{"type": "text", "text": "改善後 3.2 秒"}]},
            {"label": "条件", "blocks": [{"type": "table", "headers": ["条件", "値"],
                                           "rows": [["データ", "架空"]]}]},
        ]},
    ]}]
    flow = {"title": "リッチMarkdownの責務分担（概念図）", "connector": "both", "align": "start",
            "sources": [{"title": "Markdown", "note": "文章・表・描画の委譲"},
                        {"title": "ascii_artist", "note": "構造図"},
                        {"title": "DRAgoWing", "note": "数値・グラフ"}],
            "steps": [{"title": "PySaiyanWeBoo", "note": "既存の画面部品・CSS・JS"},
                      {"title": "BlueProbe / xprobe", "note": "構造観測・回帰検証"}]}
    # Illustrative directed relations, not a workflow runtime or execution log.
    workflow = {
        "title": "エージェントの処理と補助機能（概念図）",
        "layout": "cards", "connections": "lines", "appearance": "tinted",
        "caption": "架空の構成図。実行経路・補助機能の関係を明示する。実行成功や権限を示さない。",
        "nodes": [
            {"id": "form", "label": "申請フォーム", "note": "入力"},
            {"id": "agent", "label": "AI Agent", "note": "処理と参照の起点", "tone": "info"},
            {"id": "decision", "label": "管理者か？", "tone": "accent"},
            {"id": "invite", "label": "チャンネルに招待", "tone": "success"},
            {"id": "update", "label": "プロフィール更新", "tone": "neutral"},
            {"id": "model", "label": "言語モデル"},
            {"id": "memory", "label": "記憶ストア"},
            {"id": "directory", "label": "ユーザー情報"},
            {"id": "ticket", "label": "作業チケット"},
        ],
        "rows": [["form"], ["agent"], ["decision"], ["invite", "update"],
                 ["model", "memory", "directory", "ticket"]],
        "edges": [
            {"source": "form", "target": "agent"},
            {"source": "agent", "target": "decision"},
            {"source": "decision", "target": "invite", "label": "true"},
            {"source": "decision", "target": "update", "label": "false"},
            {"source": "agent", "target": "model", "label": "モデル参照", "style": "dashed"},
            {"source": "agent", "target": "memory", "label": "記憶参照", "style": "dashed"},
            {"source": "agent", "target": "directory", "label": "情報取得", "style": "dashed"},
            {"source": "agent", "target": "ticket", "label": "ツール呼出", "style": "dashed"},
        ],
    }
    axis = {"schema": "ascii-artist-axis/1", "title": "数直線の例", "min": 0, "max": 10,
            "rows": [{"label": "範囲", "segments": [{"from": 2, "to": 8,
                       "closed_start": False, "closed_end": True}],
                      "markers": [{"value": 5, "label": "候補", "symbol": "diamond"}]}]}
    # Only role associations, not a measured repository dependency graph.
    roles = {
        "親リポジトリ": ("共通CI", "依存・証跡管理"),
        "CCCC": ("可逆変換", "完全性検証"),
        "QueRyu": ("取得", "一時保管"),
        "ascii_artist": ("構造図", "配置・整列"),
        "Markdown": ("研究レポート", "Web・文書"),
    }
    spine = list(roles)
    nodes = spine + [role for branches in roles.values() for role in branches]
    edges = [(owner, role) for owner, branches in roles.items() for role in branches]
    grid = aa.make_figure("grid", title="共通の数値行列",
        matrix=[[0, 1, 0], [1, 2, 1], [0, 1, 0]],
        items=[{"value": 0, "char": " ", "color": "#eeeeee"},
               {"value": 1, "char": ".", "color": "#27865e"},
               {"value": 2, "char": "#", "color": "#318ca8"}])
    rows = grid["data"]["matrix"]
    ui_fence = lambda blocks: md.code_block(json.dumps(blocks, ensure_ascii=False), "pswb-blocks")
    parts = [
        "# 横断表示の作例",
        "架空データによる作例です。取得・キュー図のみ実APIを使ったローカル試験記録であり、実サービスの観測ではありません。",
        ui_fence(summary),
        "## 音楽・映像の共通タイムライン（架空データ）",
        ui_fence([{"type": "media-timeline", "duration_us": 1_000_000,
                   "position_us": 500_000,
                   "tracks": [ui.media_audio_track([{"note": name, "start_us": start, "duration_us": 250000} for name, start in zip(("A4", "C5", "D5", "E5"), (0, 250000, 500000, 750000), strict=True)]),
                              ui.media_frame_track([200, 300, 500])]}]),
        "## 処理時間の比較",
        dw.figure_markdown("bar", labels=["改善前", "改善後"], values=[12.8, 3.2],
                           orientation="h", value_suffix=" 秒"),
        "## 共通機能の利用先数（架空データ）",
        dw.figure_markdown("bar", labels=["親リポジトリ", "cli_args", "gh_identity",
                                          "xprobe", "ascii_artist", "Markdown"],
                           values=[12, 9, 6, 4, 3, 2], orientation="h",
                           value_suffix=" 件"),
        "## 構成図", aa.figure_markdown(aa.make_figure("flow", **flow)),
        "## 処理経路と補助機能", aa.figure_markdown(aa.make_figure("diagram", **workflow)),
        "## 条件付き取得（ローカル試験記録）", aa.figure_markdown(acquisition),
        "## SQLiteキュー（ローカル試験記録）", aa.figure_markdown(queue_history),
        "## 数直線", aa.figure_markdown(aa.make_figure("axis", **axis)),
        "## 枢軸と分岐",
        "概念図であり、実際の依存関係を断定する図ではありません。",
        dw.figure_markdown("graph", nodes=nodes, edges=edges, spine=spine,
                           labels="spine" if interactive else "all", dims=3 if interactive else 2),
        "## 折れ線と欠損値",
        dw.figure_markdown("series", x=[0, 1, 2, 3], y=[0, 1, None, 2]),
        "## 同じ配列から文字・セル・数値図", aa.figure_markdown(grid),
        "## 基底と近似", aa.figure_markdown(matrix_panel()),
        "## ヒートマップ",
        dw.figure_markdown("matrix", x=[0, 1, 2], y=[0, 1, 2], z=rows),
        *(["## 高さの3D投影", dw.figure_markdown("grid-height", matrix=rows, connect=True)]
          if interactive else []),
        "## 通常のMarkdown", "| 項目 | 値 |\n| --- | ---: |\n| 成功 | 21 |",
        "計算例: **21 / 24 = 0.875**。",
        ui_fence(disclosure),
        report_samples_markdown(),
    ]
    return "\n\n".join(part.rstrip("\n") for part in parts) + "\n"


def render_rich_markdown(source, *, theme="github-like", interactive=False):
    """The caller registers trusted producer functions; no parser or CSS is copied.

    Interactive Plotly is opt-in, including its existing remote script. Static
    2D rendering uses DRAgoWing's existing SVG renderer, with no JS or network.
    """
    charts = dw.figure_fence_html
    if interactive:
        sequence = itertools.count(1)

        def charts(body):
            return ui.plotly_figure(dw.figure_fence_spec(body),
                                    div_id=f"rich-figure-{next(sequence)}", height=360)
    body = md.markdown_to_html(source, fence_renderers={
        "ascii-figure": aa.figure_fence_html,
        "dragowing-figure": charts,
        "pswb-blocks": ui.page_fence_html,
    })
    css = ui.core_css(theme) + ui.page_fragment_css(body) + aa.flow_fragment_css(theme=theme)
    return ui.render_document(title="Rich Markdown", theme=theme, css=css,
                              trusted_html='<main class="ui-page">' + body + "</main>",
                              remote_scripts=ui.remote_scripts("plotly.js") if interactive else ())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", help="Markdown file, or - for stdin; default: synthetic example")
    parser.add_argument("--source", action="store_true", help="emit Markdown rather than HTML")
    parser.add_argument("--interactive", action="store_true", help="explicitly enable Plotly/3D")
    parser.add_argument("--theme", choices=("modern", "github-like"), default="github-like")
    args = parser.parse_args(argv)
    if args.input is None:
        source = sample_markdown(interactive=args.interactive)
    else:
        source = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    sys.stdout.write(source if args.source else render_rich_markdown(
        source, theme=args.theme, interactive=args.interactive))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
