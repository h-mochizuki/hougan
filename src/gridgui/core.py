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

import json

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
