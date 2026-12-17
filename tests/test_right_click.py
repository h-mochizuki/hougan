"""リスト・表の右クリック（on_<id>_right）のテスト。ツリーの右クリックは test_tree.py にある。
画面は withdraw した root の上に組み立てる（ウィンドウを出さない）。
隠した画面では行の位置が決まらないので、押した位置の行を調べる関数（nearest・bbox・identify_row）を差し替えて、右クリックの処理（w.on_right）を呼ぶ。
本物の右クリックは、画面に出す test_real_right_clicks で確かめる（手元では飛ばし、CI で流す）"""

import tkinter as tk
import types

import pytest

from hougan import core, screen, widgets
from hougan.ui import UI


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


def build(root, got):
    """リスト lst と表 tbl。呼ばれた関数の名前を、そのときに選ばれていたものと一緒に got に入れる"""
    panel = {
        "cols": 12,
        "rows": 8,
        "widgets": [
            {"id": "lst", "type": "listbox", "text": "りんご,みかん,ぶどう",
             "x": 0, "y": 0, "w": 5, "h": 6},
            {"id": "tbl", "type": "table", "text": "コード,名前", "x": 5, "y": 0, "w": 7, "h": 6},
        ],
    }  # fmt: skip
    ui = UI(root)

    def record(name):
        def fn(u):
            got.append((name, u.get("lst"), u.get("tbl")))

        return fn

    names = ("on_lst", "on_lst_right", "on_tbl", "on_tbl_right")
    handlers = types.SimpleNamespace(**{n: record(n) for n in names})
    widgets.build_panel(root, panel, 32, ui, handlers)
    ui.set_items("tbl", [["001", "鉛筆"], ["002", "消しゴム"]])
    root.update_idletasks()
    return ui


ROW = 20  # 差し替えた行の高さ（px）


def list_rows(monkeypatch, ui):
    """リストの行の位置を差し替える（1 行 ROW px で、上から並ぶ）"""
    lb = ui._item("lst")[1].listbox
    monkeypatch.setattr(lb, "nearest", lambda y: min(y // ROW, lb.size() - 1))
    monkeypatch.setattr(lb, "bbox", lambda i: (0, i * ROW, 50, ROW))
    return lb


def click(w, y):
    w.on_right(types.SimpleNamespace(x=5, y=y))


def test_listbox_right_click_selects_the_row_first(root, monkeypatch):
    got = []
    ui = build(root, got)
    list_rows(monkeypatch, ui)
    w = ui._item("lst")[1]
    ui.set("lst", "りんご")
    click(w, ROW + 5)  # 2 行目（みかん）
    # 選んでから on_lst_right を呼ぶ。右クリックで選んでも on_lst（選んだとき）は呼ばない
    assert got == [("on_lst_right", "みかん", [])]
    root.update()  # あとから <<ListboxSelect>> が来ることもない
    assert [g[0] for g in got] == ["on_lst_right"]

    click(w, 3 * ROW + 5)  # 最後の行より下: 選択を外してから呼ぶ
    assert got[-1] == ("on_lst_right", "", [])


def test_table_right_click_selects_the_row_first(root, monkeypatch):
    got = []
    ui = build(root, got)
    t = ui._item("tbl")[1]
    rows = t.tree.get_children()
    monkeypatch.setattr(t.tree, "identify_row", lambda y: rows[y // ROW] if y < 2 * ROW else "")
    click(t, ROW + 5)
    assert got == [("on_tbl_right", "", ["002", "消しゴム"])]
    root.update()  # 選んだことで on_tbl は呼ばない
    assert [g[0] for g in got] == ["on_tbl_right"]

    click(t, 5 * ROW)  # 行の無い所: 選択を外してから呼ぶ
    assert got[-1] == ("on_tbl_right", "", [])


def test_disabled_list_and_table_do_not_call(root, monkeypatch):
    got = []
    ui = build(root, got)
    list_rows(monkeypatch, ui)
    ui.disable(["lst", "tbl"])
    click(ui._item("lst")[1], 5)
    click(ui._item("tbl")[1], 5)
    assert got == []


def test_right_event_is_known_for_list_and_table():
    doc = {
        "panel": {
            "cols": 8,
            "rows": 4,
            "widgets": [
                {"id": "lst", "type": "listbox", "text": "", "x": 0, "y": 0, "w": 4, "h": 4},
                {"id": "tbl", "type": "table", "text": "", "x": 4, "y": 0, "w": 4, "h": 3},
                {"id": "msg", "type": "label", "text": "", "x": 4, "y": 3, "w": 4, "h": 1},
            ],
        }
    }
    problems = screen.check_handler_names(["on_lst_right", "on_tbl_right", "on_msg_right"], doc)
    assert len(problems) == 1 and problems[0].startswith("on_msg_right:")
    assert "リスト" in problems[0] and "表" in problems[0]
    stub = core.handler_stub({"id": "lst", "type": "listbox", "text": ""})
    assert "on_lst_right(ui)" in stub


def test_real_right_clicks(root):
    """本物の右クリックでも、押した行を選んでから呼ぶ（表示していないと届かないので、画面に出す）"""
    got = []
    ui = build(root, got)
    root.geometry("420x280")
    root.deiconify()
    root.update()
    right = widgets._right_button(root)
    release = right.replace("ButtonPress", "ButtonRelease")

    lb = ui._item("lst")[1].listbox
    _, y, _, h = lb.bbox(1)
    lb.event_generate(right, x=10, y=y + h // 2)
    lb.event_generate(release, x=10, y=y + h // 2)
    root.update()
    assert got == [("on_lst_right", "みかん", [])]

    t = ui._item("tbl")[1]
    row = t.tree.get_children()[1]
    _, y, _, h = t.tree.bbox(row)
    t.tree.event_generate(right, x=10, y=y + h // 2)
    t.tree.event_generate(release, x=10, y=y + h // 2)
    root.update()
    assert got[-1] == ("on_tbl_right", "みかん", ["002", "消しゴム"])
    assert [g[0] for g in got] == ["on_lst_right", "on_tbl_right"]
