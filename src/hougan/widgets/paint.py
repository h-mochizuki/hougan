"""部品に見え方（背景色・文字色・文字の大きさ・太字）を付ける（書き方は hougan.look）。

部品のいちばん外側のウィジェットから中をたどり、tk のウィジェットのうち、その設定を持つものに
付ける。ttk のウィジェット（スクロールバーなど）と、中に置いた別の部品（パネルの中の部品）・
メニュー・別のウィンドウには付けない。

画面・パネル・タブは、中の部品に引き継ぐ見え方を、自分のウィジェットの hougan_look に持つ
（inherited で、置く先から外へたどって見つける）。
"""

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

_SKIP = (tk.Menu, tk.Toplevel)


def inherited(widget):
    """widget に置く部品が引き継ぐ見え方（外側へたどって、最初に見つけた hougan_look）"""
    w = widget
    while w is not None:
        found = getattr(w, "hougan_look", None)
        if found is not None:
            return found
        w = w.master
    return {}


def paint(box, look):
    """部品のいちばん外側のウィジェット box とその中に、見え方 look を付ける。
    look の値が None の項目は、初めに付ける前の見え方に戻す"""
    _paint_one(box, look)
    for child in _inside(box):
        _paint_one(child, look)


def _inside(w):
    for child in w.winfo_children():
        if isinstance(child, _SKIP) or hasattr(child, "hougan_id"):
            continue  # メニュー・別のウィンドウ・中に置いた別の部品
        yield child
        yield from _inside(child)


def _paint_one(w, look):
    if isinstance(w, ttk.Widget):
        return
    keys = set(w.keys())
    orig = w.__dict__.setdefault("hougan_orig", {})  # 初めに付ける前の設定

    def put(opt, value):
        if opt not in keys or (value is None and opt not in orig):
            return
        if opt not in orig:
            orig[opt] = w.cget(opt)
        w.configure({opt: orig[opt] if value is None else value})

    bg, fg = look.get("bg"), look.get("fg")
    put("background", bg)
    put("highlightbackground", bg)  # カーソルが無いときの周りの細い枠も、地と同じ色に
    put("foreground", fg)
    put("insertbackground", fg)  # 入力欄の文字の位置（縦の線）も、文字と同じ色に
    if isinstance(w, tk.Checkbutton | tk.Radiobutton):  # マウスを当てたときも同じ色のまま
        put("activebackground", bg)
        put("activeforeground", fg)
    if "font" in keys:
        _font(w, look.get("font_size"), look.get("bold"), orig)


def _font(w, size, bold, orig):
    if size is None and bold is None:
        if "font" in orig:
            w.configure(font=orig["font"])
        return
    if "font" not in orig:
        orig["font"] = w.cget("font")
    base = tkfont.Font(root=w, font=orig["font"]).actual()
    weight = base["weight"] if bold is None else ("bold" if bold else "normal")
    w.configure(font=(base["family"], base["size"] if size is None else size, weight))
