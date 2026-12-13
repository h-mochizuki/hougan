"""画面（ウィンドウ）を1つ開く: レイアウトを読み、handlers をつなぎ、startup を呼ぶ

メイン画面（gridgui-run）も、ui.open / ui.open_modal で開く画面も、ここの open_window で作る。
"""

import importlib.util
import os
import sys
import tkinter as tk
from tkinter import messagebox

from gridgui import core, errors
from gridgui.ui import UI
from gridgui.widgets import build_panel


def load_handlers(layout_path, explicit=None):
    """レイアウトに対応する handlers ファイルを読み込む（無ければ None）。
    画面を開くたびに読み込み直すので、handlers のグローバル変数は画面ごとに別になる。"""
    path = explicit or core.handlers_path(layout_path)
    if not os.path.exists(path):
        return None
    name = os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_handlers(handlers, doc):
    """handlers の on_<id> のうち、レイアウトに無い id を指しているものを文章のリストで返す"""
    if handlers is None:
        return []
    types = {wd["id"]: wd["type"] for wd in core.all_widgets(doc["panel"])}
    ids = list(types)
    problems = []
    for name in sorted(vars(handlers)):
        fn = getattr(handlers, name)
        if not (name.startswith("on_") and callable(fn)):
            continue
        wid, event = core.split_handler_name(name, ids)
        if wid is None:
            wid = name[len("on_") :]
            for ev in core.EXTRA_EVENTS:  # on_nmae_change なら id 'nmae' の打ち間違いとして知らせる
                if wid.endswith("_" + ev) and wid != "_" + ev:
                    wid = wid.removesuffix("_" + ev)
                    break
            problems.append(
                f"{name}: id '{wid}' の部品がレイアウトにありません" + errors.did_you_mean(wid, ids)
            )
        elif event is not None and types[wid] not in core.EXTRA_EVENTS[event][0]:
            usable = "・".join(core.WIDGET_TYPES[t][0] for t in core.EXTRA_EVENTS[event][0])
            problems.append(
                f"{name}: '{wid}' は{core.WIDGET_TYPES[types[wid]][0]}なので呼ばれません"
                f"（_{event} は {usable} だけ）"
            )
    return problems


def open_window(layout_path, *, handlers_path=None, parent=None, data=None):
    """画面を開いて、その UI を返す。
    parent が None ならメイン画面（tk.Tk）、あれば parent から開く画面（tk.Toplevel）。
    レイアウトが読めなければ例外（画面は作らない）。"""
    doc = core.load(layout_path)

    if parent is None:
        win = tk.Tk()
        # 拾いきれなかった画面処理のエラーも、ダイアログで知らせる（すべての画面に効く）
        win.report_callback_exception = lambda typ, exc, tb: errors.report_error(
            win, "画面の処理", exc
        )
    else:
        win = tk.Toplevel(parent.root)
    try:
        handlers = load_handlers(layout_path, handlers_path)
    except Exception as e:
        errors.report_error(win, "handlers ファイルの読み込み", e)
        handlers = None  # 動作なしで画面だけ出す

    win.title(doc["title"])
    cell, p = doc["cell"], doc["panel"]
    W, H = p["cols"] * cell, p["rows"] * cell
    win.geometry(f"{W}x{H}")
    win.resizable(False, False)
    ui = UI(win, layout_path=layout_path, data=data, parent=parent)
    if parent is not None:
        parent.children.append(ui)
    frame = tk.Frame(win, width=W, height=H)
    frame.place(x=0, y=0)
    build_panel(frame, p, cell, ui, handlers)

    # レイアウトの問題と、handlers の書き間違い（on_<id> の id が無い）を知らせる
    problems = core.validate(doc) + check_handlers(handlers, doc)
    for msg in problems:
        print("警告:", msg, file=sys.stderr)
    if problems:
        messagebox.showwarning(
            "警告",
            "次の問題が見つかりました（画面はそのまま動かします）:\n\n" + "\n".join(problems),
            parent=win,
        )

    startup = getattr(handlers, "startup", None) if handlers else None
    ui.shutdown = getattr(handlers, "shutdown", None) if handlers else None
    win.protocol("WM_DELETE_WINDOW", ui.close)
    if startup:
        try:
            startup(ui)
        except Exception as e:
            errors.report_error(win, "startup", e)
    return ui
