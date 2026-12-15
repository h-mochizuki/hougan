"""エディタの編集の決まりごと（tkinter 不要）

画面の部品（方眼・右の欄・メニュー）から切り離した、レイアウトの編集のための計算と検査。
"""

import json
import re

from hougan import core

UNDO_LIMIT = 100  # 元に戻せる回数
ZOOMS = (0.5, 0.75, 1.0, 1.25, 1.5, 1.75, 2.0, 2.5, 3.0)  # 表示の倍率の段階（Ctrl++ / Ctrl+-）
MAX_CELLS = 200  # パネルの縦横のマス数の上限
ID_PATTERN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


# ---------------------------------------------------------------- 元に戻す・やり直す
class History:
    """元に戻す・やり直すの履歴。レイアウトは JSON の文字列で取っておく"""

    def __init__(self):
        self.undo_stack = []
        self.redo_stack = []

    def push(self, before):
        """変更の直前の状態（doc か、json.dumps した文字列）を積む。やり直しの履歴は消える"""
        self.undo_stack.append(before if isinstance(before, str) else json.dumps(before))
        del self.undo_stack[:-UNDO_LIMIT]
        self.redo_stack.clear()

    def undo(self, current):
        """1 つ前の doc を返す（current はやり直し用に取っておく）。戻せなければ None"""
        return self._move(self.undo_stack, self.redo_stack, current)

    def redo(self, current):
        """やり直した doc を返す。やり直せなければ None"""
        return self._move(self.redo_stack, self.undo_stack, current)

    def clear(self):
        self.undo_stack.clear()
        self.redo_stack.clear()

    @staticmethod
    def _move(src, dst, current):
        if not src:
            return None
        dst.append(json.dumps(current))
        return json.loads(src.pop())


# ---------------------------------------------------------------- 編集中のパネル
def resolve(doc, stack):
    """編集中の階層 stack（[(部品id, タブ番号0始まり), ...]）をたどり、
    (いま編集中のパネル, 有効な stack, パンくずの文字のリスト) を返す。
    消えた部品やタブ番号の範囲外は、そこで打ち切る・範囲に収める"""
    p = doc["panel"]
    valid, crumbs = [], ["画面"]
    for wid, idx in stack:
        wd = find(p, wid)
        if wd is None or wd["type"] not in ("panel", "tabs"):
            break
        if wd["type"] == "panel":
            p = wd["panel"]
        else:
            idx = max(0, min(idx, len(wd["tabs"]) - 1))
            p = wd["tabs"][idx]["panel"]
        valid.append((wid, idx))
        crumbs.append(f"{wid}[タブ{idx + 1}]" if wd["type"] == "tabs" else wid)
    return p, valid, crumbs


def find(panel, wid):
    """パネル直下の、id が wid の部品（無ければ None）"""
    return next((w for w in panel["widgets"] if w["id"] == wid), None)


def hit(panel, cx, cy):
    """マス (cx, cy) にある部品（重なっていれば後から置いたもの。無ければ None）"""
    for wd in reversed(panel["widgets"]):
        if wd["x"] <= cx < wd["x"] + wd["w"] and wd["y"] <= cy < wd["y"] + wd["h"]:
            return wd
    return None


# ---------------------------------------------------------------- ドラッグ中の枠
def ghost(panel, drag, cx, cy, tool=None):
    """ドラッグ中に方眼に描く枠 (x, y, w, h, 置けるか)。対象の部品が消えていれば None。
    drag: {"mode": "new", "x0", "y0"}（tool の部品を置く）/ {"mode": "move", "id", "ox", "oy"} /
    {"mode": "resize", "id"}"""
    ign = None
    if drag["mode"] == "new":
        mw, mh = core.min_size(tool)
        w = max(abs(cx - drag["x0"]) + 1, mw)
        h = max(abs(cy - drag["y0"]) + 1, mh)
        x = max(0, min(min(drag["x0"], cx), panel["cols"] - w))
        y = max(0, min(min(drag["y0"], cy), panel["rows"] - h))
    else:
        ign = find(panel, drag["id"])
        if ign is None:
            return None
        if drag["mode"] == "move":
            w, h = ign["w"], ign["h"]
            x = max(0, min(cx - drag["ox"], panel["cols"] - w))
            y = max(0, min(cy - drag["oy"], panel["rows"] - h))
        else:  # resize
            mw, mh = core.min_size(ign["type"])
            x, y = ign["x"], ign["y"]
            w = max(mw, cx - x + 1)
            h = max(mh, cy - y + 1)
    return x, y, w, h, core.can_place(panel, x, y, w, h, ign)


# ---------------------------------------------------------------- 伸びる列・行
def grow_mark(panel, wd):
    """ウィンドウを広げたときに伸びる部品の印（↔ 横 / ↕ 縦 / ⤡ 両方 / 伸びなければ ""）"""
    wide = any(wd["x"] <= i < wd["x"] + wd["w"] for i in core.grow_list(panel, "cols"))
    tall = wd["type"] in core.GROW_TALL and any(
        wd["y"] <= j < wd["y"] + wd["h"] for j in core.grow_list(panel, "rows")
    )
    return {(True, False): "↔", (False, True): "↕", (True, True): "⤡"}.get((wide, tall), "")


def grow_message(axis, i, on):
    """伸びる列・行を切り替えたときに下の欄に出す文"""
    name, side = (f"列 {i}", "右") if axis == "cols" else (f"行 {i}", "下")
    if on:
        return (
            f"{name} を伸ばす設定にしました（またぐ部品は伸び、{side}側の部品は{side}へ動きます）"
        )
    return f"{name} は伸びない設定に戻しました"


# ---------------------------------------------------------------- 入力の検査
# どれも、問題があればその文を、無ければ None を返す
def props_problem(doc, panel, wd, new_id, x, y, w, h):
    """選択中の部品 wd を、id・位置・大きさを変えてよいか。よければ None"""
    if not ID_PATTERN.fullmatch(new_id):
        return "id は英数字と _ だけ（先頭は英字か _）にしてください"
    used = {q["id"] for q in core.all_widgets(doc["panel"]) if q is not wd}
    if new_id in used:
        return "その id は他の部品が使っています"
    mw, mh = core.min_size(wd["type"])
    if w < mw or h < mh:
        return f"この部品の最小サイズは {mw}×{mh} マスです"
    if not core.can_place(panel, x, y, w, h, wd):
        return "範囲外か、他の部品と重なっています"
    return None


def size_problem(panel, cols, rows):
    """パネルを cols×rows マスにしてよいか。よければ None"""
    need_c = max((w["x"] + w["w"] for w in panel["widgets"]), default=1)
    need_r = max((w["y"] + w["h"] for w in panel["widgets"]), default=1)
    if cols < max(1, need_c) or rows < max(1, need_r):
        return f"中の部品が入らなくなります（最低 {need_c}×{need_r} マス必要）"
    if cols > MAX_CELLS or rows > MAX_CELLS:
        return f"大きすぎます（{MAX_CELLS}マスまで）"
    return None


def grow_problem(gx, gy, cols, rows):
    """伸びる列 gx・行 gy が cols×rows のパネルに収まっているか。よければ None"""
    if any(not 0 <= i < cols for i in gx) or any(not 0 <= j < rows for j in gy):
        return f"伸びる列は 0〜{cols - 1}、伸びる行は 0〜{rows - 1} の番号で入力してください"
    return None


def stub_problem(wd):
    """部品 wd に動作のひな形を書けるか。書けるなら None"""
    if wd["type"] in core.EVENTS:
        return None
    names = "・".join(core.WIDGET_TYPES[t][0] for t in core.EVENTS)
    return (
        f"{core.WIDGET_TYPES[wd['type']][0]}は操作で呼ばれる動作がありません。\n"
        f"動作を書けるのは {names} です。"
    )


def tab_index(text, count):
    """右の欄のタブ番号（1 始まりの文字）を、0 始まりで count 個の範囲に収めた番号にする"""
    try:
        i = int(text) - 1
    except ValueError:
        i = 0
    return max(0, min(i, count - 1))


# ---------------------------------------------------------------- 表示の倍率
def next_zoom(factor, d):
    """今の倍率 factor から、1 段階上げた（d=1）／下げた（d=-1）倍率"""
    if d > 0:
        return next((z for z in ZOOMS if z > factor + 1e-9), ZOOMS[-1])
    return next((z for z in reversed(ZOOMS) if z < factor - 1e-9), ZOOMS[0])


def font_size(base, factor, auto):
    """方眼の文字の大きさ。base は既定のフォントの大きさ（負ならピクセル指定）。
    ポイント指定の文字は Tk が DPI に合わせて拡大済みなので、自動の倍率 auto との比だけかける"""
    size = round(base * factor) if base < 0 else round(base * factor / auto)
    return size or base


# ---------------------------------------------------------------- 複数選択・まとめて動かす
def in_band(panel, x0, y0, x1, y1):
    """マス (x0, y0) から (x1, y1) までの範囲（向きは問わない）にかかる部品の id（置いた順）"""
    left, right = sorted((x0, x1))
    top, bottom = sorted((y0, y1))
    return [
        wd["id"]
        for wd in panel["widgets"]
        if wd["x"] <= right
        and left < wd["x"] + wd["w"]
        and wd["y"] <= bottom
        and top < wd["y"] + wd["h"]
    ]


def move_group(panel, ids, dx, dy):
    """ids の部品をまとめて (dx, dy) マス動かす計算。パネルからはみ出す分は動きを縮める。
    (各部品の新しい (x, y, w, h) のリスト, 実際に動かす (dx, dy), 置けるか) を返す。
    置けるかは、ほかの部品（ids に無いもの）と重ならないか"""
    group = [wd for wd in panel["widgets"] if wd["id"] in ids]
    if not group:
        return [], (0, 0), False
    dx = max(
        -min(w["x"] for w in group), min(dx, panel["cols"] - max(w["x"] + w["w"] for w in group))
    )
    dy = max(
        -min(w["y"] for w in group), min(dy, panel["rows"] - max(w["y"] + w["h"] for w in group))
    )
    others = {"cols": panel["cols"], "rows": panel["rows"]}
    others["widgets"] = [wd for wd in panel["widgets"] if wd["id"] not in ids]
    rects = [(w["x"] + dx, w["y"] + dy, w["w"], w["h"]) for w in group]
    ok = all(core.can_place(others, *r) for r in rects)
    return rects, (dx, dy), ok


# ---------------------------------------------------------------- コピーと貼り付け
def copy_widgets(panel, ids):
    """ids の部品（中のパネルやタブの部品も含む）を、貼り付け用の文字列にする"""
    return json.dumps([wd for wd in panel["widgets"] if wd["id"] in ids])


def paste_widgets(doc, panel, clip):
    """copy_widgets の文字列 clip の部品を panel に貼り付け、貼った部品のリストを返す。
    元と同じ位置が空いていればそこに、空いていなければ並びを保ったまま空いている所に置く。
    id は、doc の中でほかの部品が使っていなければそのまま（切り取って貼り付けたとき）、
    使っていれば付け直す（コピーして貼り付けたとき。greet → greet2）。
    置く場所が無ければ None を返し、何も変えない"""
    group = json.loads(clip)
    if not group:
        return []
    left = min(w["x"] for w in group)
    top = min(w["y"] for w in group)
    width = max(w["x"] + w["w"] for w in group) - left
    height = max(w["y"] + w["h"] for w in group) - top
    # 元の位置 → 元の右 → 元の下 → 左上から順に、まとめて置ける所を探す
    cands = [(left, top), (left + width, top), (left, top + height)]
    cands += [(x, y) for y in range(panel["rows"]) for x in range(panel["cols"])]
    for x, y in cands:
        rects = [(w["x"] - left + x, w["y"] - top + y, w["w"], w["h"]) for w in group]
        if all(core.can_place(panel, *r) for r in rects):
            break
    else:
        return None
    used = {w["id"] for w in core.all_widgets(doc["panel"])}
    for wd, (rx, ry, _, _) in zip(group, rects, strict=True):
        wd["x"], wd["y"] = rx, ry
        for w in [wd, *(c for sub in core.child_panels(wd) for c in core.all_widgets(sub))]:
            if w["id"] in used:
                w["id"] = core.copy_id(used, w["id"])
            used.add(w["id"])
        panel["widgets"].append(wd)
    return group
