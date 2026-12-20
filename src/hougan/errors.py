"""handlers 向けのエラーと、エラーの知らせ方"""

import builtins
import difflib
import linecache
import os
import re
import sys
import sysconfig
import tkinter as tk
import traceback
from tkinter import messagebox

from hougan import core, widget_types

# 値を持たない部品（中に部品を並べるだけ）
NO_VALUE_TYPES = widget_types.no_value_view()  # 値を持たない部品の種類（宣言に get が無いもの）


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
    （画面が既に閉じられていればターミナルだけ）。知らせる文は describe で作る"""
    message = describe(where, exc)
    traceback.print_exception(exc)
    print(message, file=sys.stderr)
    try:
        alive = bool(root.winfo_exists())
    except tk.TclError:
        alive = False
    if not alive:
        return
    messagebox.showerror("エラー", message, parent=root)


# ---------------------------------------------------------------- 知らせる文
def describe(where, exc):
    """エラーを、初めての人にもわかる文にする。
    どこで（関数）・場所（handlers ファイルの何行目か）・原因（日本語の説明と直し方の手がかり）、
    それに検索できるよう Python の元のメッセージを付ける"""
    sep = " " if where[-1:].isascii() else ""  # 関数名（英字）のあとだけ空ける
    lines = [f"{where}{sep}でエラーが起きました。"]
    place = user_place(exc)
    if place:
        filename, lineno, code = place
        lines += ["", f"場所: {os.path.basename(filename)} の {lineno} 行目"]
        if code:
            lines.append(f"    {code}")
    lines += ["", "原因: " + explain(exc)]
    if not is_hougan_error(exc):
        original = "".join(traceback.format_exception_only(type(exc), exc)).strip()
        lines.append(f"（Python のメッセージ: {original.splitlines()[-1]}）")
    lines += ["", "詳しくはターミナルを見てください。"]
    return "\n".join(lines)


def is_hougan_error(exc):
    """hougan が出すエラー（文はもともと日本語で、直し方も書いてある）"""
    return type(exc).__module__.startswith("hougan")


_HOUGAN_DIR = os.path.dirname(os.path.abspath(__file__))
_LIBRARY_DIRS = tuple(
    os.path.abspath(d)
    for d in {sysconfig.get_paths().get(k) for k in ("stdlib", "platstdlib", "purelib", "platlib")}
    if d
)


def _is_user_file(filename):
    """利用者が書いたファイルか（hougan・Python の標準ライブラリ・入れたパッケージの中でないか）"""
    if not filename or filename.startswith("<"):
        return False
    path = os.path.abspath(filename)
    return not path.startswith((_HOUGAN_DIR, *_LIBRARY_DIRS))


def _user_frames(exc):
    """トレースバックのうち、利用者が書いたファイルの [(frame, 行番号), ...]（外側から順）"""
    frames, tb = [], exc.__traceback__
    while tb is not None:
        if _is_user_file(tb.tb_frame.f_code.co_filename):
            frames.append((tb.tb_frame, tb.tb_lineno))
        tb = tb.tb_next
    return frames


def user_place(exc):
    """エラーが起きた、利用者が書いたファイルの場所 (ファイル名, 行番号, その行) か None。
    hougan の中で起きたエラー（ui.get に無い id を渡した、など）も、呼んだ側の行を指す"""
    if isinstance(exc, SyntaxError) and exc.filename and exc.lineno:
        return exc.filename, exc.lineno, (exc.text or "").strip()
    frames = _user_frames(exc)
    if not frames:
        return None
    frame, lineno = frames[-1]
    filename = frame.f_code.co_filename
    return filename, lineno, linecache.getline(filename, lineno).strip()


def _suggest(name, candidates):
    return did_you_mean(name, [c for c in candidates if not c.startswith("_")])


def explain(exc):
    """エラーの原因を、日本語で説明する（直し方の手がかりも付ける）"""
    if is_hougan_error(exc):
        return str(exc)
    if isinstance(exc, SyntaxError):
        return explain_syntax(exc)
    if isinstance(exc, NameError) and getattr(exc, "name", None):
        names = set(dir(builtins))
        frames = _user_frames(exc)
        if frames:
            frame = frames[-1][0]
            names |= set(frame.f_globals) | set(frame.f_locals)
        return (
            f"'{exc.name}' という名前がありません" + _suggest(exc.name, names)
            + "。打ち間違い、定義する前に使った、import を忘れた、などが考えられます"
        )  # fmt: skip
    if isinstance(exc, AttributeError) and getattr(exc, "name", None):
        obj = getattr(exc, "obj", None)
        if obj is None:
            return (
                f"None（値が無いこと）に .{exc.name} を使っています。"
                "関数が値を返していない（return を忘れた）、"
                "ui.get で読む部品の id が違う、などが考えられます"
            )
        kind = f"モジュール {obj.__name__}" if isinstance(obj, type(os)) else type(obj).__name__
        return f"{kind} には .{exc.name} がありません" + _suggest(exc.name, dir(obj))
    if isinstance(exc, ModuleNotFoundError):
        return (
            f"モジュール '{exc.name}' が見つかりません。"
            "名前の打ち間違いか、まだインストールしていないことが考えられます"
            "（自分で作ったファイルなら、handlers と同じフォルダに置き、"
            ".py を除いた名前で import します）"
        )
    if isinstance(exc, ZeroDivisionError):
        return "0 で割ろうとしています。割る前に、0 でないか確かめてください"
    if isinstance(exc, IndexError):
        return (
            "リストなどの範囲の外の番号を使っています"
            "（項目が無いのに [0] を読んだ、など。番号は 0 から数えます）"
        )
    if isinstance(exc, KeyError):
        return f"辞書にキー {exc.args[0]!r} がありません" if exc.args else "辞書にキーがありません"
    if isinstance(exc, FileNotFoundError):
        return f"ファイルが見つかりません: {exc.filename}"
    if isinstance(exc, PermissionError):
        return f"ファイルを読み書きする権限がありません: {exc.filename}"
    if isinstance(exc, UnicodeDecodeError):
        return (
            "ファイルの文字コードが違います。"
            'open(..., encoding="utf-8") の encoding を確かめてください'
        )
    if isinstance(exc, ValueError):
        if str(exc).startswith(("invalid literal for int()", "could not convert string to float")):
            return (
                "数にできない文字を、int() や float() で数にしようとしています"
                "（空欄・全角の数字・単位付きなど）。入力欄の値なら、数か確かめてから変えてください"
            )
        return "値が正しくありません"
    if isinstance(exc, TypeError):
        return explain_type_error(str(exc))
    if isinstance(exc, RecursionError):
        return "関数が自分自身をくり返し呼び続けています（終わる条件を確かめてください）"
    if isinstance(exc, tk.TclError):
        return "画面の部品（tkinter）の操作でエラーが起きました"
    return "Python のエラーです（下の元のメッセージを見てください）"


def explain_type_error(message):
    if re.search(r"can only concatenate str|unsupported operand type", message):
        return (
            "種類の違う値（文字と数など）を + などでつなごうとしています。"
            "数を文字にするなら str(数)、文字を数にするなら int(文字)"
        )
    if re.search(r"missing \d+ required positional argument", message):
        return (
            "関数に渡す値が足りません"
            "（handlers の関数は on_xxx(ui) のように ui を受け取ります。"
            "ui を書き忘れていませんか？）"
        )
    if re.search(r"takes 0 positional arguments but 1 was given", message):
        return (
            "関数が ui を受け取っていません。handlers の関数は def on_xxx(ui): のように、"
            "( ) の中に ui を書いてください"
        )
    if re.search(r"takes \d+ positional arguments? but \d+ (was|were) given", message):
        return (
            "関数に渡す値の数が合いません"
            "（def の行の ( ) の中の数と、呼ぶときの数を比べてください）"
        )
    if "object is not callable" in message:
        return (
            "関数でないものを ( ) で呼ぼうとしています"
            "（同じ名前の変数で、関数を上書きしていませんか？）"
        )
    if "object is not subscriptable" in message:
        return "[ ] で中身を読めない値に [ ] を使っています（None や数に [0] を使った、など）"
    return "値の種類（型）が合いません"


# 文法エラーの、よくあるメッセージ（Python の英語の文の始まり → 日本語の説明）
SYNTAX_HINTS = [
    ("expected ':'", "行の終わりに : がありません（def・if・for・while などの行）"),
    ("unexpected indent", "字下げ（行の先頭の空白）が、前の行より多すぎます"),
    ("expected an indented block", "def・if・for などの次の行は、字下げしてください"),
    ("unindent does not match", "字下げの深さがそろっていません（空白の数をそろえてください）"),
    ("inconsistent use of tabs", "字下げに、タブと空白がまざっています"),
    ("unterminated string literal", "文字の \" や ' が閉じていません"),
    ("unterminated triple-quoted string", '""" で始めた文字が閉じていません'),
    ("was never closed", "( や [ や { が閉じていません"),
    ("unmatched", ") や ] や } が多すぎます（対応する開きがありません）"),
    (
        "invalid character",
        "使えない文字があります（全角の空白・かっこ・記号など。半角に直してください）",
    ),
    ("invalid non-printable character", "見えない文字（全角の空白など）がまざっています"),
    ("invalid decimal literal", "数と文字がくっついています（名前は数字から始められません）"),
    ("cannot assign to", "= の左に、値を入れられないものがあります（== と間違えていませんか？）"),
    ("invalid syntax. Maybe you meant '==' or ':='", "= を比べるのに使っています（比べるのは ==）"),
    ("invalid syntax", "書き方が正しくありません（その行か、すぐ前の行を確かめてください）"),
]


def syntax_hint(exc):
    """文法エラーの、日本語の説明（よくあるもの以外は None）"""
    msg = exc.msg or ""
    for start, hint in SYNTAX_HINTS:
        if msg.startswith(start) or (start in ("was never closed", "unmatched") and start in msg):
            return hint
    return None


def explain_syntax(exc):
    hint = syntax_hint(exc)
    return "handlers ファイルの書き方（文法）に誤りがあります" + (f"。{hint}" if hint else "")
