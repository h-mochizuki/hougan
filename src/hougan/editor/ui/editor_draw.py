"""hougan で作り直しているエディタの、真ん中の方眼を描く（hougan のキャンバスに描く）。

描く大きさは、実行したときの 1 マス（レイアウトの 1 マス × ui.scale）。
表示の拡大・縮小は、キャンバスの倍率（cv.set_zoom）で変える。
"""

import os
import sys

from hougan import core, widget_types
from hougan.editor import model
from hougan.editor.grid import (
    BAND,
    COLORS,
    GROW_BOTH_BG,
    GROW_COL_BG,
    GROW_ROW_BG,
    HANDLE,
    LINE,
    SELECTED,
    SHOW_TEXT,
    TAB_NUMBER,
    shade,
)
from hougan.widget_types import COLOR


def cell_px(ui, doc):
    """方眼の 1 マスの大きさ（キャンバスに描くときの px。倍率 1 のとき）"""
    return core.scaled_cell(doc["cell"], ui.scale)


def draw(ui, cv, state):
    """いま編集中のパネルの方眼・伸びる列と行・部品を描き直す"""
    panel, s = state.panel(), cell_px(ui, state.doc)
    selected = set(state.selection)
    cv.clear()
    W, H = panel["cols"] * s, panel["rows"] * s
    cv.rect(0, 0, W, H, color="#333", fill="white")
    gx, gy = core.grow_list(panel, "cols"), core.grow_list(panel, "rows")
    for i in gx:
        cv.rect(i * s, 0, (i + 1) * s, H, color="", fill=GROW_COL_BG)
    for j in gy:
        cv.rect(0, j * s, W, (j + 1) * s, color="", fill=GROW_ROW_BG)
    for i in gx:
        for j in gy:
            cv.rect(i * s, j * s, (i + 1) * s, (j + 1) * s, color="", fill=GROW_BOTH_BG)
    for i in range(1, panel["cols"]):
        cv.line(i * s, 0, i * s, H, color=LINE, width=1)
    for j in range(1, panel["rows"]):
        cv.line(0, j * s, W, j * s, color=LINE, width=1)
    numbers = state.tab_numbers()
    # 層の順に描く: 下に描く部品（帳票の枠など）・ふつうの部品・上に描く部品（帳票の画像など）
    for wd in sorted(panel["widgets"], key=lambda wd: core.layer(wd["type"])):
        sel = wd["id"] in selected
        _draw_widget(
            cv, s, panel, wd, sel, sel and len(selected) == 1, _inner_of(state, wd), state.doc,
            state.path,
        )  # fmt: skip
        if numbers and wd["id"] in numbers:
            _draw_number(cv, s, wd, numbers[wd["id"]])
    cv.set_scroll_area(W + 2, H + 2)


def _inner_of(state, wd):
    """部品 wd の中に灰色で描く方眼（パネル・タブの中、埋め込んだファイル）。無ければ None。
    タブは 1 枚目。そのタブだけを選んでいるときは、右の欄のタブ番号のもの"""
    if core.is_part(wd):
        part = load_part(state.part_file(wd)) if state.part_file(wd) else None
        return part["panel"] if part else None
    if wd["type"] == "panel":
        return wd.get("panel")
    if wd["type"] == "tabs" and wd.get("tabs"):
        i = state.tab if state.selection == [wd["id"]] else 0
        return wd["tabs"][i if 0 <= i < len(wd["tabs"]) else 0]["panel"]
    return None


def _look_colors(wd):
    """方眼に描く部品の (地の色, 文字の色)。部品に書いた背景色・文字色があれば、それで描く"""
    bg, fg = wd.get("bg"), wd.get("fg")
    ok = COLOR.fullmatch
    color = bg if isinstance(bg, str) and ok(bg) else COLORS[wd["type"]]
    return color, fg if isinstance(fg, str) and ok(fg) else "#222"


class DrawInfo:
    """部品の種類の宣言の draw の関数に渡すもの（エディタの方眼に、部品を 1 つ描くときの情報）。
    cv: 方眼のキャンバス（hougan のキャンバスの部品と同じ。rect・line・text などで描く。
        表示の拡大・縮小は cv が合わせるので、倍率 1 の px で描けばよい）
    wd: レイアウトの部品。x0, y0, x1, y1: 部品が占めるマスの四角（px）。cell: 1 マスの px。
    selected: 選んでいるか。prop(名前): 設定の項目の値（"props" に無ければ宣言の既定の値）。
    doc: 編集しているレイアウト（画面全体のアプリの値 doc["app"] を読むときに。無ければ None）。
    path: 編集しているレイアウトのファイル（相対パスの画像などを探すときに。
    まだ保存していなければ None）"""

    def __init__(self, cv, wd, x0, y0, x1, y1, cell, selected, doc=None, path=None):
        self.cv, self.wd, self.cell, self.selected, self.doc = cv, wd, cell, selected, doc
        self.path = path
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1

    def prop(self, name):
        return widget_types.prop_value(self.wd, name)


APP_OUTLINE = "#b0b0b0"  # 描く関数のある部品の、占めるマスの薄い枠
_failed = set()  # 描く関数がエラーになった種類（知らせるのは 1 度だけ）


def _drawer(type_name):
    """部品の種類の描く関数（宣言に無い・読めなければ None）"""
    try:
        return widget_types.func(type_name, "draw")
    except Exception as e:  # noqa: BLE001  読めなければ、色の付いた箱で描く
        _warn_once(type_name, e)
        return None


def _warn_once(type_name, e):
    if type_name not in _failed:
        _failed.add(type_name)
        print(f"警告: {type_name} の draw で描けません（箱で描きます）: {e!r}", file=sys.stderr)


def _draw_by_app(cv, s, wd, sel, fn, rect, doc, path=None):
    """描く関数 fn で部品を描く。占めるマスの薄い枠は下に（帳票の枠の線を、点線に見せない）、
    選んでいれば太枠と [id] を上に描く。fn がエラーになれば False（色の付いた箱で描き直す）"""
    x0, y0, x1, y1 = rect
    tag = ["widget", wd["id"]]
    if not sel:
        cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, color=APP_OUTLINE, dash=True, tag=tag)
    try:
        fn(DrawInfo(cv, wd, x0, y0, x1, y1, s, sel, doc, path))
    except Exception as e:  # noqa: BLE001  アプリの関数のエラーで、方眼を描けなくしない
        _warn_once(wd["type"], e)
        return False
    if sel:
        cv.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, color=SELECTED, width=3, tag=tag)
        cv.text(x0 + 5, y0 + 3, f"[{wd['id']}]", color=SELECTED)
    return True


def _draw_widget(cv, s, panel, wd, sel, handle, inner=None, doc=None, path=None):
    x0, y0 = wd["x"] * s, wd["y"] * s
    x1, y1 = x0 + wd["w"] * s, y0 + wd["h"] * s
    fn = _drawer(wd["type"])
    if fn is not None and _draw_by_app(cv, s, wd, sel, fn, (x0, y0, x1, y1), doc, path):
        _draw_marks(cv, panel, wd, handle, x1, y1)
        return
    color, ink = _look_colors(wd)
    cv.rect(
        x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill=color,
        color=SELECTED if sel else "#555", width=3 if sel else 1, tag=["widget", wd["id"]],
    )  # fmt: skip
    # 部品の上にも方眼を薄く描く（部品の色を少し暗くした線。枠には重ねない）
    line, edge = shade(color), 3 if sel else 1
    for i in range(1, wd["w"]):
        x = x0 + i * s
        cv.line(x, y0 + edge, x, y1 - edge, color=line, width=1, tag="cell_line")
    for j in range(1, wd["h"]):
        y = y0 + j * s
        cv.line(x0 + edge, y, x1 - edge, y, color=line, width=1, tag="cell_line")
    text = wd.get("text", "")
    shown = text if wd["type"] in SHOW_TEXT and text else core.WIDGET_TYPES[wd["type"]][0]
    label = f"{shown}\n[{wd['id']}]"
    if core.is_part(wd):  # 別のファイルを埋め込むパネル: ファイル名も出す
        label += f"\n→ {wd['file']}"
    if wd["type"] == "custom" and wd.get("use"):  # 中身を作る関数を書いた自由枠: その名前も出す
        label += f"\n{wd['use']}"
    if wd["type"] == "tabs" and inner is not None:  # どのタブの中身を描いているか
        titles = [t["title"] for t in wd.get("tabs", [])]
        n = next((i for i, t in enumerate(wd["tabs"]) if t["panel"] is inner), 0)
        label += f"\n▸ {titles[n]}（{n + 1}/{len(titles)}）"
    if inner is not None and inner.get("widgets"):  # パネル・タブの中身を、灰色で描く
        # 見出しのあるパネルとタブ（つまみの列）は、縦に 1 マス下から
        heading = wd["type"] == "tabs" or bool(text.strip())
        _draw_preview(cv, s, inner, x0, y0 + (s if heading else 0), x1, y1)
        t = cv.text(x0 + 5, y0 + 3, label, color=ink, width=max(10, x1 - x0 - 10))
        bx0, by0, bx1, by1 = cv.bbox(t)  # 中身に重なっても読めるように、文字の後ろを塗る
        cv.rect(bx0 - 2, by0 - 1, bx1 + 2, by1 + 1, color="", fill=color, tag="part_label")
        cv.to_front(t)
        label = None
    if label is not None:
        cv.text(x0 + 5, y0 + 3, label, color=ink, width=max(10, x1 - x0 - 10))
    _draw_marks(cv, panel, wd, handle, x1, y1)


def _draw_marks(cv, panel, wd, handle, x1, y1):
    """伸びる印（↔ など）と、大きさを変える■"""
    mark = model.grow_mark(panel, wd)
    if mark:
        cv.text(x1 - HANDLE - 3, y1 - 2, mark, color="#1a5fb4", anchor="se")
    if handle:
        cv.rect(x1 - HANDLE, y1 - HANDLE, x1, y1, color="", fill=SELECTED, tag="handle")


PREVIEW_FILL, PREVIEW_LINE, PREVIEW_TEXT = "#eeeeee", "#9a9a9a", "#777"
_parts = {}  # 埋め込むファイルの path → (更新日時, レイアウト)。描くたびに読み直さない


def load_part(path):
    """埋め込むファイル path のレイアウト（読めなければ None）。変わっていなければ前に読んだもの"""
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        return None
    hit = _parts.get(path)
    if hit and hit[0] == mtime:
        return hit[1]
    try:
        doc = core.load(path)
    except Exception:  # noqa: BLE001  読めないことは、保存・問題を調べるときに知らせる
        doc = None
    _parts[path] = (mtime, doc)
    return doc


def _draw_preview(cv, s, inner, left, top, right, bottom):
    """パネル・タブの中の方眼 inner の部品を、部品の中（left, top から。right, bottom で切る）に
    灰色で描く（見るだけ。選んだり動かしたりはできない。中に入るとそこで直せる）"""
    for q in inner["widgets"]:
        x0, y0 = left + q["x"] * s, top + q["y"] * s
        x1, y1 = min(right, x0 + q["w"] * s), min(bottom, y0 + q["h"] * s)
        if x0 + 4 >= x1 or y0 + 4 >= y1:
            continue  # パネルの外（スクロールしないと見えない所）
        cv.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, color=PREVIEW_LINE, fill=PREVIEW_FILL,
                tag="part_preview")  # fmt: skip
        text = q.get("text", "")
        shown = text if q["type"] in SHOW_TEXT and text else core.WIDGET_TYPES[q["type"]][0]
        cv.text(x0 + 5, y0 + 4, shown, color=PREVIEW_TEXT, width=max(10, x1 - x0 - 10),
                tag="part_preview")  # fmt: skip


def _draw_number(cv, s, wd, n):
    """部品の右上に、Tab キーで移る順番を描く（紫の地に白い数字）"""
    x1, y0 = (wd["x"] + wd["w"]) * s - 3, wd["y"] * s + 3
    t = cv.text(x1 - 4, y0 + 1, str(n), color="white", anchor="ne", tag="tab_number")
    bx0, by0, bx1, by1 = cv.bbox(t)
    cv.rect(bx0 - 4, by0 - 1, bx1 + 4, by1 + 1, color="", fill=TAB_NUMBER, tag="tab_number")
    cv.to_front(t)


def draw_ghosts(ui, cv, state):
    """ドラッグ中の枠（置ける所は緑、置けない所は赤の破線）と、範囲で選んでいる枠を描き直す"""
    s = cell_px(ui, state.doc)
    cv.delete("ghost")
    for x, y, w, h, ok in state.ghosts:
        _dashed_box(
            cv, x * s, y * s, (x + w) * s, (y + h) * s, "#1a7" if ok else SELECTED, 3, (4, 3)
        )
    band = state.band()
    if band:
        x0, y0, x1, y1 = band
        left, right = sorted((x0, x1))
        top, bottom = sorted((y0, y1))
        _dashed_box(cv, left * s, top * s, (right + 1) * s, (bottom + 1) * s, BAND, 2, (2, 2))


def _dashed_box(cv, x0, y0, x1, y1, color, width, dash):
    """破線の四角の枠。cv.rect でなく、四隅をつなぐ線で描く
    （Linux の Tk は、太さ 2 以上の四角の枠を破線にせず、実線で描くため）"""
    corners = (x0, y0, x1, y0, x1, y1, x0, y1, x0, y0)
    cv.line(*corners, color=color, width=width, dash=dash, tag="ghost")


def on_handle(ui, cv, state):
    """マウスの位置 cv.mouse が、1 つだけ選んでいる部品の右下のつまみの上か"""
    wd = state.widget()
    if wd is None:
        return False
    s = cell_px(ui, state.doc)
    x, y = cv.mouse
    hx, hy = (wd["x"] + wd["w"]) * s, (wd["y"] + wd["h"]) * s
    return hx - HANDLE <= x <= hx and hy - HANDLE <= y <= hy


def cell_at(ui, cv, doc):
    """マウスの位置 cv.mouse のマス (列, 行)"""
    s = cell_px(ui, doc)
    x, y = cv.mouse
    return int(x // s), int(y // s)
