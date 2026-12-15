"""入力チェック。

レイアウトの部品に "check" を書く（エディタでは、部品を選んで「入力チェック...」）:
    {"id": "age", "type": "entry", ...,
     "check": {"required": true, "kind": "int", "min": 0, "max": 120}}

画面では、欄から離れたときに確かめ、合わなければ枠を赤くする（一度確かめた欄は、直すとその場で戻る）。
handlers からは ui.check() でまとめて確かめる。
"""

import math
import re
import tkinter as tk
import unicodedata
from tkinter import ttk

# 種類: 名前 → 画面に出す名前
KINDS = {"int": "整数", "number": "数", "alnum": "英数字", "email": "メールアドレス"}

# 部品ごとに使える決まり
RULES_FOR = {
    "entry": ("required", "kind", "min", "max", "min_len", "max_len", "pattern", "name", "message"),
    "text": ("required", "min_len", "max_len", "pattern", "name", "message"),
    "combobox": ("required", "name", "message"),
    "spinbox": ("required", "name", "message"),
}
RULE_NAMES = {
    "required": "必須",
    "kind": "種類",
    "min": "最小値",
    "max": "最大値",
    "min_len": "最小の文字数",
    "max_len": "最大の文字数",
    "pattern": "形式",
    "name": "名前",
    "message": "エラーの文",
}

BAD_COLOR = "#d33"  # 合わない欄の枠の色
BAD_FIELD = "#ffe4e4"  # 合わない選択肢の背景の色
BAD_STYLE = "HouganInvalid.TCombobox"
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def _is_number(v):
    return isinstance(v, int | float) and not isinstance(v, bool) and math.isfinite(v)


def rule_problems(wd):
    """部品 wd の check の書き方の問題を、文章のリストで返す"""
    rules = wd.get("check")
    if rules is None:
        return []
    wid, t = wd.get("id", "?"), wd.get("type")
    if t not in RULES_FOR:
        return [
            f"'{wid}' には入力チェックを付けられません（入力欄・複数行入力・選択肢・数値入力だけ）"
        ]
    if not isinstance(rules, dict):
        return [f"'{wid}' の check は、決まりの辞書で書いてください"]
    problems = []
    for key in rules:
        if key not in RULES_FOR[t]:
            usable = "・".join(RULE_NAMES[k] for k in RULES_FOR[t])
            problems.append(f"'{wid}' の check の '{key}' は使えません（使えるのは {usable}）")
    kind = rules.get("kind")
    if kind is not None and kind not in KINDS:
        problems.append(f"'{wid}' の check の種類 '{kind}' が読めません（{', '.join(KINDS)}）")
    for key in ("min", "max"):
        if key in rules:
            if not _is_number(rules[key]):
                problems.append(f"'{wid}' の check の {RULE_NAMES[key]}が数ではありません")
            elif kind not in ("int", "number"):
                problems.append(
                    f"'{wid}' の check の{RULE_NAMES[key]}は、種類が整数か数のときだけ使えます"
                )
    if _is_number(rules.get("min")) and _is_number(rules.get("max")):
        if rules["min"] > rules["max"]:
            problems.append(f"'{wid}' の check の最小値が最大値より大きくなっています")
    for key in ("min_len", "max_len"):
        v = rules.get(key)
        if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
            problems.append(f"'{wid}' の check の{RULE_NAMES[key]}は、0 以上の整数で書いてください")
    lo, hi = rules.get("min_len"), rules.get("max_len")
    if isinstance(lo, int) and isinstance(hi, int) and lo > hi:
        problems.append(f"'{wid}' の check の最小の文字数が最大の文字数より大きくなっています")
    if "pattern" in rules:
        try:
            re.compile(str(rules["pattern"]))
        except re.error as e:
            problems.append(f"'{wid}' の check の形式（正規表現）が読めません: {e}")
    for key in ("name", "message"):
        if key in rules and not isinstance(rules[key], str):
            problems.append(f"'{wid}' の check の{RULE_NAMES[key]}は文字で書いてください")
    return problems


def _num_text(v):
    return str(int(v)) if isinstance(v, float) and v.is_integer() else str(v)


def check_value(value, rules, name, t="entry"):
    """値 value（文字）が決まり rules に合うか。合わなければ、その理由の文。合えば None"""
    message = rules.get("message")

    def bad(text):
        return message or text

    s = str(value)
    if not s.strip():
        if rules.get("required"):
            return bad(f"{name}を{'選んで' if t == 'combobox' else '入力して'}ください")
        return None  # 空なら、ほかの決まりは確かめない
    norm = unicodedata.normalize("NFKC", s.strip())  # 全角の数字なども受け付ける
    kind = rules.get("kind")
    number = None
    if kind == "int":
        if not re.fullmatch(r"[+-]?\d+", norm):
            return bad(f"{name}は整数で入力してください")
        number = int(norm)
    elif kind == "number":
        try:
            number = float(norm)
        except ValueError:
            number = None
        if number is None or not math.isfinite(number):
            return bad(f"{name}は数で入力してください")
    elif kind == "alnum":
        if not re.fullmatch(r"[A-Za-z0-9]+", norm):
            return bad(f"{name}は半角の英数字で入力してください")
    elif kind == "email" and not EMAIL.fullmatch(norm):
        return bad(f"{name}はメールアドレスの形で入力してください")
    if number is not None:
        lo, hi = rules.get("min"), rules.get("max")
        if (lo is not None and number < lo) or (hi is not None and number > hi):
            if lo is not None and hi is not None:
                return bad(f"{name}は {_num_text(lo)}〜{_num_text(hi)} で入力してください")
            if lo is not None:
                return bad(f"{name}は {_num_text(lo)} 以上で入力してください")
            return bad(f"{name}は {_num_text(hi)} 以下で入力してください")
    lo, hi = rules.get("min_len"), rules.get("max_len")
    if (lo is not None and len(s) < lo) or (hi is not None and len(s) > hi):
        if lo is not None and hi is not None:
            return bad(f"{name}は {lo}〜{hi} 文字で入力してください")
        if lo is not None:
            return bad(f"{name}は {lo} 文字以上で入力してください")
        return bad(f"{name}は {hi} 文字以内で入力してください")
    if "pattern" in rules and not re.fullmatch(str(rules["pattern"]), s):
        return bad(f"{name}の形が正しくありません")
    return None


def label_for(wd, panel):
    """部品 wd の名前に使う文字: 同じパネルで左隣（同じ行）か、すぐ上（同じ列）にあるラベルの文字。
    無ければ None"""
    best = None
    for other in panel["widgets"]:
        if other.get("type") != "label" or not str(other.get("text", "")).strip():
            continue
        right = other["x"] + other["w"]
        left_of = other["y"] == wd["y"] and right <= wd["x"] and wd["x"] - right <= 1
        above = other["x"] == wd["x"] and other["y"] + other["h"] == wd["y"]
        if left_of and (best is None or right > best[0]):
            best = (right, other)
        elif above and best is None:
            best = (-1, other)
    if best is None:
        return None
    return str(best[1]["text"]).strip().rstrip(":：").strip() or None


def display_name(wd, panel):
    rules = wd.get("check") or {}
    return rules.get("name") or label_for(wd, panel) or f"「{wd['id']}」"


# ---------------------------------------------------------------- 画面
def setup(ui, doc):
    """レイアウトの check を画面の部品に付ける（screen.open_window が呼ぶ）"""
    from . import core

    for panel in core.iter_panels(doc["panel"]):
        for wd in panel["widgets"]:
            if wd.get("check") and wd["type"] in RULES_FOR and wd["id"] in ui.items:
                ui._check_names[wd["id"]] = display_name(wd, panel)
                attach(ui, wd["id"], dict(wd["check"]))


def attach(ui, wid, rules):
    """部品 wid に決まり rules を付ける（rules が None なら外す）"""
    t, w, var = ui.items[wid]
    if not rules:
        ui._checks.pop(wid, None)
        ui._check_touched.discard(wid)
        mark(ui, wid, None)
        return
    ui._checks[wid] = rules
    ui._check_names.setdefault(wid, f"「{wid}」")
    if wid in ui._check_bound:
        refresh(ui, wid)
        return
    ui._check_bound.add(wid)

    def left(_=None):
        ui._check_touched.add(wid)
        refresh(ui, wid)

    def changed(*_):
        if wid in ui._check_touched:
            refresh(ui, wid)

    w.bind("<FocusOut>", left, add="+")
    if t == "text":
        w.bind("<<Modified>>", lambda e: w.after_idle(changed), add="+")
    elif var is not None:
        var.trace_add("write", changed)


def raw_value(ui, wid):
    t, w, var = ui.items[wid]
    return w.get("1.0", "end-1c") if t == "text" else var.get()


def active(ui, wid):
    """確かめる対象か（使えなくした部品・隠した部品は確かめない）"""
    return ui.is_enabled(wid) and ui.is_shown(wid)


def error_of(ui, wid):
    if wid not in ui._checks or not active(ui, wid):
        return None
    t = ui.items[wid][0]
    return check_value(raw_value(ui, wid), ui._checks[wid], ui._check_names[wid], t)


def refresh(ui, wid):
    """一度確かめた欄なら、今の値で赤い枠を付け直す"""
    if wid not in ui.items:
        return
    message = error_of(ui, wid) if wid in ui._check_touched else None
    mark(ui, wid, message)


def mark(ui, wid, message):
    """部品 wid の枠を、message があれば赤くし、無ければ元に戻す"""
    t, w, _ = ui.items[wid]
    try:
        if t == "combobox":
            if message:
                _bad_style(w)
                w.configure(style=BAD_STYLE)
            else:
                w.configure(style="TCombobox")
            return
        if not hasattr(w, "hougan_highlight"):
            w.hougan_highlight = {
                k: w.cget(k)
                for k in ("highlightthickness", "highlightbackground", "highlightcolor")
            }
        if message:
            w.configure(
                highlightthickness=2, highlightbackground=BAD_COLOR, highlightcolor=BAD_COLOR
            )
        else:
            w.configure(**w.hougan_highlight)
    except tk.TclError:
        pass  # 画面が消えた


def _bad_style(w):
    style = ttk.Style(w)
    style.configure(BAD_STYLE, fieldbackground=BAD_FIELD)
    style.map(BAD_STYLE, fieldbackground=[("readonly", BAD_FIELD)])


# ---------------------------------------------------------------- エディタの入力欄から
FORM_KEYS = ("required", "kind", "min", "max", "min_len", "max_len", "pattern", "name", "message")


def rules_to_form(rules):
    """決まり rules を、エディタのダイアログの欄の値（文字。必須だけ True / False）にする"""
    rules = rules or {}
    form = {k: "" for k in FORM_KEYS}
    form["required"] = bool(rules.get("required"))
    form["kind"] = KINDS.get(rules.get("kind"), "")
    for k in ("min", "max", "min_len", "max_len"):
        if k in rules:
            form[k] = _num_text(rules[k])
    for k in ("pattern", "name", "message"):
        form[k] = str(rules.get(k, ""))
    return form


def rules_from_form(t, form):
    """エディタのダイアログの欄の値を、部品の種類 t の決まりにする。
    (決まり（何も無ければ None）, 誤りの説明（無ければ None）) を返す"""
    usable = RULES_FOR[t]
    rules = {}
    if form.get("required") and "required" in usable:
        rules["required"] = True
    kind_label = str(form.get("kind", "")).strip()
    if kind_label and "kind" in usable:
        names = {v: k for k, v in KINDS.items()}
        if kind_label not in names:
            return None, f"種類「{kind_label}」が読めません（{'・'.join(KINDS.values())}）"
        rules["kind"] = names[kind_label]
    for key in ("min", "max", "min_len", "max_len"):
        text = unicodedata.normalize("NFKC", str(form.get(key, ""))).strip()
        if not text or key not in usable:
            continue
        try:
            value = float(text) if key in ("min", "max") else int(text)
        except ValueError:
            what = "数" if key in ("min", "max") else "整数"
            return None, f"{RULE_NAMES[key]}は{what}で書いてください（「{text}」）"
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        rules[key] = value
    for key in ("pattern", "name", "message"):
        text = str(form.get(key, "")).strip()
        if text and key in usable:
            rules[key] = text
    problems = rule_problems({"id": "この部品", "type": t, "check": rules})
    if problems:
        return None, "\n".join(p.replace("'この部品' の check の", "").strip() for p in problems)
    return (rules or None), None
