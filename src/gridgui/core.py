"""方眼GUI: レイアウトのデータ構造と共通処理（tkinter 不要）

レイアウト(JSON)の形:
  {"title": "...", "cell": 32,
   "panel": {"cols": 24, "rows": 14, "widgets": [部品, ...]}}
部品:
  {"id": "name", "type": "entry", "text": "", "x": 2, "y": 0, "w": 5, "h": 1}
  type が "panel" の部品は "panel": {...} を持つ（中身は別パネル）
  type が "tabs" の部品は "tabs": [{"title": "...", "panel": {...}}, ...] を持つ
x, y, w, h はすべて「マス」単位。
"""

import copy
import json
import os
import re

# type: (表示名, 最小の横マス, 最小の縦マス, 初期の文字)
WIDGET_TYPES = {
    "label": ("ラベル", 1, 1, "ラベル"),
    "button": ("ボタン", 2, 1, "ボタン"),
    "entry": ("入力欄", 3, 1, ""),
    "display": ("表示欄", 3, 1, ""),
    "checkbox": ("チェック", 2, 1, "チェック"),
    "combobox": ("選択肢", 3, 1, "A,B,C"),
    "listbox": ("リスト", 3, 3, "A,B,C"),
    "text": ("複数行入力", 4, 3, ""),
    "progress": ("進捗バー", 3, 1, ""),
    "panel": ("パネル", 3, 3, ""),
    "tabs": ("タブ", 4, 4, "タブ1,タブ2"),
}
ORDER = list(WIDGET_TYPES)


def min_size(t):
    return WIDGET_TYPES[t][1], WIDGET_TYPES[t][2]


def split_items(text):
    return [s.strip() for s in text.split(",") if s.strip()]


def new_panel(cols, rows):
    return {"cols": cols, "rows": rows, "widgets": []}


def new_doc(title="新しい画面", cols=24, rows=14, cell=32):
    return {"title": title, "cell": cell, "panel": new_panel(cols, rows)}


def child_panels(wd):
    if wd["type"] == "panel":
        return [wd["panel"]]
    if wd["type"] == "tabs":
        return [t["panel"] for t in wd["tabs"]]
    return []


def iter_panels(panel):
    yield panel
    for wd in panel["widgets"]:
        for sub in child_panels(wd):
            yield from iter_panels(sub)


def all_widgets(panel):
    for p in iter_panels(panel):
        yield from p["widgets"]


def unique_id(doc, t):
    used = {w["id"] for w in all_widgets(doc["panel"])}
    n = 1
    while f"{t}{n}" in used:
        n += 1
    return f"{t}{n}"


def fix_children(wd):
    """panel / tabs 部品の中身(子パネル)を、文字や大きさに合わせて整える"""
    t = wd["type"]
    if t == "panel":
        if "panel" not in wd:
            wd["panel"] = new_panel(wd["w"], wd["h"])
    elif t == "tabs":
        old = wd.get("tabs", [])
        if not wd.get("text", "").strip() and old:
            wd["text"] = ",".join(x["title"] for x in old)
        titles = split_items(wd.get("text", "")) or ["タブ1"]
        tabs = []
        for i, title in enumerate(titles):
            if i < len(old):
                tabs.append({"title": title, "panel": old[i]["panel"]})
            else:
                tabs.append({"title": title, "panel": new_panel(wd["w"], max(1, wd["h"] - 1))})
        wd["tabs"] = tabs


def make_widget(doc, t, x, y, w, h):
    _, mw, mh, default = WIDGET_TYPES[t]
    wd = {
        "id": unique_id(doc, t),
        "type": t,
        "text": default,
        "x": x,
        "y": y,
        "w": max(w, mw),
        "h": max(h, mh),
    }
    fix_children(wd)
    return wd


def fits(panel, x, y, w, h):
    return x >= 0 and y >= 0 and x + w <= panel["cols"] and y + h <= panel["rows"]


def overlaps(panel, x, y, w, h, ignore=None):
    for o in panel["widgets"]:
        if o is ignore:
            continue
        if x < o["x"] + o["w"] and o["x"] < x + w and y < o["y"] + o["h"] and o["y"] < y + h:
            return True
    return False


def can_place(panel, x, y, w, h, ignore=None):
    return fits(panel, x, y, w, h) and not overlaps(panel, x, y, w, h, ignore)


def validate(doc):
    """問題点を文章のリストで返す（空なら問題なし）"""
    errs, seen = [], set()
    for p in iter_panels(doc["panel"]):
        for wd in p["widgets"]:
            wid = wd["id"]
            if wid in seen:
                errs.append(f"id '{wid}' が重複しています")
            seen.add(wid)
            mw, mh = min_size(wd["type"])
            if wd["w"] < mw or wd["h"] < mh:
                errs.append(f"'{wid}' が最小サイズ {mw}x{mh} より小さいです")
            if not fits(p, wd["x"], wd["y"], wd["w"], wd["h"]):
                errs.append(f"'{wid}' がパネルの外に出ています")
            elif overlaps(p, wd["x"], wd["y"], wd["w"], wd["h"], wd):
                errs.append(f"'{wid}' が他の部品と重なっています")
    return errs


def _fix_all(panel):
    for wd in panel["widgets"]:
        wd.setdefault("text", "")
        fix_children(wd)
        for sub in child_panels(wd):
            _fix_all(sub)


def load(path):
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    doc.setdefault("title", "無題")
    doc.setdefault("cell", 32)
    _fix_all(doc["panel"])
    return doc


def save(path, doc):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)


# ---------------------------------------------------------------- handlers のひな形
# 操作したときに on_<id>(ui) が呼ばれる部品と、呼ばれるタイミング（runner の make_widget と対応）
EVENTS = {
    "button": "押されたとき",
    "entry": "Enter キーが押されたとき",
    "checkbox": "チェックが切り替わったとき",
    "combobox": "項目が選ばれたとき",
    "listbox": "項目が選ばれたとき",
}


def handlers_path(layout_path):
    """レイアウト（xxx.json）に対応する handlers ファイルのパス。
    同じフォルダの xxx_handlers.py、無ければ handlers.py。どちらも無ければ xxx_handlers.py。"""
    folder = os.path.dirname(os.path.abspath(layout_path))
    stem = os.path.splitext(os.path.basename(layout_path))[0]
    own = os.path.join(folder, stem + "_handlers.py")
    shared = os.path.join(folder, "handlers.py")
    if not os.path.exists(own) and os.path.exists(shared):
        return shared
    return own


def handler_stub(wd):
    """部品 wd 用の on_<id>(ui) のひな形（関数1つ分の文字列）"""
    wid, t = wd["id"], wd["type"]
    name = WIDGET_TYPES[t][0]
    text = wd.get("text", "")
    shown = f"「{text}」" if text and t in ("button", "checkbox") else ""
    body = {
        "button": "    pass",
        "checkbox": f'    checked = ui.get("{wid}")  # True / False\n    pass',
    }.get(t, f'    value = ui.get("{wid}")  # 入力・選択された値\n    pass')
    return f"def on_{wid}(ui):\n    # {name}{shown}: {EVENTS[t]}に呼ばれる\n{body}\n"


def add_handler_stubs(path, widgets):
    """handlers ファイル path に、まだ無い on_<id>(ui) のひな形を書き足す（無ければ作る）。
    操作で呼ばれない部品は対象外。(追加した関数名のリスト, 既にあった関数名のリスト) を返す。"""
    exists = os.path.exists(path)
    if exists:
        with open(path, encoding="utf-8") as f:
            src = f.read()
    else:
        stem = os.path.basename(path).removesuffix(".py").removesuffix("_handlers")
        src = (
            f'"""{stem}.json 用の動作。on_<部品id>(ui) が、その部品の操作で呼ばれる。\n'
            "ui.get(id) で値を読み、ui.set(id, 値) で書く。\n"
            '詳しくは docs/handlers.md を参照。"""\n'
        )
    defined = set(re.findall(r"^def (on_\w+)\s*\(", src, re.MULTILINE))
    added, already = [], []
    for wd in widgets:
        if wd["type"] not in EVENTS:
            continue
        fname = "on_" + wd["id"]
        if fname in defined:
            already.append(fname)
            continue
        src = src.rstrip("\n") + "\n\n\n" + handler_stub(wd)
        defined.add(fname)
        added.append(fname)
    if added:
        with open(path, "w", encoding="utf-8") as f:
            f.write(src)
    return added, already


# ---------------------------------------------------------------- 部品の複製
def copy_id(used, wid):
    """wid をもとにした、used に無い新しい id（greet → greet2、sb1 → sb2 …）"""
    base = wid.rstrip("0123456789") or wid
    n = 2
    while f"{base}{n}" in used:
        n += 1
    return f"{base}{n}"


def find_place(panel, w, h, near=None):
    """panel 内で w×h の部品を置ける場所 (x, y)。near=(x, y, w, h) があれば、その右・下を優先。
    置ける場所が無ければ None"""
    cands = []
    if near:
        nx, ny, nw, nh = near
        cands += [(nx + nw, ny), (nx, ny + nh)]
    cands += [(x, y) for y in range(panel["rows"]) for x in range(panel["cols"])]
    for x, y in cands:
        if can_place(panel, x, y, w, h):
            return x, y
    return None


def duplicate_widget(doc, panel, wd):
    """panel 内の部品 wd を複製して空いている場所に置き、複製を返す。
    panel / tabs の中の部品も一緒に複製し、id はすべて付け直す。
    置く場所が無ければ None を返し、何も変えない。"""
    pos = find_place(panel, wd["w"], wd["h"], near=(wd["x"], wd["y"], wd["w"], wd["h"]))
    if pos is None:
        return None
    new = copy.deepcopy(wd)
    used = {w["id"] for w in all_widgets(doc["panel"])}
    for w in [new, *(c for sub in child_panels(new) for c in all_widgets(sub))]:
        w["id"] = copy_id(used, w["id"])
        used.add(w["id"])
    new["x"], new["y"] = pos
    panel["widgets"].append(new)
    return new


# ---------------------------------------------------------------- id の変更を handlers に反映
# 部品の id を書く ui のメソッド（ui.get("id") など）
ID_METHODS = ("get", "set", "set_items", "items_of", "values")


def rename_id_in_source(src, old, new):
    """handlers のソース src の中で、部品の id old を new に書き換える。
    書き換えるのは関数名 on_<old>（呼び出し・参照も含む）と、ui.get("old") のような
    ui のメソッドの最初の引数の id だけ（ほかの文字列や辞書のキーには触れない）。
    (新しいソース, 関数名を書き換えた数, ui の呼び出しを書き換えた数) を返す。"""
    func = re.compile(rf"\bon_{re.escape(old)}\b")
    src, n_func = func.subn(f"on_{new}", src)
    call = re.compile(rf"(\bui\.(?:{'|'.join(ID_METHODS)})\(\s*)([\"']){re.escape(old)}\2")
    src, n_call = call.subn(lambda m: f"{m.group(1)}{m.group(2)}{new}{m.group(2)}", src)
    return src, n_func, n_call


def defines_handler(src, wid):
    """src に def on_<wid>( があるか"""
    return re.search(rf"^def on_{re.escape(wid)}\s*\(", src, re.MULTILINE) is not None
