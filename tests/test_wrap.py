"""高さが 2 マス以上のラベル・表示欄は、幅に合わせて文字を折り返す。
画面は withdraw したまま（ウィンドウを出さない）。画面が無い環境ではスキップする。"""

import tkinter as tk
import types

import pytest

from hougan import widgets
from hougan.ui import UI

CELL = 32
LONG = "とても長い説明の文なので、部品の幅には一行で収まりません"


def wd(t, wid, x, y, w, h, text=""):
    return {"type": t, "id": wid, "x": x, "y": y, "w": w, "h": h, "text": text}


@pytest.fixture
def ui(make_root):
    r = make_root()
    r.withdraw()
    u = UI(r)
    panel = {
        "cols": 6,
        "rows": 6,
        "widgets": [
            wd("label", "one", 0, 0, 6, 1, LONG),
            wd("label", "two", 0, 1, 6, 2, LONG),
            wd("display", "out1", 0, 3, 6, 1),
            wd("display", "out2", 0, 4, 6, 2),
        ],
    }
    widgets.build_panel(r, panel, CELL, u, types.SimpleNamespace())
    r.update_idletasks()
    yield u
    try:
        r.destroy()
    except tk.TclError:
        pass


def lines_needed(w):
    """w の文字を出すのに要る高さ（px）。折り返すと増える"""
    return w.winfo_reqheight()


@pytest.mark.parametrize(("short", "tall"), [("one", "two"), ("out1", "out2")])
def test_tall_label_and_display_wrap(ui, short, tall):
    if short.startswith("out"):  # 表示欄は、ui.set で文字を入れる
        ui.set(short, LONG)
        ui.set(tall, LONG)
    one, two = ui.items[short][1], ui.items[tall][1]
    assert int(one.cget("wraplength")) == 0  # 1 マスの高さは、折り返さない
    width = 6 * CELL - 2 * widgets.PAD
    assert 0 < int(two.cget("wraplength")) < width  # 部品の幅に収まるように折り返す
    one.update_idletasks()
    assert lines_needed(two) > lines_needed(one)  # 2 行以上になる


def test_wrap_follows_new_width(ui):
    two = ui.items["two"][1]
    two.hougan_rewrap(types.SimpleNamespace(width=300, height=64))  # 大きさが変わったとき
    assert 280 <= int(two.cget("wraplength")) < 300
