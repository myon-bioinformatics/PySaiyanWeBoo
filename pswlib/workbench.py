"""Ironmate workbench views, split out of pysaiyanweboo.py (#712, Phase 1 of #711).

The consumer supplies its model, Open XML shell and preset data. ``workbench_static_assets()``
emits the checked-in ``workbench/studio.js`` and ``workbench/style.css``; regenerate them from here.
The shared builders stay in pysaiyanweboo, which does not import this module, so it stays standalone.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from html import escape
from typing import Any

from pswlib.chrome import chrome_rows_script
from pswlib.components import COMPONENTS
from pswlib.bundles import bundle_css
from pswlib.parts import toolbar_html
from pswlib.theme import THEMES
from pswlib.sources import css_source, js_source
from pswlib.shared import script_json
from pswlib.theme import design_presets_css, labels_switch_html, validate_design_presets  # 🎨 #710: themes and presets live in pswlib/theme.py
from pswlib.forms import select, handwriting_panel_html  # 📝 #710: form controls and small parts live in pswlib/forms.py
from pswlib.controls import pager_html, stage_html  # 🎛️ #710: page controls live in pswlib/controls.py
from pswlib.pixel_grid import PIXEL_GRID_MASKS   # 🟦 #711 Phase 3: the pixel grid lives in pswlib/pixel_grid.py

# Ironmate workbench views. The consumer supplies its model, Open XML shell and preset data.
_WORKBENCH_CSS = """[data-slide-handwriting]{flex:1 0 100%;min-width:0}\n.slides-deck>.library-picker{flex:1 0 100%;margin:0}.library-picker select{max-width:100%}
body:where([data-page~="slides"]){display:flex;flex-direction:column;height:100dvh}
:where([data-page~="slides"]) .slides{flex:1;min-height:0;width:100%;height:auto}
.slides-tabbar{flex:none;position:relative;z-index:2;background:var(--ui-panel);border-bottom:1px solid var(--ui-border)}
.slides-tabrow{display:flex;align-items:center;gap:4px;min-width:0;padding:4px 8px}
#slides-tabs{display:flex;flex:1;min-width:0;gap:4px;overflow-x:auto;overscroll-behavior-x:contain;scrollbar-width:thin;padding:2px}
.slides-tabbar button{flex:none;min-width:44px;min-height:44px;box-sizing:border-box;border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-bg);color:var(--ui-fg);font:inherit;cursor:pointer;touch-action:manipulation}
.slides-tabbar button:disabled{opacity:.45;cursor:default}
.slides-tabbar button:focus-visible{outline:2px solid var(--ui-accent);outline-offset:-3px}
.slides-tab{display:flex;flex:none;align-items:center;border-radius:var(--ui-radius)}
.slides-tab[data-active]{outline:2px solid var(--ui-accent);outline-offset:-2px}
.slides-tab[data-active]>button{background:var(--ui-panel);border-color:transparent;font-weight:700}
.slides-tab[data-drop]{box-shadow:inset 0 0 0 2px var(--ui-accent)}
.slides-tab>button[hidden]{display:none}
#slides-pages:not([hidden]){position:absolute;inset:100% 0 auto;max-height:40dvh;overflow:auto;box-sizing:border-box;padding:8px;background:var(--ui-panel);border:1px solid var(--ui-border)}
@media(orientation:landscape) and (max-height:560px),not all and (max-width:960px){:where([data-page~="slides"]) .ui-stage{--ui-stage-room:calc(100dvh - 64px)}}
#pixel-editor .workspace{display:block;padding:0}
#pixel-editor #grid{width:min(100%,320px);height:auto;image-rendering:pixelated;cursor:crosshair}
#pixel-editor :is(button,select,input[type=number]){box-sizing:border-box;block-size:48px}
#pixel-editor button{white-space:nowrap}
#pixel-editor input[type=color]{box-sizing:border-box;inline-size:48px;block-size:48px;padding:4px}
#slides-toolbar [data-ui-group="adjust"]:has(>button[data-chrome-history-adopted]):not(:has(>button:not([data-chrome-history-adopted]))){display:none!important}
#slides-inspector:not([hidden]){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;min-width:0}
#slides-inspector label:not([hidden]){display:flex;align-items:center;gap:6px}
#slides-inspector input:not([type=checkbox]),#slides-inspector select{min-width:0;width:100%;font-size:16px}
#slides-grid:not([hidden]){display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-content:start;gap:6px;flex:0 0 auto;width:100%}
#slides-grid>div{min-width:0}
#slides-grid .ui-stage,#slides-grid button{width:100%;max-width:100%;margin:0;position:relative;top:auto}
#slides-grid .ui-stage{outline:2px solid var(--ui-accent)}
#slides-grid button{padding:0;display:block}
@media not all and (max-width:960px){#slides-grid:not([hidden]){width:calc(100vw - 376px);max-height:100%;overflow:auto}}"""

WORKBENCH_TEXT = {"size": 32, "scale": (0.5, 0.75, 1, 1.25, 1.5, 2, 2.5)}
def workbench_rows(*, design=False) -> dict:
    """🧰 What the editor declares for a host's header (PySaiyanWeBoo's ``chrome_rows_script``; the portfolio's screen places it while the
    editor's panel is open): ⋯ 💻 To textual ↔️ 📱 To iconic (``labels``, answered by ``bindLabels``). The host hides what it replaces:
    the page's own 💻."""
    groups, _, _ = workbench_toolbar()
    controls = {control["act"]: control for _, group in groups for control in group}
    def formats(act):
        return [{"label": candidate["words"], "key": candidate["act"], "native": True}
                for candidate in controls[act]["candidates"]]
    return {"screen": [] if design else [{"label": "💻 To textual ↔️ 📱 To iconic", "key": "labels"}],
            "open": formats("import"), "save": formats("export"), "page_formats": [],
            "replaces": ("#slides-toolbar-import,#slides-toolbar-export" if design else "#labels-switch,#slides-toolbar-import,#slides-toolbar-export")}


# act: (face, word, tip[, candidate faces, their acts, their words "|"]); a candidate without acts passes its face
_WORKBENCH_TOOLS = {
    "text": ("🔤", "文字", "文字を置く"),
    "shape": ("🔷", "図形", "図形（四角・丸・三角・矢印）", "⬜ ⚪ 🔺 ➡️", "rect ellipse triangle arrow", "四角|丸|三角|矢印"),
    "emoji": ("😊", "絵文字", "絵文字", "❤️ 😊 🌱 📊 ✨ 📌 🔰"),
    "kaomoji": ("(^^)", "顔文字", "顔文字", "(・∀・) (｡•̀ᴗ-)✧ ٩(๑❛ᴗ❛๑)۶"),
    "clock": ("🕒", "時計", "いまの時刻の時計"),
    "smaller": ("🔽", "小さく", "文字をすべて小さく"),
    "reset": ("🔄", "元の大きさ", "文字をすべて元の大きさに"),
    "bigger": ("🔼", "大きく", "文字をすべて大きく"),
    "undo-2": ("⏪", "2つ戻す", "2つ戻す"),
    "undo": ("↩️", "戻す", "戻す"),
    "redo": ("↪️", "やり直す", "やり直す"),
    "redo-2": ("⏩", "2つやり直す", "2つやり直す"),
    "hold": ("📌", "一時保持", "今の状態を一時保持"),
    "restore": ("🔙", "一時保持から戻す", "一時保持した状態に戻す"),
    "edit": ("✏️", "編集", "選んだ文字・時計を編集（選んだものをもう一度タップしても編集。時計は 14:30 のように）"),
    "look": ("🎨", "見た目", "選んだものの見た目（塗り・線の色・不透明度・太字・等幅）", "🎨 🖌 🌗 🅱️ 🔠", "fill stroke fade bold font",
             "塗りを次の色へ|線を次の色へ|不透明度（1 → ¾ → ½ → ¼）|太字|等幅 ⇄ ふつう"),
    "turn": ("🔃", "回転", "選んだものを回す", "⤵️ ⤴️ ⏹️", "cw ccw upright", "右へ 15°|左へ 15°|まっすぐに戻す"),
    "duplicate": ("👥", "複製", "選んだものを複製"),
    "forward": ("⬆️", "前へ", "選んだものをひとつ手前へ"),
    "backward": ("⬇️", "後ろへ", "選んだものをひとつ奥へ"),
    "front": ("⏫", "手前へ", "選んだものをいちばん手前へ"),
    "back": ("⏬", "奥へ", "選んだものをいちばん奥へ"),
    "delete": ("🗑️", "削除", "選んだものを削除"),
    "slide-add": ("➕📄", "ページ追加", "白紙のページを追加"),
    "slide-copy": ("📑", "ページ複製", "ページを複製"),
    "slide-delete": ("✖️📄", "ページ削除", "ページを削除"),
    "pages": ("🗂️", "一覧", "ページの一覧（タップでそのページへ）"),
    "slide-up": ("⬅️", "ページを前へ", "選んだページをひとつ前へ"),
    "slide-down": ("➡️", "ページを後ろへ", "選んだページをひとつ後ろへ"),
    "new": ("🆕", "新規", "最初から（白紙 1 枚）"),
    # 📥 📤 then the format, in words (a file one has its chooser: PySaiyanWeBoo's accept / capture)
    "import": ("📥", "インポート", "インポート（どの形式から？ 候補から選ぶ）", "画像 カメラ クリップボード Markdown TOON", "image camera clipboard markdown open",
               "画像（PNG・JPEG・WebP をこのページに）|カメラ（撮った写真をこのページに）|クリップボード（画像・Base64・Markdown）"
               "|Markdown（.md を編集できるテキストのスライドに）|TOON・JSON（全スライド・シーン1枚）"),
    "export": ("📤", "エクスポート", "エクスポート（どの形式に？ 候補から選ぶ）", "PPTX TOON Markdown HTML PNG SVG Base64", "pptx toon save-md save-html png svg base64",
               "PPTX（全スライド、PowerPoint で編集できる）|TOON（全スライドの原本、また開ける。読み書きできない所では JSON）|Markdown（全スライドの文字）|HTML（全スライドの見た目、オフラインで閲覧）|PNG（このページ）|SVG（このページ）"
               "|Base64（PNG data URI をコピー）"),
    "inspect": ("🎛️", "詳細", "詳細（選んだものの位置・大きさ・種類別の設定。何も選んでいなければページの大きさ・背景）"),
    "grid": ("🔲", "4枚表示", "4枚表示（その場で編集）"),
}
_WORKBENCH_PICTURE_ACCEPT = "image/png,image/jpeg,image/webp"
_WORKBENCH_CHOOSERS = {
    "image": _WORKBENCH_PICTURE_ACCEPT,
    "camera": _WORKBENCH_PICTURE_ACCEPT + " environment",
    "open": ".toon,.json,application/json",
    "markdown": ".md,.markdown,text/markdown",
}
_WORKBENCH_ROWS = (
    ("create", "text shape emoji kaomoji clock"), ("adjust", "undo-2 undo redo redo-2 hold restore"),
    ("update", "edit look turn duplicate delete"), ("order", "forward backward front back"),
    ("pages", "slide-add slide-copy slide-delete pages slide-up slide-down"), ("file", "new import export"),
    ("detail", "smaller reset bigger inspect grid"),
)
_WORKBENCH_INSPECTOR_NUMBERS = (  # 🎛️ with nothing selected, the page: 幅・高さ for every page (the deck has one size), 背景 for this one
    ("width", "📄 幅 px", 64, 4096, 1, "page"), ("height", "📄 高さ px", 64, 4096, 1, "page"),
    ("x", "横の位置 px", -8192, 8192, "any", ""), ("y", "縦の位置 px", -8192, 8192, "any", ""),
    ("w", "幅 px", 1, 8192, "any", ""), ("h", "高さ px", 1, 8192, "any", ""),
    ("rotation", "角度 °", -360, 360, "any", ""), ("opacity", "不透明度", 0, 1, "any", ""),
    ("strokeWidth", "線幅 px", 0, 64, "any", "rect ellipse triangle arrow clock"),
    ("cell", "モザイクの幅 px", 1, 512, 1, "image"), ("levels", "色の段階", 2, 256, 1, "image"),
    ("blur", "🌫️ ぼかし px", 0, 64, "any", "image"),  # ✂️ 🌫️ 切り抜き → モザイク → ぼかし の順。切り抜きは元の画像に対する % で、箱が切り抜いた形に合う
    ("cropx", "✂️ 左 %", 0, 99, "any", "image"), ("cropy", "✂️ 上 %", 0, 99, "any", "image"),
    ("cropw", "✂️ 幅 %", 1, 100, "any", "image"), ("croph", "✂️ 高さ %", 1, 100, "any", "image"),
    ("levels", "色の段階（0 で連続）", 0, 256, 1, "heatmap"),
)
_WORKBENCH_INSPECTOR_CHOICES = (  # a select's first option is what a layer without the field draws
    ("headPlacement", "矢印の先端", "arrow", (("tip", "端"), ("middle", "中央"))),
    ("headStyle", "矢印の形", "arrow", (("triangle", "三角"), ("beginner", "初心者マーク"))),
    ("sampling", "拡大", "image", (("pixelated", "くっきり"), ("smooth", "なめらか"))),
)


def workbench_toolbar() -> tuple[list, dict[str, str], dict[str, str]]:
    """🧰 The editor's toolbar as PySaiyanWeBoo's ``toolbar_html`` data, ``(groups, inside, after)``, from one table: an act has one
    face, one word (💻 To textual) and one tip, so a face never means two things (⬆️ ⬇️ one step, ⏫ ⏬ all the way; 👥 a copy of the
    selected, 📑 of the page). The rows: make / ↩️ / change / order / pages / file / detail, at most 6 a row (390 px: 6 × 48 + 5 × 8 =
    328 of 358) so none wraps on a phone. 🔷 😊 (^^) 🎨 🔃 open candidates under their row; 📥 どの形式から？ 📤 どの形式に？ name the
    formats in words and hide after a pick (a host's header rows are ``studio_rows``). A format read from a file (📥 画像 カメラ JSON) has
    ``accept``: the toolbar holds its chooser. ``after`` places the 📚 layers, 🗂️ pages and the 🎛️ inspector; 💻 ⇄ 📱 ends the file row
    (workbench_parts adds it to the file row)."""
    from pswlib.element_appearance import element_appearance_controls_html

    def control(act: str) -> dict:
        face, word, tip, faces, acts, said = (*_WORKBENCH_TOOLS[act], "", "", "")[:6]
        named, picks = said.split("|") if said else [], acts.split()
        return {"act": act, "face": face, "word": word, "words": tip,
                "candidates": [{"face": f, **({"act": picks[i]} if picks else {}), **({"words": named[i]} if named else {}),
                                **(dict(zip(("accept", "capture"), _WORKBENCH_CHOOSERS[picks[i]].split())) if picks and picks[i] in _WORKBENCH_CHOOSERS else {})}
                               for i, f in enumerate(faces.split())], "close": act in ("import", "export")}

    groups = [(group, [control(act) for act in listed.split()]) for group, listed in _WORKBENCH_ROWS]
    inspector = ('<fieldset id="slides-inspector" hidden><legend>詳細設定</legend>' + "".join(
        f'<label>{escape(label)}<input type="number" data-property="{key}" data-kinds="{kinds}" min="{lo}" max="{hi}" step="{step}"></label>'
        for key, label, lo, hi, step, kinds in _WORKBENCH_INSPECTOR_NUMBERS)
        + '<label>📄 背景<input type="color" data-property="background" data-kinds="page"></label>'
        + '<label><input type="checkbox" data-property="transparent" data-kinds="page">透明</label>'
        + '<label><input type="checkbox" data-property="italic" data-kinds="text">斜体</label>'
        + '<label><input type="checkbox" data-property="mono" data-kinds="text image">単色（🎨 の色）</label>'
        + '<label><input type="checkbox" data-property="labels" data-kinds="heatmap">値を表示</label>'
        + '<label><button type="button" data-property="crop" data-kinds="image">↩️ 切り抜きを戻す</button></label>'
        + "".join(f'<label>{escape(label)}<select data-property="{key}" data-kinds="{kinds}">'
                  + "".join(f'<option value="{value}">{escape(word)}</option>' for value, word in options) + '</select></label>'
                  for key, label, kinds, options in _WORKBENCH_INSPECTOR_CHOICES)
        + element_appearance_controls_html(scope="slides-layer", linked_selection=True, object_label="レイヤー")
        + '</fieldset>')
    after = {"order": '<div id="slides-layers" class="ui-toolbar-row ui-current-items" role="group" aria-label="レイヤー（奥から手前）" hidden></div>',
             "pages": '<div id="slides-pages" class="ui-toolbar-row ui-current-items" role="group" aria-label="ページの一覧" hidden></div>',
             "detail": inspector}
    return groups, {}, after


def _workbench_order(order, regions):
    """Order the named native regions without restating their markup or action definitions."""
    if order is None:
        return list(regions)
    if (not isinstance(order, list) or not all(isinstance(key, str) for key in order)
            or len(order) != len(regions) or set(order) != set(regions)):
        raise ValueError(f"workbench layout must use each region once: {', '.join(regions)}")
    return order


_WORKBENCH_PIXEL_PANEL_HTML = r"""        <details id="pixel-editor">
              <summary>👾 ドット絵</summary>
          <section id="pixels">
        <div class="section-heading">
          <h2>ドット絵</h2>
        </div>
        <div class="workspace">
          <div class="controls">
            <label>形<select id="mask"></select></label>
            <div class="pair">
              <label>元サイズ<select id="size"></select></label
              ><label>加工<select id="effect"></select></label>
            </div>
            <label>配色ID<select id="palette"></select></label
            ><button type="button" id="generate" class="primary">プリセットから生成</button>
            <p class="hint">
              形・サイズ・加工・配色を選んで生成します。
            </p>
            <label class="file"
              >グリッドTOONを開く<input
                id="grid-file"
                type="file"
                accept=".toon,.json,application/json"
            /></label>
            <div class="pair">
              <label
                >幅<input
                  id="width"
                  type="number"
                  min="1"
                  max="256"
                  value="32" /></label
              ><label
                >高さ<input
                  id="height"
                  type="number"
                  min="1"
                  max="256"
                  value="32"
              /></label>
            </div>
            <button type="button" id="resize">最近傍でサイズ変更</button>
            <p class="hint">
              縮小では細部が失われます。配色IDの一括置換は5役割のグリッドのみ。
            </p>
            <button type="button" id="recolor">選択した配色IDを適用</button>
            <div class="pair">
              <label>描く色番号<select id="ink"></select></label
              ><label
                >色番号の色<input type="color" id="ink-color" value="#000000"
              /></label>
            </div>
            <div class="pair">
              <button type="button" id="reset-ink-color">色番号をリセット</button
              ><button type="button" id="reset-all-colors">色表をリセット</button>
            </div>
            <div class="pair">
              <label
                >出力倍率<select id="scale">
                  <option>1</option>
                  <option>2</option>
                  <option selected>8</option>
                  <option>16</option>
                </select></label
              >
            </div>
            <details>
              <summary>⋯ 範囲の色を置換</summary>
              <p class="hint">左上を列1・行1として、両端を含む範囲を指定します。</p>
              <div class="pair">
                <label>開始列<input id="region-x1" type="number" min="1" step="1" value="1"></label>
                <label>開始行<input id="region-y1" type="number" min="1" step="1" value="1"></label>
              </div>
              <div class="pair">
                <label>終了列<input id="region-x2" type="number" min="1" step="1"></label>
                <label>終了行<input id="region-y2" type="number" min="1" step="1"></label>
              </div>
              <div class="pair">
                <label>置換前の色番号<select id="region-from"></select></label>
                <label>置換後の色番号<select id="region-to"></select></label>
              </div>
              <button id="region-nearest" type="button">近い色番号を候補にする</button>
              <button id="region-recolor" type="button">選んだ範囲だけ置換</button>
            </details>
            <button type="button" id="undo-grid">ひとつ戻す</button>
          </div>
          <div class="preview">
            <canvas
              id="grid"
              width="32"
              height="32"
              aria-label="ドット絵。クリックすると選択した色番号で描画"
              tabindex="0"
            ></canvas>
            <p id="grid-info"></p>
            <div class="exports">
              <button type="button" id="grid-toon">TOON保存</button
              ><button type="button" id="grid-svg">SVG</button
              ><button type="button" id="grid-png">PNG</button
              ><button type="button" id="grid-base64">Base64</button>
            </div>
            <p class="hint">
              TOONは色番号を、PNGは色表と寸法を保持します。
            </p>
          </div>
        </div>
      </section>
              <button type="button" id="place-grid">画像にレイヤーとして追加</button>
              <p id="pixel-status" role="status"></p>
            </details>"""


def _workbench_default_preset(design: Mapping[str, Any]) -> Mapping[str, Any]:
    return next(row for row in design["presets"] if row["id"] == design["default"])


def _workbench_apply_design(deck_regions: dict[str, str], design: Mapping[str, Any]) -> tuple[list[str], str, str]:
    choice = select(tuple((row["id"], row["label"]) for row in design["presets"]),
                    id="workbench-design", label="画面デザイン", selected=design["default"])
    choice = choice.replace('id="workbench-design"', 'id="workbench-design" data-ui-draft="workbench-design"', 1)
    # A host can move the actual library picker into its sidebar and hide its original
    # wrapper. Keep the design preference outside that picker, but inside the fixed region.
    deck_regions["library"] = '<div>' + deck_regions["library"] + f'<div data-ui-design-local>{choice}</div></div>'
    for name, markup in deck_regions.items():
        attrs = f' data-ui-design-region="{name}"' + (' data-ui-design-movable' if name == "status" else '')
        deck_regions[name] = re.sub(r"<([A-Za-z][\w-]*)(?=[\s>])", lambda match: match[0] + attrs, markup, count=1)
    initial = _workbench_default_preset(design)
    label_mode = "words" if initial["labels"] == "words" else "emoji"
    body_design = f' data-ui-design-scope="workbench" data-ui-design="{design["default"]}" data-ui-labels="{label_mode}"'
    return initial["regions"], body_design, ' data-ui-design-workspace'


def workbench_slides_html(parts, *, page_order=None, deck_order=None, design=None, handwriting_module=None) -> str:
    slide = ('<div id="slides-svg" class="slides-svg" data-ui-fill></div>'
             '<div id="slides-pick" class="slides-pick" hidden><span class="slides-grip" data-grip aria-hidden="true">↘</span></div>')
    head = r'''<!doctype html>
<html lang="ja">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width,initial-scale=1" />
    <meta
      http-equiv="Content-Security-Policy"
      content="default-src 'none'; manifest-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'"
    />
    <link rel="manifest" href="brand/manifest.webmanifest" />
    <link rel="apple-touch-icon" sizes="180x180" href="brand/apple-touch-icon.png" />
    <meta name="theme-color" content="#003D32" />
    <meta name="apple-mobile-web-app-title" content="Ironmate" />
    <title>Ironmate</title>
    <link rel="icon" href="brand/favicon.ico" sizes="16x16 32x32 48x48" />
    <link rel="icon" type="image/svg+xml" href="brand/icon.svg" sizes="any" />
    <link rel="stylesheet" href="style.css" />
    <script defer src="studio.js"></script>
  '''
    editor = '<textarea id="slides-edit" class="slides-edit" hidden aria-label="文字" rows="3" spellcheck="false"></textarea>'
    if handwriting_module is not None:
        if not isinstance(handwriting_module, str) or not re.fullmatch(r"(?:\.\.?/)*[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*\.mjs", handwriting_module):
            raise ValueError("handwriting module must be a relative local .mjs path")
        # Only this opt-in host uses local static model fetches and WASM Worker.
        head = head.replace("script-src 'self';", "script-src 'self' 'wasm-unsafe-eval'; worker-src 'self';", 1)
        head = head.replace("connect-src 'none';", "connect-src 'self';", 1)
        editor = (f'<div data-slide-handwriting="{escape(handwriting_module, quote=True)}">{editor}'
                  '<button type="button" class="ui-button" id="slides-hand-open" hidden>✍️ 手書き</button>'
                  '<div id="slides-hand-host"></div><template id="slides-hand-template">'
                  + handwriting_panel_html(mode="text") + '</template></div>')
    scale = " ".join(f"{v:g}" for v in WORKBENCH_TEXT["scale"])
    # The live stage and its four-page grid stay together: the existing controller moves the stage into the grid
    # and restores it immediately before that grid when closing. No author-supplied markup or action is accepted.
    deck_regions = {
        "library": workbench_library_html(),
        "editor": editor,
        "pager": parts["pager"],
        "status": '<p id="slides-status" class="slides-status" role="status"></p>',
        "toolbar": f'<div class="slides-tools">{parts.get("slides-toolbar", "")}</div>\n',
        "paste": ('<dialog id="slides-paste" aria-label="クリップボードから貼り付け"><form id="slides-paste-form">'
                  '<label>Markdown、または画像のBase64を貼り付け<textarea id="slides-paste-text" rows="4"></textarea></label>'
                  '<button type="submit" value="apply">読み込む</button><button type="submit" value="cancel">キャンセル</button>'
                  '<p id="slides-paste-status" role="status"></p></form></dialog>'),
        "pixel": _WORKBENCH_PIXEL_PANEL_HTML,
    }
    body_design = ""
    deck_attrs = ""
    if design is not None:
        deck_order, body_design, deck_attrs = _workbench_apply_design(deck_regions, design)
    page_regions = {
        "canvas": (f'      {parts["stage"].replace("{slide}", slide)}\n'
                   '      <div id="slides-grid" role="group" aria-label="4枚表示" hidden></div>\n'),
        "deck": (f'      <div class="slides-deck"{deck_attrs}>'
                 + "".join(deck_regions[name] for name in _workbench_order(deck_order, deck_regions)) + '</div>\n'),
    }
    return (head + "</head>\n"
            f'  <body class="ui-elements" data-ui-theme="green" data-page="slides" data-text-size="{WORKBENCH_TEXT["size"]}" data-text-scale="{scale}"{body_design}>\n'
            f'    {parts.get("slides-rows", "")}\n'                     # 🧰 its rows for a host's header (studio_rows)
            '    <nav class="slides-tabbar" aria-label="スライドの管理"><div class="slides-tabrow">'
            '<div id="slides-tabs" role="group" aria-label="スライドのタブ"></div>'
            '<button type="button" id="slides-tab-add" aria-label="ページ追加" title="ページ追加">➕</button>'
            '<button type="button" id="slides-tab-list" aria-label="ページの一覧" title="ページの一覧" aria-expanded="false" aria-controls="slides-pages">🗂️</button>'
            '</div>' + parts["pages-list"] + '</nav>\n'
            '    <main class="slides">\n'
            + "".join(page_regions[name] for name in _workbench_order(page_order, page_regions))
            + "    </main>\n  </body>\n</html>\n")


def workbench_library_html() -> str:
    """📚 The 👾 shapes to try, as the pull-down the Portfolio's studios put at the top of a page (``select`` under
    「📚 ライブラリから選択」, myon-bioinformatics.github.io#704): picking one opens 👾 on it, drawn from the presets."""
    names = {"triangle": "🔺 三角", "diamond": "🔷 ひし形", "cloud": "☁️ 雲", "circle": "⚪ 丸", "rock": "🪨 岩"}
    return ('<p class="library-picker">' + select((("", "👾 ドット絵"), *((mask, names[mask]) for mask in PIXEL_GRID_MASKS)),
                                                  id="pixel-library", label="📚 ライブラリから選択") + "</p>")


_WORKBENCH_COMPONENTS = ("stage", "pager", "labels-switch", "toolbar")


def workbench_parts(*, toolbar_order=None, design=False):
    groups, inside, after = workbench_toolbar()
    grouped = dict(groups)
    groups = [(name, grouped[name]) for name in _workbench_order(toolbar_order, grouped)]
    if not design:
        inside["file"] = inside.get("file", "") + labels_switch_html(id="labels-switch")
    page_list = after.pop("pages")
    return {
        "pages-list": page_list,
        "stage": stage_html("{slide}", label="スライド", id="slides-stage"),
        "pager": pager_html(1, label="ページ移動", words={"first": "最初のページ", "prev": "前のページ",
                           "next": "次のページ", "last": "最後のページ", "page": "ページ"}, wrap=True, keys=True, id="slides-pager"),
        "slides-toolbar": toolbar_html(groups, label="道具", id="slides-toolbar", candidates_id="slides-candidates",
                                     inside=inside, after=after),
        "slides-rows": chrome_rows_script(workbench_rows(design=design)),
    }


def workbench_css():
    from pswlib.element_appearance import element_appearance_controls_css

    sheets = dict.fromkeys(sheet for name in _WORKBENCH_COMPONENTS for sheet in COMPONENTS[name]["css"])
    # A hosted workbench already receives the parent theme through the shared
    # chrome. Include the canonical named theme sheets as well as the tokens;
    # otherwise github-like changes the attribute but leaves dark root colours.
    # The standalone green default and the authored white slide stay unchanged.
    themes = tuple(f"themes/{name}.css" for name in (*THEMES, "terminal"))
    extra = [css_source(sheet) for sheet in (*sheets, "current-item.css", "studio-pages.css", "input.css", *themes)]
    return bundle_css(theme="green", extra_css="\n".join([
        *extra,
        element_appearance_controls_css(host_selector=":where([data-page~=\"slides\"])"),
        _WORKBENCH_CSS,
    ]))


def _workbench_classic(name):
    script = re.sub(r"^export (?=(?:async )?function |const |class )", "", js_source(name), flags=re.M)
    if re.search(r"^\s*(?:import|export)\b", script, re.M):
        raise ValueError(f"{name} requires module loading")
    return script


def _workbench_core():
    """🖌️ ``StudioCore``, the scene the slides (and Ironmate's deck on the same page) check, draw and measure: imagestudio.js without its editor.
    Three things stay the page's own: Japanese lines break where the browser's dictionary (``Intl.Segmenter``) says, an emoji font comes
    before the generic one, and a refused picture is told in Japanese."""
    script = _workbench_classic("imagestudio.js")

    def part(start, end):
        return script[script.index(start):script.index(end)]

    return ("globalThis.StudioCore = (() => {\n" + part("const SPACE=", "const CLIPBOARD_MESSAGES=") + part("const SCHEMA=", "const WSPACE=")
            + part("const heatmapDefaultPalette=", "const inRanges=") + r"""FONTS.sans="Meiryo, 'Noto Sans', 'Noto Color Emoji', sans-serif";
useCanvasMetrics(typeof document!=="undefined");
const segments=granularity=>{const cut=new Intl.Segmenter("ja",{granularity});return text=>Array.from(cut.segment(text),part=>part.segment)},words=segments("word"),graphemes=segments("grapheme");
""" + part("function textLayout(", "class History{") + r"""const WRONG="画像形式またはMIME宣言が実データと一致しません",SAYS={bad_data_uri:"data URIが不正です",unsupported_type:"対応していない画像MIMEです",unsupported_format:WRONG,mismatch:WRONG,unreadable:"画像を読み取れません",
 "clipboard-unsupported":"このブラウザではクリップボードの読み取りに対応していません","clipboard-no-image":"クリップボードにPNG・JPEG・WebP画像または画像Base64テキストがありません"};
const refusal=category=>SAYS[category]??"Base64形式または容量が不正です";
// 📋 The text of a PNG / JPEG / WebP (a data URI or raw Base64), as {bytes, mime}
function imageText(text){const r=decodeImageText(text.replace(/\s+/g,""));if(!r.ok)throw Error(refusal(r.category));return{bytes:fromBase64(r.data),mime:r.mime}}
// 📥 clipboardPick with what went wrong in Japanese; take(bytes, mime) brings the picture in, and its own words are kept. The error carries the code.
async function clipboardImage(take,clipboard){
 let why;const got=await clipboardPick(clipboard,async(bytes,mime)=>{try{return await take(bytes,mime)}catch(error){why??=error.message;throw error}});
 if(got.ok)return got.imported;
 throw Object.assign(Error(got.category==="rejected"?why:got.category?"クリップボードの画像が不正です: "+refusal(got.category):SAYS[got.code]??got.code),{code:got.code})}
// 🖼️ The one way a picture comes in (📥 a file, the camera, the clipboard, a drop, a rich Markdown scene): a PNG / JPEG / WebP of at most 32 MiB
// whose bytes match its declared type, as a PNG shrunk to 4 MP and to `longest` px on its long side.
async function picture(file,longest=Infinity){
 if(!file.size||file.size>MAX_IMAGE)throw Error("画像は32MiB以下にしてください");
 const type=sniffImageMime(new Uint8Array(await file.slice(0,12).arrayBuffer()));
 if(!type||(file.type&&file.type.toLowerCase()!==type))throw Error(WRONG);
 const url=URL.createObjectURL(file),img=new Image();
 try{img.src=url;await img.decode()}finally{URL.revokeObjectURL(url)}
 const w=img.naturalWidth,h=img.naturalHeight,k=Math.min(1,longest/Math.max(w,h),Math.sqrt(4194304/(w*h))),canvas=document.createElement("canvas");
 canvas.width=Math.max(1,Math.floor(w*k));canvas.height=Math.max(1,Math.floor(h*k)); // floor: rounding never takes it past 4 MP
 canvas.getContext("2d").drawImage(img,0,0,canvas.width,canvas.height);
 return{src:canvas.toDataURL("image/png"),w:canvas.width,h:canvas.height}}
return {SCHEMA,clone,validate,textLayout,arrowGeometry,imageEffects,imageCropped,mosaicSource,layerSVG,svg,scenePng,pngPayload,imageText,clipboardImage,picture};
})();
""")


_WORKBENCH_DESIGN = {
    "regions": ("library", "editor", "pager", "status", "toolbar", "paste", "pixel"),
    "movable": ("status",),
    "variables": ("--ui-workbench-gap", "--ui-workbench-padding"),
}


_WORKBENCH_RAIL = "--ui-workbench-rail"


def _workbench_design_vocabulary(spec):
    # Optional workbench-specific rail. Old two-variable documents retain
    # exactly their existing data and CSS. If used, every preset declares it.
    rows = spec.get("presets") if isinstance(spec, dict) else None
    extended = isinstance(rows, list) and any(
        isinstance(row, dict) and isinstance(row.get("vars"), dict) and _WORKBENCH_RAIL in row["vars"]
        for row in rows)
    return ({**_WORKBENCH_DESIGN, "variables": (*_WORKBENCH_DESIGN["variables"], _WORKBENCH_RAIL)}
            if extended else _WORKBENCH_DESIGN)


def _workbench_design(spec):
    data = validate_design_presets(spec, **_workbench_design_vocabulary(spec))
    if data["scope"] != "workbench" or any(
            value not in (("0px", "400px") if key == _WORKBENCH_RAIL else ("8px", "16px", "24px"))
            for row in data["presets"] for key, value in row["vars"].items()):
        raise ValueError("workbench design requires scope workbench, 8/16/24px spacing and optional 0/400px rail")
    return data


def _workbench_card_css(design):
    # Only the closed nonzero rail design has grouped cards and a desktop
    # rail. The stage, page grid, toolbar groups and native controls are
    # untouched DOM nodes. In a narrow viewport the reading order is vertical.
    rules = []
    for preset in design["presets"]:
        if preset["vars"].get(_WORKBENCH_RAIL) != "400px":
            continue
        scope = f':where([data-ui-design-scope="workbench"][data-ui-design="{preset["id"]}"])'
        rules.extend((
            f'{scope} .slides-deck{{box-sizing:border-box;min-width:0;flex-direction:column;flex-wrap:nowrap;align-items:stretch;align-content:stretch}}',
            f'{scope} .slides-deck>[data-ui-design-region]:not(dialog){{flex:none;width:100%;max-width:100%;min-width:0;box-sizing:border-box}}',
            f'{scope} .ui-toolbar-row:is([data-ui-group],[data-ui-candidates]):not([hidden])'
            '{box-sizing:border-box;width:100%;min-width:0;padding:8px;border:1px solid var(--ui-border);border-radius:var(--ui-radius);background:var(--ui-panel)}',
            f'{scope} .ui-toolbar-row>:is(button,a){{max-width:100%;overflow-wrap:anywhere}}',
            f'@media not all and (max-width:960px){{{scope} .slides{{flex-direction:row;max-width:none}}'
            f'{scope} .slides-deck{{flex:0 0 var({_WORKBENCH_RAIL});width:var({_WORKBENCH_RAIL});max-width:var({_WORKBENCH_RAIL})}}'
            f'{scope} .slides>.ui-stage{{max-width:calc(100vw - var({_WORKBENCH_RAIL}))}}'
            f'{scope} #slides-grid:not([hidden]){{width:calc(100vw - var({_WORKBENCH_RAIL}))}}}}',
            f'@media(max-width:960px){{{scope} .slides{{flex-direction:column;max-width:960px}}'
            f'{scope} .slides-deck{{flex:1;width:100%}}'
            f'{scope} .slides>.ui-stage{{max-width:100%;--ui-stage-room:64dvh}}'
            f'{scope} #slides-grid:not([hidden]){{width:100%;max-height:64dvh;overflow:auto}}}}',
        ))
    return "\n" + "\n".join(rules) + "\n" if rules else ""


def workbench_pages(slide_shell, presets, *, layout=None, design_presets=None, handwriting_module=None):
    """Render native workbench HTML. Optional layout is parsed author data (e.g. TOON):
    lists named page, deck and toolbar, each containing every existing region exactly once.
    The default retains the original HTML; the editor, CSP, assets and persistence are unchanged.
    For a switchable design, call workbench_static_assets with the same design_presets.
    Only the status region moves; the native layout/label preference is one draft field.
    """
    if layout is None:
        layout = {}
    elif (not isinstance(layout, Mapping) or set(layout) != {"page", "deck", "toolbar"}
          or not all(isinstance(order, list) for order in layout.values())):
        raise ValueError("workbench layout must name page, deck and toolbar region lists")
    def script_data(name, value):
        payload = script_json(value, ensure_ascii=True, separators=(",", ":"))
        return f'<script type="application/json" id="{name}">{payload}</script>'

    tag = '<script defer src="studio.js"></script>'       # 📽️ one page: the editor (the tools page beside it is retired)
    data = script_data("workbench-shell", slide_shell) + script_data("workbench-presets", presets)
    design = _workbench_design(design_presets) if design_presets is not None else None
    if design is not None:
        default = _workbench_default_preset(design)["regions"]
        if "deck" in layout and layout["deck"] != default:
            raise ValueError("workbench layout deck order must match the default design")
        data += script_data("workbench-design-presets", design)
    page = workbench_slides_html(workbench_parts(toolbar_order=layout.get("toolbar"), design=design is not None),
                                 page_order=layout.get("page"), deck_order=layout.get("deck"), design=design, handwriting_module=handwriting_module)
    return {"index.html": page.replace(tag, data + '<script defer src="model.js"></script>' + tag, 1).encode()}


def workbench_static_assets(*, design_presets=None):
    """Build the distributable CSS and JavaScript in the provider repository."""
    from pswlib.element_appearance import element_appearance_client_js, studio_layer_appearance_hooks_js

    modules = dict.fromkeys(module for name in _WORKBENCH_COMPONENTS for module in COMPONENTS[name]["js"])
    controls = "".join(_workbench_classic(name) for name in modules)
    extra = ""
    if design_presets is not None:
        design = _workbench_design(design_presets)
        # A classic-script projection of the canonical shared module, in its own lexical scope.
        controls += "const bindDesignPresets = (() => {\n" + _workbench_classic("records.js") + "\nreturn bindDesignPresets;})();\n"
        extra = ", bindDesignPresets"
    runtime = ("/* ⬇️ pysaiyanweboo */\n(() => {\n" + controls
               + "globalThis.PySaiyanWeBoo = { pagerSet, pagerIndex, bindLabels, bindToolbar" + extra + " };\n})();\n/* ⬆️ pysaiyanweboo */\n")
    pixel_grid = ("const WorkbenchPixelGrid = (() => {\n" + _workbench_classic("pixel-grid.js")
                  + "return {canonical:pixelGridValidate,resize:pixelGridResize,svg:pixelGridSvg,rgba:pixelGridRGBA,base64Length,pngHeader:pixelGridHeader,pngChunk};\n})();\n")
    appearance_boot = (
        element_appearance_client_js()
        + studio_layer_appearance_hooks_js(scope="slides-layer")
    )
    slides_js = _WORKBENCH_SLIDES_JS.replace(
        "render();\nwindow.IronmateSlideStudio",
        appearance_boot + "\nrender();\nwindow.IronmateSlideStudio",
        1,
    )
    css = workbench_css()
    if design_presets is not None:
        # One preference: the design preset owns the existing label presentation (no second label keeper).
        slides_js = slides_js.replace("PySaiyanWeBoo.bindLabels();",
            'PySaiyanWeBoo.bindDesignPresets(document.body, JSON.parse(document.getElementById("workbench-design-presets").textContent), '
            '{chromeKey:"workbench-design", onApplied: design => {document.body.dataset.uiLabels=design.labels==="words"?"words":"emoji";}});', 1)
        css += "\n" + design_presets_css(design_presets, **_workbench_design_vocabulary(design_presets))
        css += ('\n:where([data-ui-design-scope="workbench"]) .slides-deck{gap:var(--ui-workbench-gap,16px);padding:var(--ui-workbench-padding,16px)}'
                '\n:where([data-ui-design-scope="workbench"]) [data-ui-design-local]{display:inline-flex;flex-wrap:wrap;gap:8px;max-width:100%}'
                '\n:where([data-ui-design-scope="workbench"]) #workbench-design{min-width:0;max-width:100%}\n')
        css += _workbench_card_css(design)
    script = "\n".join((_workbench_core(), pixel_grid, _workbench_classic("pixel-editor.js"), _WORKBENCH_TOOLS_JS, runtime, slides_js))
    return {"studio.js": script.encode(), "style.css": css.encode()}


_WORKBENCH_TOOLS_JS = r"""function buildIronmateCatalog() {
  const [rows, catalog] = JSON.parse(document.getElementById("workbench-presets").textContent);
  for (const key of Object.keys(catalog.grids)) {
    catalog.grids[key] = catalog.grids[key].map(index => rows[index]);
  }
  return catalog;
}
// 📜 ui-toon (PySaiyanWeBoo's bridge to Ironmate, chrome_html): the page asks; a host that holds Ironmate's TOON reader/writer (and,
// for 📤 PPTX, op "pptx", its deck writer page_ooxml.deck_file) claims the event (preventDefault) and answers resolve(text or value) /
// reject(error). Nobody claims it → the caller keeps JSON (a PPTX needs the host).
function toonViaHost(op, input, target = document) {
  return new Promise((resolve, reject) => {
    if (target.dispatchEvent(new CustomEvent("ui-toon", { cancelable: true, detail: { op, input, resolve, reject } })))
      reject(Error("no TOON host"));
  });
}
// 📜 A work's original: saved as TOON, or as the same JSON where no host writes TOON; opened from either. One way for the deck and the dot art.
async function saveOriginal(name, value) {
  try {
    save(name + ".toon", await toonViaHost("dump", value), "text/plain;charset=utf-8");
    return "TOON";
  } catch {
    save(name + ".json", JSON.stringify(value), "application/json");
    return "JSON";
  }
}
async function readOriginal(text) {
  return /^[{[]/.test(text.trimStart()) ? JSON.parse(text)
    : toonViaHost("parse", text).catch(() => { throw Error("TOON を読めませんでした（JSON なら開けます）。"); });
}
// 📋 Copied as text, or saved as .txt where the device refuses the clipboard. true: it is on the clipboard.
async function copyOrSave(text, name) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    save(name, text, "text/plain");
    return false;
  }
}
function save(name, data, type) {
  const url = URL.createObjectURL(data instanceof Blob ? data : new Blob([data], { type })),
    a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
/* 👾 the dot-art editor (the editor's page): browser only. */
if (typeof document !== "undefined" && document.getElementById("pixel-editor")) (function () {
"use strict";
  const $ = (id) => document.getElementById(id);
  const C = WorkbenchPixelGrid;
  const status = (text, error = false) => {
    const output = $("pixel-status");
    output.textContent = text;
    output.dataset.error = error;
  };
  const action = (id, fn) =>
    $(id).addEventListener("click", () =>
      Promise.resolve()
        .then(fn)
        .catch((e) => status(e.message, true)),
    );
  const editor = $("pixel-editor");
  editor.addEventListener("toggle", function start() {
    if (!editor.open) return;
    editor.removeEventListener("toggle", start);
    const workbench = bindPixelEditor({
      root: $("pixels"), catalog: buildIronmateCatalog(), gridTools: C, save, saveOriginal, readOriginal, copyOrSave,
      pngPayload: StudioCore.pngPayload, status,
    });
    window.IronmateWorkbench = workbench;
    action("place-grid", async () => {
      const art = new File([await workbench.png()], "ドット絵.png", { type: "image/png" });
      if (await window.IronmateSlideStudio.act("pixels", art)) editor.open = false; // 👾 → this page, crisp
    });
  });
  // 📚 a shape picked in the pull-down at the top of the deck: 👾 opens (bound on its first toggle) and draws it from the presets
  let shown = "";
  $("pixel-library")?.addEventListener("change", (event) => {
    const mask = event.target.value;
    if (!mask) return;
    if (window.IronmateWorkbench?.edited && !confirm("編集中のドット絵を、選んだ形で描き直しますか？")) { event.target.value = shown; return; }
    shown = mask;
    const draw = () => { $("mask").value = mask; $("generate").click(); };
    if (editor.open) draw();
    else { editor.addEventListener("toggle", draw, { once: true }); editor.open = true; }
  });
})();

"""

_WORKBENCH_SLIDES_JS = r"""/* Slides UI (data-page~="slides"): browser only. The slide stays pinned on top (PySaiyanWeBoo's 🖼️ stage), every control is
   an emoji (its words are in aria-label/title), PySaiyanWeBoo's pager (⬅️ 1/N ➡️) turns pages, and the deck is the same
   JSON / PPTX as Slide Studio. */
if (typeof document !== "undefined" && document.body && (document.body.dataset.page || "").split(" ").includes("slides")) (function () {
"use strict";
const C = window.StudioCore,
  D = window.IronmateSlides,
  $ = (id) => document.getElementById(id),
  stage = $("slides-stage"),
  edit = $("slides-edit"),
  pages = $("slides-pager"), // PySaiyanWeBoo's pager, as ⬅️ 1/N ➡️ (🗂️ shows every page)
  STORE = "ironmate-slides-deck",
  textSize = Number(document.body.dataset.textSize),
  scales = document.body.dataset.textScale.split(" ").map(Number),
  plain = scales.indexOf(1);
const blank = (w = 1280, h = 720) => ({ schema: C.SCHEMA, width: w, height: h, background: "#FFFFFF", layers: [] });
let deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] },
  active = 0,
  level = plain,
  textFactor = 1,
  selected = null,
  editing = null,
  editBefore = null,
  drag = null,
  frame = 0,
  serial = 0,
  past = [],
  future = [],
  heldState = null; // one RAM-only checkpoint, never written to storage or exports
const slide = () => deck.slides[active],
  picked = () => slide().layers.find((l) => l.id === selected),
  uid = (kind) => `${kind}-${Date.now().toString(36)}-${++serial}`,
  pct = (v, of) => `${(v / of) * 100}%`,
  state = () => JSON.stringify({ deck, active, level, textFactor });
let status = { text: "", error: false, code: "" }, saveFailed = false;
function note(text, error = false, code = "") {
  // 💬 one line under the slide: a new text replaces the last (not an error unless said so; an error keeps its code, e.g.
  // clipboard-denied), note() alone redraws it with ⚠️ 💾 when the device could not keep the deck
  if (text !== undefined) status = { text, error, code: error ? code || "" : "" };
  const s = $("slides-status");
  s.textContent = [status.text, saveFailed && "⚠️ 💾"].filter(Boolean).join(" ");
  s.dataset.error = status.error || saveFailed;
  s.dataset.code = status.code;
}
function restore(text) {
  const saved = JSON.parse(text);
  deck = D.validate(saved.deck);
  active = Math.min(Math.max(0, saved.active | 0), deck.slides.length - 1);
  level = scales[saved.level] ? saved.level : plain;
  textFactor = Number.isFinite(saved.textFactor) && saved.textFactor >= Math.min(...scales)
    && saved.textFactor <= Math.max(...scales) ? saved.textFactor : scales[level];
}
function keep() {
  try {
    localStorage.setItem(STORE, state());
    saveFailed = false;
  } catch {
    saveFailed = true; // 端末の自動保存がいっぱい（画像が大きいとき）。📤 で TOON に保存できる
  }
  saves += 1;
  note();
}
function record(before) {
  if (before === state()) return;
  past.push(before);
  if (past.length > 64) past.shift();
  future = [];
  keep();
}
function validatedEdit(fn) {
  const before = state(), previousSelection = selected;
  try {
    fn();
    D.validate(deck);
  } catch (e) {
    restore(before);
    selected = previousSelection;
    throw e;
  }
  return before;
}
function change(fn) {
  record(validatedEdit(fn));
  render();
}
function fit(l, least = 0) {
  // 📏 文字は箱の幅で折り返し、高さは行数に合わせて伸ばす（書き出しと同じ 1.3 行送り）
  if (l.kind === "text") l.h = Math.max(least, Math.ceil(C.textLayout(l).flat().length * l.fontSize * 1.3));
}
// ✂️ 🌫️ 切り抜き → モザイク → ぼかし。The deck keeps the original and the numbers (crop: 元の画像に対する割合, blur: スライド上の px); the core
// (StudioCore) checks and draws them itself (validate, layerSVG, layerPng), so every layer goes to it as it is.
const effects = (l) => (l.kind === "image" ? C.imageEffects(l) : { crop: null, blur: 0 });
const mosaics = new Map(),
  mosaicKey = (l) => l.src + ":" + l.cell + ":" + l.levels + ":" + JSON.stringify(effects(l).crop), // モザイクは切り抜いた範囲の中だけで数える
  needsMosaic = (l) => l.kind === "image" && (l.cell !== 1 || l.levels !== 256);
function mosaic(l) {
  const key = mosaicKey(l);
  if (mosaics.has(key)) return mosaics.get(key);
  const img = new Image(), { cell, levels, crop } = l;
  img.src = l.src;
  const entry = { src: l.src };
  entry.ready = img.decode().then(() => {
    entry.src = C.mosaicSource(img, cell, levels, crop);
  });
  mosaics.set(key, entry);
  if (mosaics.size > 16) mosaics.delete(mosaics.keys().next().value);
  return entry;
}
function slideImages(s) {
  const entries = new Map(), byLayer = new Map();
  for (const l of s.layers) if (needsMosaic(l)) {
    const key = mosaicKey(l);
    if (!entries.has(key)) entries.set(key, mosaic(l));
    byLayer.set(l.id, entries.get(key));
  }
  return { source: (l) => byLayer.get(l.id)?.src ?? l.src, pending: [...entries.values()] };
}
async function slideSource(s) {
  const { source, pending } = slideImages(s);
  await Promise.all(pending.map((e) => e.ready));
  return source;
}
const pagePng = async (s = slide()) => C.scenePng(s, await slideSource(s)); // 🖼️ このページ（📤 PNG・Base64）
const paintVersions = new WeakMap();
function paint(node, s, format = () => {}) {
  const token = {};
  paintVersions.set(node, token);
  const draw = (source) => {
    if (paintVersions.get(node) !== token) return;
    node.innerHTML = C.svg(s, source);
    format(node.firstElementChild);
  };
  const { source, pending } = slideImages(s);
  draw(source);
  if (pending.length) Promise.all(pending.map((e) => e.ready)).then(() => draw(source)).catch((e) => {
    if (paintVersions.get(node) === token && (node.isConnected || node.host?.isConnected)) note(e.message, true);
  });
}
function render() {
  const s = slide();
  stage.style.setProperty("--ui-stage-w", s.width); // 🖼️ PySaiyanWeBoo's stage takes the page's own shape
  stage.style.setProperty("--ui-stage-h", s.height);
  $("slides-svg").style.background = s.background === "none" ? "repeating-conic-gradient(#e4e9e2 0 25%,#f7f9f4 0 50%) 0 0/16px 16px" : "";
  paint($("slides-svg"), s); // 👀 打っている文字もそのままスライドに出る
  renderGrid();
  renderInspector();
  PySaiyanWeBoo.pagerSet(pages, active, deck.slides.length);
  const box = $("slides-pick"),
    l = picked();
  box.hidden = !l;
  if (l)
    Object.assign(box.style, { left: pct(l.x, s.width), top: pct(l.y, s.height), width: pct(l.w, s.width), height: pct(l.h, s.height),
      transform: `rotate(${l.rotation}deg)` });
  layerList(s);
  renderTabs();
  pageList();
  const top = !l || s.layers.at(-1) === l, bottom = !l || s.layers[0] === l,
    off = { edit: !["text", "clock"].includes(l?.kind), look: !l, turn: !l, duplicate: !l || s.layers.length >= 100,
    forward: top, front: top, backward: bottom, back: bottom,
    delete: !l, undo: !past.length, "undo-2": past.length < 2, redo: !future.length, "redo-2": future.length < 2,
    restore: heldState === null,
    "slide-delete": deck.slides.length < 2, "slide-up": active === 0, "slide-down": active === deck.slides.length - 1, smaller: level === 0, bigger: level === scales.length - 1, reset: level === plain };
  for (const [act, disabled] of Object.entries(off)) document.querySelector(`[data-act="${act}"]`).disabled = disabled;
  for (const act of ["undo", "undo-2", "redo", "redo-2", "hold", "restore"]) {
    const button = document.querySelector(`[data-act="${act}"]`);
    if (button.dataset.chromeHistory !== act) button.dataset.chromeHistory = act;
  }
}
const tabs = $("slides-tabs"), addTab = $("slides-tab-add"), listTab = $("slides-tab-list");
let tabDrag = null;
function selectPage(index) {
  if (busy || drag || !Number.isInteger(index) || index < 0 || index >= deck.slides.length) {
    PySaiyanWeBoo.pagerSet(pages, active, deck.slides.length);
    return;
  }
  finishEdit();
  if (index !== active) {
    active = index;
    selected = null;
    keep();
  }
  render();
}
function renderTabs() {
  const key = `${active} ${deck.slides.length}`;
  // A tab is only a projection of the deck, not another copy of a scene or history.
  if (tabs.dataset.key !== key) {
    tabs.dataset.key = key;
    while (tabs.children.length > deck.slides.length) tabs.lastElementChild.remove();
    while (tabs.children.length < deck.slides.length) {
      const cell = document.createElement("div"), b = document.createElement("button"), close = document.createElement("button");
      const index = tabs.children.length;
      cell.className = "slides-tab";
      b.type = close.type = "button";
      b.dataset.slideTab = index;
      b.draggable = true;
      b.textContent = String(index + 1);
      b.setAttribute("aria-label", `スライド ${index + 1}`);
      close.textContent = "×";
      close.dataset.slideClose = index;
      close.setAttribute("aria-label", `スライド ${index + 1} を削除`);
      cell.append(b, close);
      tabs.append(cell);
    }
    [...tabs.children].forEach((cell, i) => {
      const [b, close] = cell.children, current = i === active;
      cell.toggleAttribute("data-active", current);
      if (current) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
      close.hidden = !current || deck.slides.length < 2;
    });
    const cell = tabs.children[active], rect = cell.getBoundingClientRect(), rail = tabs.getBoundingClientRect();
    if (rect.left < rail.left) tabs.scrollLeft += rect.left - rail.left;
    else if (rect.right > rail.right) tabs.scrollLeft += rect.right - rail.right;
  }
  addTab.disabled = deck.slides.length >= 20;
  listTab.setAttribute("aria-expanded", String(pagesOpen));
}
tabs.addEventListener("click", e => {
  const page = e.target.closest("[data-slide-tab]"), close = e.target.closest("[data-slide-close]");
  if (page) selectPage(Number(page.dataset.slideTab));
  else if (close && Number(close.dataset.slideClose) === active && !busy && !drag) {
    press("slide-delete");
    tabs.children[active]?.firstElementChild.focus({preventScroll:true});
  }
});
tabs.addEventListener("keydown", e => {
  if (!e.target.closest("[data-slide-tab]") || e.altKey || e.ctrlKey || e.metaKey) return;
  const action = {ArrowLeft: "prev", ArrowRight: "next", Home: "first", End: "last"}[e.key];
  if (!action) return;
  e.preventDefault(); // the shared pager must not handle the same key twice
  selectPage(PySaiyanWeBoo.pagerIndex(active, deck.slides.length, action, true));
  tabs.children[active]?.firstElementChild.focus({preventScroll:true});
});
addTab.addEventListener("click", () => press("slide-add"));
listTab.addEventListener("click", () => press("pages"));
function clearTabDrag() {
  tabDrag = null;
  for (const cell of tabs.children) cell.removeAttribute("data-drop");
}
tabs.addEventListener("dragstart", e => {
  const b = e.target.closest("[data-slide-tab]");
  if (!b || busy || drag || !e.dataTransfer) { e.preventDefault(); return; }
  tabDrag = {index: Number(b.dataset.slideTab), saves};
  e.dataTransfer.setData("text/plain", b.textContent);
  e.dataTransfer.effectAllowed = "move";
});
tabs.addEventListener("dragover", e => {
  const b = e.target.closest("[data-slide-tab]");
  if (!b || !tabDrag || tabDrag.saves !== saves) return;
  e.preventDefault();
  e.dataTransfer.dropEffect = "move";
  for (const cell of tabs.children) cell.toggleAttribute("data-drop", cell === b.parentElement);
});
tabs.addEventListener("drop", e => {
  const b = e.target.closest("[data-slide-tab]"), from = tabDrag;
  if (!b || !from || from.saves !== saves) { clearTabDrag(); return; }
  e.preventDefault();
  clearTabDrag();
  const to = Number(b.dataset.slideTab);
  if (from.index !== to && !busy && !drag) {
    finishEdit();
    run(() => movePage(from.index, to));
    tabs.children[active]?.firstElementChild.focus({preventScroll:true});
  }
});
tabs.addEventListener("dragend", clearTabDrag);
let pagesOpen = false,
  saves = 0; // 🗂️ 一覧の絵は保存のたびに描き直す（ドラッグ中は描かない）
function pageList() {
  const row = $("slides-pages"),
    key = pagesOpen && `${saves} ${active} ${deck.slides.length}`;
  if (row.dataset.key === String(key)) return;
  row.dataset.key = key;
  row.hidden = !pagesOpen;
  row.replaceChildren(...(pagesOpen ? deck.slides : []).map((s, i) => {
    const b = document.createElement("button");
    b.type = "button";
    const label = document.createElement("span");
    paint(label, s, (picture) => {
      picture.setAttribute("width", 80);
      picture.setAttribute("height", Math.round((80 * s.height) / s.width));
      picture.setAttribute("aria-hidden", "true");
    });
    b.append(label);
    b.append(String(i + 1)); // 番号に今のページの下線が付く
    b.setAttribute("aria-label", `${i + 1}/${deck.slides.length}`);
    if (i === active) b.setAttribute("aria-current", "step");
    b.addEventListener("pointerdown", (e) => e.preventDefault());
    b.addEventListener("click", () => {
      pagesOpen = false;
      selectPage(i);
      tabs.children[active]?.firstElementChild.focus({preventScroll:true});
    });
    return b;
  }));
}
let gridOpen = false, inspectorOpen = false;
const grid = $("slides-grid"), inspector = $("slides-inspector");
stage.tabIndex = -1;
function renderGrid() {
  const first = active - active % 4, key = gridOpen ? `${saves} ${active} ${deck.slides.length}` : "";
  if (grid.dataset.key === key) return;
  grid.dataset.key = key;
  grid.hidden = !gridOpen;
  document.querySelector('[data-act="grid"]').setAttribute("aria-pressed", String(gridOpen));
  if (!gridOpen) {
    grid.before(stage);
    grid.replaceChildren();
    return;
  }
  const slots = deck.slides.slice(first, first + 4).map((s, i) => {
    const index = first + i, slot = document.createElement("div");
    if (index === active) return slot;
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-label", `${index + 1} 枚目を編集`);
    const drawing = document.createElement("span").attachShadow({mode: "open"});
    paint(drawing, s, (svg) => {
      svg.setAttribute("width", "100%");
      svg.removeAttribute("height");
      svg.setAttribute("aria-hidden", "true");
    });
    button.append(drawing.host);
    button.addEventListener("click", () => {
      selectPage(index);
      stage.focus({ preventScroll: true });
    });
    slot.append(button);
    return slot;
  });
  const editorSlot = slots[active - first];
  // During a save keep the focused stage in place, including an open text editor.
  if (stage.parentElement?.parentElement === grid && grid.children[active - first] === stage.parentElement) {
    slots[active - first] = stage.parentElement;
    for (const [i, slot] of slots.entries()) if (i !== active - first) {
      if (grid.children[i]) grid.children[i].replaceWith(slot);
      else grid.append(slot);
    }
    while (grid.children.length > slots.length) grid.lastElementChild.remove();
  } else {
    editorSlot.append(stage);
    grid.replaceChildren(...slots);
  }
}
// 🎛️ a field belongs to a kind of layer (data-kinds; none: every layer) or to the page ("page": nothing is selected)
const fieldFor = (input, l) => (input.dataset.kinds ? input.dataset.kinds.split(" ").includes(l ? l.kind : "page") : !!l);
// ✂️ 🌫️ 切り抜きは % で見せる（元の画像に対する割合）。ぼかしは無ければ 0
const WHOLE = { x: 0, y: 0, w: 1, h: 1 },
  cropField = (key) => (/^crop[xywh]$/.test(key) ? key[4] : ""),
  shown = (l, key) => (cropField(key) ? Math.round((effects(l).crop ?? WHOLE)[cropField(key)] * 1e4) / 100 : key === "blur" ? effects(l).blur : l[key]);
function recrop(l, crop) {
  // 絵は動かず同じ大きさのまま、箱が切り抜いた形・場所に合う（比率を保つ）
  const next = C.imageCropped(l, crop);
  if (!("crop" in next)) delete l.crop;
  Object.assign(l, next);
}
function renderInspector() {
  const l = picked(), s = slide();
  inspector.hidden = !inspectorOpen;
  document.querySelector('[data-act="inspect"]').setAttribute("aria-expanded", String(!inspector.hidden));
  for (const input of inspector.querySelectorAll("[data-property]")) {
    const key = input.dataset.property;
    input.closest("label").hidden = !fieldFor(input, l);
    if (input.closest("label").hidden || document.activeElement === input) continue;
    if (!l) {
      if (key === "transparent") input.checked = s.background === "none";
      else input.value = key === "background" ? (s.background === "none" ? "#ffffff" : s.background.toLowerCase()) : s[key];
    } else if (input.type === "checkbox") input.checked = Boolean(l[key]);
    else if (key === "crop") input.disabled = !effects(l).crop; // ↩️ 切り抜きを戻す
    else input.value = shown(l, key) ?? (input.tagName === "SELECT" ? input.options[0].value : "");
  }
  syncLayerAppearance();
}
function setPage(key, input) {
  // 🖼️ 幅・高さはすべてのページ（PNG・PPTX もこの大きさ。置いたものはそのまま）、背景・透明はこのページ
  const s = slide();
  if (key === "width" || key === "height") for (const x of deck.slides) x[key] = input.valueAsNumber;
  else if (key === "transparent")
    s.background = input.checked ? "none" : inspector.querySelector('[data-property="background"]').value.toUpperCase();
  else s.background = input.value.toUpperCase();
}
inspector.addEventListener("change", (e) => {
  const input = e.target, key = input.dataset.property, l = picked();
  if (!key || !fieldFor(input, l)) return;
  if (input.type === "number" && (!input.value || !input.checkValidity())) {
    input.value = l ? shown(l, key) : slide()[key];
    return;
  }
  run(() => change(() => {
    if (!l) return setPage(key, input);
    if (cropField(key)) {
      const c = { ...(effects(l).crop ?? WHOLE), [cropField(key)]: input.valueAsNumber / 100 };
      return recrop(l, { ...c, w: Math.min(c.w, 1 - c.x), h: Math.min(c.h, 1 - c.y) });
    }
    l[key] = input.type === "number" ? input.valueAsNumber : input.type === "checkbox" ? input.checked : input.value;
    if (key === "mono" && l.mono && !/^#/.test(l.fill ?? "")) l.fill = "#000000"; // 単色は 🎨 の塗りで（画像はまず黒）
    if (l.kind === "text" && ["italic", "w", "fontSize"].includes(key)) fit(l);
  }));
});
inspector.addEventListener("click", (e) => {
  const l = picked();
  if (e.target.dataset?.property === "crop" && l?.kind === "image") run(() => change(() => recrop(l, null)));
});
function layerList(s) {
  // 📚 奥 → 手前。2 つ以上あるときだけ出し、重なって触れないものもここから選べる（文字は先頭 3 字、ほかは形の記号）
  const row = $("slides-layers"),
    faces = s.layers.map((l) => (l.kind === "text" && [...new Intl.Segmenter().segment(l.text.trim())].slice(0, 3).map((g) => g.segment).join(""))
      || { text: "🔤", rect: "⬜", ellipse: "⚪", triangle: "🔺", arrow: "➡️", clock: "🕒", image: "🖼️" }[l.kind] || "▫️"),
    key = JSON.stringify([faces, s.layers.map((l) => l.id), selected]);
  if (row.dataset.key === key) return;
  row.dataset.key = key;
  row.hidden = s.layers.length < 2;
  row.replaceChildren(...(row.hidden ? [] : s.layers).map((l, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = faces[i];
    b.setAttribute("aria-label", `${i + 1} ${faces[i]}`);
    if (l.id === selected) b.setAttribute("aria-current", "step");
    b.addEventListener("pointerdown", (e) => e.preventDefault());
    b.addEventListener("click", () => {
      finishEdit();
      selected = l.id;
      render();
    });
    return b;
  }));
}
function later() {
  if (!frame) frame = requestAnimationFrame(() => ((frame = 0), render()));
}
const clockText = (l) => `${String(l.hour).padStart(2, "0")}:${String(l.minute).padStart(2, "0")}`;
function clockSet(l, text) {
  // 🕒 14:30 / 9:05（時 0–23、分 0–59）。読めないうちは前の時刻のまま
  const m = /^\s*(\d{1,2})\s*[:：]\s*(\d{2})\s*$/.exec(text);
  if (m && +m[1] < 24 && +m[2] < 60) [l.hour, l.minute] = [+m[1], +m[2]];
}
const handScope = document.querySelector("[data-slide-handwriting]"),
  handOpen = handScope?.querySelector("#slides-hand-open"),
  handHost = handScope?.querySelector("#slides-hand-host"),
  handTemplate = handScope?.querySelector("#slides-hand-template");
let handTicket = 0, handBinding = null;
function closeSlideHandwriting() {
  ++handTicket;
  handBinding?.dispose();
  handBinding = null;
  handHost?.replaceChildren();
}
handOpen?.addEventListener("click", async () => {
  closeSlideHandwriting();
  const ticket = handTicket, owner = editing, scene = slide(), layer = picked();
  if (!owner || layer?.kind !== "text" || layer.id !== owner) return;
  try {
    const {bindJapaneseHandwriting} = await import(handScope.dataset.slideHandwriting);
    const current = () => ticket === handTicket && slide() === scene && editing === owner && picked() === layer && !edit.hidden;
    if (!current()) return;
    const panel = handTemplate.content.firstElementChild.cloneNode(true);
    handHost.append(panel);
    handBinding = bindJapaneseHandwriting(panel, edit, {isCurrent: current});
    panel.querySelector("[data-hand-close]").onclick = () => {edit.focus();closeSlideHandwriting()};
  } catch {
    if (ticket === handTicket) {closeSlideHandwriting();note("手書き入力を準備できませんでした", true)}
  }
});
function startEdit(before = state()) {
  const l = picked();
  if (!l || !["text", "clock"].includes(l.kind)) return;
  closeSlideHandwriting();
  editing = l.id;
  if (handOpen) handOpen.hidden = l.kind !== "text";
  editBefore = before;
  edit.value = l.kind === "clock" ? clockText(l) : l.text;
  edit.hidden = false; // ⌨️ 固定したスライドのすぐ下で打つ（16 px なのでスマホが拡大しない）
  edit.dataset.least = l.h;
  render();
  edit.focus();
}
function finishEdit() {
  if (!editing) return;
  const s = slide(),
    l = s.layers.find((x) => x.id === editing);
  editing = null;
  closeSlideHandwriting();
  if (handOpen) handOpen.hidden = true;
  edit.hidden = true;
  if (l?.kind === "clock") clockSet(l, edit.value);
  else if (l) {
    l.text = edit.value.slice(0, 2000);
    if (l.text.trim()) fit(l, Number(edit.dataset.least));
    else {
      s.layers = s.layers.filter((x) => x !== l); // 空のまま閉じた箱は残さない
      selected = null;
    }
  }
  record(editBefore);
  render();
}
edit.addEventListener("input", () => {
  const l = slide().layers.find((x) => x.id === editing);
  if (!l) return;
  if (l.kind === "clock") clockSet(l, edit.value);
  else {
    l.text = edit.value.slice(0, 2000);
    fit(l, Number(edit.dataset.least));
  }
  later();
});
edit.addEventListener("blur", event => {
  if (!handScope || (event.relatedTarget && !handScope.contains(event.relatedTarget))) finishEdit();
});
if (handScope) {
  // A Read button disables while busy, which may produce focusout with no relatedTarget.
  // Only actual outside focus/pointer or window loss finishes an opted-in text session.
  const finishOutside = event => {
    // Native toolbar/tab actions finish the edit themselves, on activation. Finishing during
    // pointerdown can reflow the button before pointerup on a narrow alternate layout.
    if (event.type === "pointerdown" && event.target.closest("#slides-toolbar button, #slides-tabs [data-slide-tab], #slides-tab-add, #slides-tab-list")) return;
    if (editing && !handScope.contains(event.target)) finishEdit();
  };
  document.addEventListener("focusin", finishOutside);
  document.addEventListener("pointerdown", finishOutside, {capture: true});
  window.addEventListener("blur", finishEdit);
  window.addEventListener("pagehide", finishEdit);
  // The opted-in same-origin host changes views by hash; closing also invalidates a delayed candidate.
  try {
    if (window.parent !== window) {
      window.parent.addEventListener("hashchange", finishEdit);
      window.addEventListener("pagehide", () => window.parent.removeEventListener("hashchange", finishEdit), {once:true});
    }
  } catch { /* a cross-origin host cannot be observed; no cross-origin access is needed */ }
}
new ResizeObserver(() => stage.style.setProperty("--k", stage.clientWidth / slide().width)).observe(stage);

/* 👆 選ぶ・動かす・↘ で大きさ。選んだ文字をもう一度タップすると編集（後からいつでも直せる） */
function point(e) {
  const r = stage.getBoundingClientRect(),
    s = slide();
  return { x: ((e.clientX - r.left) / r.width) * s.width, y: ((e.clientY - r.top) / r.height) * s.height };
}
function hit(p) {
  const layers = slide().layers;
  for (let i = layers.length - 1; i >= 0; i--) {
    const l = layers[i];
    if (p.x >= l.x && p.x <= l.x + l.w && p.y >= l.y && p.y <= l.y + l.h) return l;
  }
  return null;
}
let pageSwipe = null;
stage.addEventListener("pointerdown", (e) => {
  if (pageSwipe && e.pointerType === "touch" && !e.isPrimary) { pageSwipe = null; return; }
  if (busy || pageSwipe || drag || !e.isPrimary || e.button !== 0 || e.target === edit) return;
  const p = point(e),
    grip = !!e.target.closest("[data-grip]"),
    l = grip ? picked() : hit(p),
    before = state(),
    again = !!l && l.id === selected;
  finishEdit();
  selected = l ? l.id : null;
  if (l) {
    drag = { pointerId: e.pointerId, id: l.id, grip, again, before, start: p, x: l.x, y: l.y, w: l.w, h: l.h, moved: false };
    stage.setPointerCapture(e.pointerId);
    e.preventDefault();
  } else if (e.pointerType === "touch") {
    pageSwipe = {id: e.pointerId, x: e.clientX, y: e.clientY};
    stage.setPointerCapture(e.pointerId);
  }
  render();
});
stage.addEventListener("pointermove", (e) => {
  if (drag?.pointerId !== e.pointerId) return;
  const l = picked();
  if (l?.id !== drag.id) return;
  const p = point(e),
    dx = p.x - drag.start.x,
    dy = p.y - drag.start.y;
  if (!drag.moved && Math.hypot(dx, dy) < slide().width / 160) return; // 指のぶれ（1280 なら 8）は動かさない
  drag.moved = true;
  if (drag.grip) {
    l.w = Math.max(16, drag.w + dx);
    l.h = Math.max(16, drag.h + dy);
    fit(l, l.h);
  } else {
    l.x = drag.x + dx;
    l.y = drag.y + dy;
  }
  later();
});
stage.addEventListener("pointerup", (e) => {
  if (pageSwipe?.id === e.pointerId) {
    const dx = e.clientX - pageSwipe.x, dy = e.clientY - pageSwipe.y;
    pageSwipe = null;
    if (Math.abs(dx) >= 48 && Math.abs(dx) > 1.5 * Math.abs(dy))
      selectPage(PySaiyanWeBoo.pagerIndex(active, deck.slides.length, dx < 0 ? "next" : "prev", true));
    return;
  }
  if (drag?.pointerId !== e.pointerId) return;
  const d = drag;
  drag = null;
  if (d.moved) record(d.before);
  else if (d.again && ["text", "clock"].includes(picked()?.kind)) startEdit();
  render();
});
stage.addEventListener("lostpointercapture", e => {
  if (pageSwipe?.id === e.pointerId) pageSwipe = null;
});
stage.addEventListener("pointercancel", (e) => {
  if (pageSwipe?.id === e.pointerId) pageSwipe = null;
  if (drag?.pointerId !== e.pointerId) return;
  if (drag.moved) record(drag.before);
  drag = null;
});

/* ➕ 置くもの（白紙に足すだけ。図形・矢印・画像は Slide Studio と同じ形） */
function place(make) {
  return validatedEdit(() => {
    const s = slide();
    if (s.layers.length >= 100) throw Error("⚠️ 100");
    const l = make(s);
    s.layers.push(l);
    selected = l.id;
  });
}
function shape(kind) {
  return (s) => ({ id: uid(kind), kind, name: kind, x: s.width * 0.375, y: s.height * 0.375, w: s.width * 0.25, h: s.height * 0.25,
    rotation: 0, opacity: 1, fill: "#18A7A1", stroke: "#183C42", strokeWidth: 4 });
}
  /* 🔷 😊 (^^) 候補から置く（Image Studio と同じ候補）。🕒 はいまの時刻。選んだものは 🅱️ 太字・🎨 色・⏫ 手前へ */
function stamp(text) {
  const size = textSize * textFactor * 2;
  return place((s) => {
    const l = { id: uid("text"), kind: "text", name: "text", x: 0, y: 0, w: Math.min(s.width * 0.9, ([...text].length + 1) * size),
      h: Math.ceil(size * 1.3), rotation: 0, opacity: 1, text, fill: "#000000", fontSize: size, font: "sans", mono: false, bold: false,
      wrap: true };
    fit(l);
    l.x = (s.width - l.w) / 2;
    l.y = (s.height - l.h) / 2;
    return l;
  });
}
const COLORS = ["#000000", "#18A7A1", "#D7263D", "#1B6EF3", "#F5B700", "#FFFFFF"], // 🎨 🖌 黒・青緑・赤・青・黄・白
  nextColor = (c) => COLORS[(COLORS.indexOf(String(c).toUpperCase()) + 1) % COLORS.length];
function restyle(fn) {
  const l = picked();
  if (l) change(() => fn(l));
}
function order(to) {
  // ⬆️ ⬇️ ひとつ、⏫ ⏬ いちばん端まで: 選んだものを 📚 の to(今の位置, 手前の端) へ（奥が 0）
  const l = picked();
  if (l) change(() => {
    const s = slide(), rest = s.layers.filter((x) => x !== l), i = s.layers.indexOf(l);
    rest.splice(Math.max(0, Math.min(rest.length, to(i, rest.length))), 0, l);
    s.layers = rest;
  });
}
function travel(from, to, steps) {
  // One or exactly two steps: an insufficient history is not an enabled action.
  if (from.length < steps) return;
  for (let n = 0; n < steps; n++) {
    to.push(state());
    restore(from.pop());
  }
  selected = null;
  keep();
}
function scaleText(next) {
  // 🔽 🔄 🔼 すべてのページの文字を同じ倍率で（タイトルと本文の比は保つ）
  if (!scales[next] || next === level) return;
  change(() => {
    const layers = deck.slides.flatMap((s) => s.layers.filter((l) => l.kind === "text"));
    // Restrict the shared multiplier, not individual sizes, so reset can reverse it.
    let r = scales[next] / textFactor;
    for (const l of layers)
      r = r > 1 ? Math.min(r, 512 / l.fontSize) : Math.max(r, 4 / l.fontSize);
    for (const l of layers) {
      l.fontSize = Math.min(512, Math.max(4, l.fontSize * r)); // absorb float error at the bounds
      fit(l);
    }
    textFactor = Math.min(Math.max(...scales), Math.max(Math.min(...scales), textFactor * r));
    level = next;
  });
}
pages.addEventListener("ui-pager", e => selectPage(e.detail.index));
// Standard Markdown arrives as a .md file or a typed clipboard data URL. Do not guess from arbitrary raw Base64.
const markdownData = /^data:text\/markdown(?:;charset=utf-8)?;base64,/i;
function readMarkdownData(value) {
  const encoded = value.trim().replace(markdownData, "");
  if (!encoded || encoded.length > 350000 || !/^[A-Za-z0-9+/]+={0,2}$/.test(encoded)) throw Error("MarkdownのBase64が不正です。");
  try {
    const data = atob(encoded);
    if (btoa(data) !== encoded) throw Error();
    return new TextDecoder("utf-8", { fatal: true }).decode(Uint8Array.from(data, c => c.charCodeAt(0)));
  } catch {
    throw Error("MarkdownのBase64またはUTF-8が不正です。");
  }
}
function replaceDeck(next) {
  const before = state();
  deck = D.validate(next);
  active = 0;
  level = plain;
  textFactor = 1;
  selected = null;
  record(before);
}
function openMarkdown(text) {
  const pages = splitMarkdownSlides(text.replace(/^\uFEFF/, ""));
  if (!pages.length || pages.length > 20 || pages.some(page => page.content.length > 2000))
    throw Error("Markdownは1〜20ページ、1ページ2000文字までです。");
  const slides = pages.map(({title, body}) => {
    const scene = blank();
    let top = 48;
    for (const [headingLayer, value] of [[true, title], [false, body]]) {
      if (!value) continue;
      const layer = { id: uid("text"), kind: "text", name: headingLayer ? "md-title" : "text", x: 64, y: top,
        w: 1152, h: 1, rotation: 0, opacity: 1, text: value, fill: "#000000", fontSize: headingLayer ? 48 : 32,
        font: "sans", bold: headingLayer, wrap: true };
      fit(layer);
      while (top + layer.h > 674 && layer.fontSize > 12) { layer.fontSize--; fit(layer); }
      if (top + layer.h > 674) throw Error("1ページに収まりません。空行で囲んだ --- で分けてください。");
      scene.layers.push(layer);
      top += layer.h + 18;
    }
    return scene;
  });
  replaceDeck({ schema: D.SCHEMA, title: "Markdown", slides });
}
async function importClipboard(clipboard = navigator.clipboard) {
  let text;
  try { text = await clipboard?.readText?.(); } catch { /* keep existing image clipboard fallback */ }
  if (typeof text === "string" && markdownData.test(text.trim())) { openMarkdown(readMarkdownData(text)); return; }
  // A PNG cut off right after its first bytes is a broken picture, not a note: named as one, it is refused before an older picture comes in.
  const input = typeof text === "string" ? { readText: async () => text.replace(/^[\s\uFEFF]*(?=iVBORw0KGg)/, "data:image/png;base64,"), read: clipboard.read?.bind(clipboard) } : clipboard;
  try {
    return await C.clipboardImage((bytes, mime) => files.image(new Blob([bytes], { type: mime })), input);
  } catch (error) {
    if (typeof text === "string" && text.trim() && !["clipboard-denied", "clipboard-read-failed"].includes(error.code)) throw error;
    if (!["clipboard-denied", "clipboard-unsupported", "clipboard-read-failed", "clipboard-no-image"].includes(error.code)) throw error;
    const box = $("slides-paste-text");
    box.value = "";
    $("slides-paste-status").textContent = "";
    $("slides-paste").showModal();
    box.focus();
  }
}
const turn = (action) => change(() => { // 📄 Ironmate's page operations (at most 20 pages; the last one stays)
  const pages = deck.slides.length;
  ({ deck, active } = D.edit(deck, action, active));
  if (action !== "duplicate" && deck.slides.length !== pages) selected = null;
});
function movePage(from, to) {
  if (!Number.isInteger(from) || !Number.isInteger(to) || from < 0 || to < 0 ||
      from >= deck.slides.length || to >= deck.slides.length || from === to) return;
  change(() => {
    let result = {deck, active: from};
    const direction = from < to ? "down" : "up";
    // Ironmate owns slide order. A drop is one undoable edit even across multiple tabs.
    for (let step = 0; step < Math.abs(to - from); step++)
      result = D.edit(result.deck, direction, result.active);
    if (result.active !== to) throw Error("スライドの移動先が不正です。");
    ({deck, active} = result);
    selected = null;
  });
}
const acts = {
  text() {
    const size = textSize * textFactor,
      before = place((s) => ({ id: uid("text"), kind: "text", name: "text", x: s.width * 0.1,
        y: Math.min(s.height - size * 1.3, s.height * 0.08 + s.layers.filter((l) => l.kind === "text").length * size * 2),
        w: s.width * 0.8, h: Math.ceil(size * 1.3), rotation: 0, opacity: 1, text: "", fill: "#000000",
        fontSize: size, font: "sans", mono: false, bold: false, wrap: true }));
    startEdit(before); // ⌨️ そのまま打てる
  },
  rect: () => record(place(shape("rect"))),
  ellipse: () => record(place(shape("ellipse"))),
  triangle: () => record(place(shape("triangle"))),
  arrow: () => record(place((s) => ({ id: uid("arrow"), kind: "arrow", name: "arrow", x: s.width * 0.25, y: s.height * 0.45,
    w: s.width * 0.5, h: s.height * 0.1, rotation: 0, opacity: 1, fill: "#000000", stroke: "#000000", strokeWidth: 4,
    headSize: 28, headPlacement: "tip", headStyle: "triangle" }))),
  clock() {
    const now = new Date();
    record(place((s) => ({ id: uid("clock"), kind: "clock", name: "clock", x: s.width * 0.5 - s.height * 0.15, y: s.height * 0.35,
      w: s.height * 0.3, h: s.height * 0.3, rotation: 0, opacity: 1, hour: now.getHours(), minute: now.getMinutes(),
      fill: "#FFFFFF", stroke: "#183C42", strokeWidth: 4 })));
  },
  edit: () => startEdit(),
  fill: () => restyle((l) => {
    l.fill = nextColor(l.fill);
    if (l.kind === "arrow") l.stroke = l.fill;
  }),
  stroke: () => restyle((l) => {
    if (!("stroke" in l)) return;
    l.stroke = nextColor(l.stroke);
    if (l.kind === "arrow") l.fill = l.stroke;
  }),
  fade: () => restyle((l) => {
    const steps = [1, 0.75, 0.5, 0.25];
    l.opacity = steps[(steps.indexOf(steps.reduce((a, b) => (Math.abs(b - l.opacity) < Math.abs(a - l.opacity) ? b : a))) + 1) % steps.length];
  }),
  bold: () => restyle((l) => l.kind === "text" && ((l.bold = !l.bold), fit(l))),
  font: () => restyle((l) => l.kind === "text" && ((l.font = l.font === "mono" ? "sans" : "mono"), fit(l))),
  cw: () => restyle((l) => (l.rotation = (l.rotation + 15) % 360)),
  ccw: () => restyle((l) => (l.rotation = (l.rotation - 15) % 360)),
  upright: () => restyle((l) => (l.rotation = 0)),
  inspect() { inspectorOpen = !inspectorOpen; },
  grid() { gridOpen = !gridOpen; },
  pages() {
    pagesOpen = !pagesOpen; // 🗂️ 見るためのもの: ↩️ にも資料にも入らない
  },
  duplicate: () => record(place((s) => {
    const l = C.clone(picked()), step = s.width / 40; // 👥 少しずらして手前に（1280 なら 32）
    return Object.assign(l, { id: uid(l.kind), x: l.x + step, y: l.y + step });
  })),
  forward: () => order((i) => i + 1),
  backward: () => order((i) => i - 1),
  front: () => order((i, last) => last),
  back: () => order(() => 0),
  delete: () => change(() => {
    slide().layers = slide().layers.filter((l) => l.id !== selected);
    selected = null;
  }),
  undo: () => travel(past, future, 1),
  "undo-2": () => travel(past, future, 2),
  redo: () => travel(future, past, 1),
  "redo-2": () => travel(future, past, 2),
  hold: () => { heldState = state(); note("今の状態を一時保持しました（この画面を閉じるまで）"); },
  restore: () => {
    if (heldState === null) return;
    const before = state();
    restore(heldState);
    selected = null;
    record(before); // a normal edit; Undo restores the state before the checkpoint return
    note("一時保持した状態に戻しました");
  },
  smaller: () => scaleText(level - 1),
  reset: () => scaleText(plain),
  bigger: () => scaleText(level + 1),
  "slide-add": () => turn("add"),
  "slide-copy": () => turn("duplicate"),
  "slide-delete": () => turn("delete"),
  "slide-up": () => movePage(active, active - 1),
  "slide-down": () => movePage(active, active + 1),
  new: () => change(() => {
    deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] };
    active = 0;
    level = plain;
    textFactor = 1;
    selected = null;
  }),
  open: () => toolbar.choose("open"), // 📥 a host or IronmateSlideStudio.act without a file: the toolbar's chooser
  image: () => toolbar.choose("image"),
  camera: () => toolbar.choose("camera"),
  clipboard: () => importClipboard(),
  markdown: () => toolbar.choose("markdown"),
  "save-md"() {
    const text = deck.slides.map(scene => scene.layers.filter(l => l.kind === "text")
      .map(l => (l.name === "md-title" ? "# " : "") + l.text).join("\n\n")).join("\n\n---\n\n");
    save("ironmate-slides.md", text + "\n", "text/markdown;charset=utf-8");
  },
  async "save-html"() {
    const pages = [];
    for (const [i, scene] of deck.slides.entries()) {
      const svg = C.svg(scene, await slideSource(scene));
      pages.push('<section><img alt="Slide ' + (i + 1) + '" src="data:image/svg+xml;charset=utf-8,' + encodeURIComponent(svg) + '"></section>');
    }
    save("ironmate-slides.html", '<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
      + '<title>Ironmate Slides</title><style>body{margin:0;background:#ddd}main{max-width:1280px;margin:auto}section{margin:1em;break-after:page}section:last-child{break-after:auto}img{display:block;width:100%;height:auto}</style><main>'
      + pages.join("\n") + "</main></html>", "text/html;charset=utf-8");
  },
  async toon() {
    // 📜 全スライドの原本を TOON で（Ironmate の dump_toon を、ui-toon で答えるホストが動かす）。ホストがなければ同じ中身を JSON で
    if (await saveOriginal("ironmate-slides", JSON.parse(D.deckText(deck))) === "JSON") note("📤 ✅ JSON");
  },
  async svg() {
    const s = slide();
    save(`ironmate-slide-${active + 1}.svg`, C.svg(s, await slideSource(s)), "image/svg+xml");
  },
  async png() {
    save(`ironmate-slide-${active + 1}.png`, await pagePng(), "image/png");
  },
  async base64() {
    // 📋 このページの PNG を data URI で（Flutter など、📥 クリップボードにも）。コピーできない端末では .txt に保存
    const { dataUri } = C.pngPayload(new Uint8Array(await (await pagePng()).arrayBuffer()));
    note(await copyOrSave(dataUri, `ironmate-slide-${active + 1}.base64.txt`) ? "📤 ✅ 📋" : "📤 ✅ 💾");
  },
  async pptx() {
    note("📤 …");
    const sources = new Map();
    for (const s of deck.slides) {
      const source = await slideSource(s);
      for (const l of s.layers) if (needsMosaic(l)) sources.set(mosaicKey(l), source(l));
    }
    // 📽 The page measures (D.pptxRequest: lines, arrow heads, pictures); Ironmate's deck_file writes the PPTX in the host's room
    // ✂️ 🌫️ a cropped or blurred picture goes in as it looks (D.layerPng draws it): the PPTX does not hold what the crop left out
    const ask = await D.pptxRequest(deck, (l) => D.layerPng(l, () => (needsMosaic(l) ? sources.get(mosaicKey(l)) : l.src)));
    const made = await toonViaHost("pptx", ask).catch((error) => {
      throw error?.message === "no TOON host" ? Error("PPTX は 🐍 Ironmate の書き出し役がいる画面で保存できます。") : error;
    });
    save("ironmate-slides.pptx", Uint8Array.fromBase64(made.base64), made.type);
    note(`📤 ✅ ${made.slides}📄`);
  },
};
const files = {
  async image(file, destination = slide(), sampling = "smooth") {
    const p = await C.picture(file, 1920); // 🖼️ 写真は 4MP・長辺 1920 まで縮めて PNG に（画像工房と同じ取り込み）
    if (slide() !== destination) throw Error("スライドが切り替わりました。追加したいページで画像を選び直してください。");
    const before = place((s) => {
      const k = Math.min((s.width * 0.6) / p.w, (s.height * 0.6) / p.h);
      return { id: uid("image"), kind: "image", name: "image", x: (s.width - p.w * k) / 2, y: (s.height - p.h * k) / 2,
        w: p.w * k, h: p.h * k, rotation: 0, opacity: 1, src: p.src, cell: 1, levels: 256, sampling };
    });
    record(before);
  },
  pixels: (file) => files.image(file, slide(), "pixelated"), // 👾 ドット絵はくっきり拡大
  async markdown(file) {
    if (file.size > 256 * 1024) throw Error("Markdownは256 KiB以下です。");
    openMarkdown(new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()));
  },
  async open(file) {
    // 📥 TOON・JSON: 全スライド、またはシーン 1 枚（画像工房・DRAgoWing のヒートマップ）を 1 ページの資料として。↩️ で前の資料へ
    if (file.size > 32 * 1024 * 1024) throw Error("全スライドは32MiB以下です。");
    const data = await readOriginal(await file.text());
    replaceDeck(data?.schema === C.SCHEMA ? { schema: D.SCHEMA, title: "Ironmate", slides: [data] } : data);
  },
};
let busy = false;
async function run(fn) {
  if (busy) return false;
  busy = true;
  try {
    await fn();
    if (!/^📤/.test(status.text)) note("");
    return true;
  } catch (e) {
    note(e.message, true, e.code);
    return false;
  } finally {
    busy = false;
    render();
  }
}
function press(name, value) {
  // 🧰 the one way in: a toolbar press (PySaiyanWeBoo's bindToolbar; 🔷 🎨 🔃 📥 📤 open their candidates themselves), a picked
  // 😊 (^^) (its face), a file 📥's chooser (the toolbar's) chose (its File: 画像 カメラ JSON) and IronmateSlideStudio.act — the same act
  if (name !== "edit") finishEdit();
  if (typeof value === "string") return run(() => record(stamp(value)));
  if (value !== undefined) return run(() => {
    // A native chooser or host can supply a File from another JavaScript realm.
    // Web IDL's Blob accessor checks the actual brand, not the prototype, shape or toStringTag.
    try { Object.getOwnPropertyDescriptor(Blob.prototype, "size").get.call(value); }
    catch { throw Error("ファイルまたは文字列が必要です。"); }
    const action = name === "camera" ? "image" : name; // 📷 a photo is an image
    if (!Object.hasOwn(files, action)) throw Error("このファイル操作には対応していません。");
    return files[action](value);
  });
  if (acts[name]) return run(acts[name]);
}
const toolbar = PySaiyanWeBoo.bindToolbar($("slides-toolbar"), press);
// The shared header invokes the same owner as the standalone toolbar.
const fileActions = new Set([...$("slides-toolbar").querySelectorAll('[data-act="import"],[data-act="export"]')]
  .flatMap(control => control.dataset.acts.split(" ")));
document.addEventListener("ui-chrome-action", event => {
  const key = event.detail?.key;
  if (fileActions.has(key)) press(key);
});
const pasteBox = $("slides-paste-text"), pasteDialog = $("slides-paste");
async function acceptPaste(value) {
  const ok = await run(async () => {
    if (markdownData.test(value.trim())) openMarkdown(readMarkdownData(value));
    else {
      const {bytes, mime} = C.imageText(value);
      await files.image(new Blob([bytes], {type: mime}));
    }
  });
  if (ok) { pasteBox.value = ""; pasteDialog.close(); }
  else $("slides-paste-status").textContent = $("slides-status").textContent;
}
pasteBox.addEventListener("paste", (event) => {
  const value = event.clipboardData?.getData("text/plain");
  if (!value) return;
  event.preventDefault();
  pasteBox.value = value;
  acceptPaste(value);
});
$("slides-paste-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (event.submitter?.value === "cancel") { pasteBox.value = ""; pasteDialog.close(); }
  else acceptPaste(pasteBox.value);
});
// A previous close event may be delivered after a new paste dialog is already open.
pasteDialog.addEventListener("close", () => { if (!pasteDialog.open) pasteBox.value = ""; });
// 🖱️ ファイルをスライドに落とす: TOON・JSON は 📥 TOON・JSON、ほかは 📥 画像（1 つ目だけ）
stage.addEventListener("dragover", (e) => e.dataTransfer?.types.includes("Files") && e.preventDefault());
stage.addEventListener("drop", (e) => {
  const [file] = e.dataTransfer?.files ?? [];
  if (!file) return;
  e.preventDefault();
  press(/json/i.test(file.type) || /\.(?:json|toon)$/i.test(file.name) ? "open" : /\.(?:md|markdown)$/i.test(file.name) ? "markdown" : "image", file);
});
window.addEventListener("pagehide", () => { heldState = null; });
window.addEventListener("pageshow", event => { if (event.persisted) render(); });
document.addEventListener("keydown", (e) => {
  if (e.defaultPrevented || editing || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return; // ← → Home End: the pager's own keys
  if ((e.key === "Delete" || e.key === "Backspace") && selected) run(acts.delete);
  else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") run(e.shiftKey ? acts.redo : acts.undo);
});
try {
  const saved = localStorage.getItem(STORE);
  if (saved) restore(saved);
} catch {
  deck = { schema: D.SCHEMA, title: "Ironmate", slides: [blank()] };
}
stage.style.setProperty("--k", stage.clientWidth / slide().width);
PySaiyanWeBoo.bindLabels(); // 💻 To textual ↔️ 📱 To iconic: 絵文字（既定）と短い言葉を、同じページで切り替え（覚えておく）
render();
window.IronmateSlideStudio = {
  get deck() {
    return C.clone(deck);
  },
  get active() {
    return active;
  },
  get selected() {
    return selected;
  },
  get level() {
    return level;
  },
  // 🧰 what a toolbar press runs, awaitable from Node or a host: act("undo"), act("emoji", "🌱"), act("image", file) (a File or Blob)
  act: (name, value) => press(name, value),
};
})();"""
