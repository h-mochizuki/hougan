"""handlers 向けのエラーと、エラーの知らせ方"""

import difflib
import tkinter as tk
import traceback
from tkinter import messagebox

from hougan import core

# 値を持たない部品（中に部品を並べるだけ）
NO_VALUE_TYPES = ("panel", "tabs", "canvas")


class UnknownIdError(KeyError):
    """ui.get / ui.set などで、レイアウトに無い id を指定したとき"""

    def __init__(self, wid, known, what="部品"):
        super().__init__(wid)
        self.message = f"id '{wid}' の{what}はレイアウトにありません" + did_you_mean(wid, known)

    def __str__(self):
        return self.message


class NoValueError(TypeError):
    """パネル／タブ／キャンバスのように値を持たない部品に ui.get / ui.set を使ったとき"""

    def __init__(self, wid, t, method):
        name = core.WIDGET_TYPES[t][0]
        hint = (
            f'描くには ui.canvas("{wid}") を使ってください'
            if t == "canvas"
            else "中の部品の id を指定してください"
        )
        super().__init__(
            f"'{wid}' は{name}なので値を持ちません（ui.{method} は使えません）。{hint}"
        )


class CustomValueError(TypeError):
    """自由枠に ui.get / ui.set を使ったが、build_<id> の戻り値に get() / set(値) が無いとき"""

    def __init__(self, wid, method):
        super().__init__(
            f"'{wid}' は自由枠で、build_{wid} の戻り値に {method}() がありません"
            f"（ui.{method} を使うには、{method} を持つものを build_{wid} から返してください）"
        )


def did_you_mean(name, candidates):
    close = difflib.get_close_matches(name, candidates, n=1)
    return f"（もしかして '{close[0]}'？）" if close else ""


def name_of(fn):
    return getattr(fn, "__name__", repr(fn))


def report_error(root, where, exc):
    """handlers のエラーをターミナルに出し、ダイアログでも知らせる
    （画面が既に閉じられていればターミナルだけ）"""
    traceback.print_exception(exc)
    try:
        alive = bool(root.winfo_exists())
    except tk.TclError:
        alive = False
    if not alive:
        return
    messagebox.showerror(
        "エラー",
        f"{where} でエラーが発生しました。\n\n{type(exc).__name__}: {exc}\n\n"
        "詳しくはターミナルを見てください。",
        parent=root,
    )
