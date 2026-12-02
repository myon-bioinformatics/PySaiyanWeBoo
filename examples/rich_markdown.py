"""Compose existing rich Markdown renderers; no new rendering engine or page route.

Run with the four canonical source directories on PYTHONPATH. The caller may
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


def sample_markdown(*, interactive=False):
    """One synthetic example of the earlier diagrams and the new UI blocks."""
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
    flow = {"title": "責務の分離", "connector": "both", "align": "start",
            "sources": [{"title": "QueRyu", "note": "取得・一時保管"}],
            "steps": [{"title": "CCCC", "note": "可逆変換"},
                      {"title": "TalkCompress", "note": "圧縮方法の判断"}]}
    axis = {"schema": "ascii-artist-axis/1", "title": "数直線の例", "min": 0, "max": 10,
            "rows": [{"label": "範囲", "segments": [{"from": 2, "to": 8,
                       "closed_start": False, "closed_end": True}],
                      "markers": [{"value": 5, "label": "候補", "symbol": "diamond"}]}]}
    nodes = ["core", "render", "domain-a", "domain-b", "report"]
    edges = [("core", "domain-a"), ("core", "domain-b"), ("render", "report")]
    ui_fence = lambda blocks: md.code_block(json.dumps(blocks, ensure_ascii=False), "pswb-blocks")
    parts = [
        "# 横断表示の作例",
        "以下は実測結果ではなく、すべて架空データです。",
        ui_fence(summary),
        "## 処理時間の比較",
        dw.figure_markdown("bar", labels=["改善前", "改善後"], values=[12.8, 3.2],
                           orientation="h", value_suffix=" 秒"),
        "## 構成図", aa.flow_markdown(flow),
        "## 数直線", aa.axis_markdown(axis),
        "## 枢軸と分岐",
        dw.figure_markdown("graph", nodes=nodes, edges=edges, spine=["core", "render"],
                           labels="spine", directed=True, dims=3 if interactive else 2),
        "## 折れ線と欠損値",
        dw.figure_markdown("series", x=[0, 1, 2, 3], y=[0, 1, None, 2]),
        "## ヒートマップ",
        dw.figure_markdown("matrix", x=["A", "B"], y=["X", "Y"], z=[[1, 2], [3, 4]]),
        "## 通常のMarkdown", "| 項目 | 値 |\n| --- | ---: |\n| 成功 | 21 |",
        "計算例: **21 / 24 = 0.875**。",
        ui_fence(disclosure),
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
        "ascii-flow": aa.flow_fence_html,
        "ascii-axis": aa.axis_fence_html,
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
