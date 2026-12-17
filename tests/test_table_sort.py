"""表の並べ替え（見出しを押す・ui.sort・ui.sorted_by）のテスト。
画面は withdraw した root の上に組み立てる（ウィンドウを出さない）。
見出しを押したことは、見出しに Tk が結び付けたコマンドを呼んで確かめる"""

import tkinter as tk
import types

import pytest

from hougan import widgets
from hougan.ui import UI

ROWS = [
    ["003", "みかん", "120"],
    ["001", "Banana", "1,200"],
    ["010", "りんご", ""],
    ["002", "apple", "-5"],
    ["004", "ぶどう", "98.5"],
]


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


def build(root, got=None):
    panel = {
        "cols": 10,
        "rows": 8,
        "widgets": [
            {
                "id": "tbl",
                "type": "table",
                "text": "コード,名前,値段",
                "x": 0,
                "y": 0,
                "w": 10,
                "h": 6,
            },
            {"id": "msg", "type": "label", "text": "", "x": 0, "y": 6, "w": 4, "h": 1},
        ],
    }
    handlers = (
        types.SimpleNamespace(on_tbl=lambda u: got.append(u.get("tbl")))
        if got is not None
        else None
    )
    ui = UI(root)
    widgets.build_panel(root, panel, 32, ui, handlers)
    ui.set_items("tbl", ROWS)
    return ui


def table(ui):
    return ui._item("tbl")[1]


def shown(ui, column=0):
    """画面に並んでいる順の、column 列の値"""
    t = table(ui)
    return [t.data[t.iids.index(i)][column] for i in t.tree.get_children()]


def headings(ui):
    t = table(ui)
    return [t.tree.heading(str(i), "text") for i in range(t.ncols)]


def press_heading(ui, column):
    """見出しを押す（見出しに結び付けた Tk のコマンドを呼ぶ）"""
    t = table(ui)
    t.tk.call(t.tree.heading(str(column), "command"))


def test_heading_click_sorts_and_toggles(root):
    ui = build(root)
    press_heading(ui, 0)
    assert shown(ui) == ["001", "002", "003", "004", "010"]
    assert headings(ui) == ["コード ▲", "名前", "値段"]
    press_heading(ui, 0)  # もう一度押すと降順
    assert shown(ui) == ["010", "004", "003", "002", "001"]
    assert headings(ui) == ["コード ▼", "名前", "値段"]
    press_heading(ui, 1)  # 別の列は昇順から。▲▼ は今の列にだけ
    assert headings(ui) == ["コード", "名前 ▲", "値段"]
    assert ui.sorted_by("tbl") == (1, False)


def test_numbers_text_and_empty_values():
    # 数だけの列は数として（"1,200" も -5 も）。空の値は、昇順でも降順でも最後
    assert widgets.sort_order(ROWS, 2) == [3, 4, 0, 1, 2]
    assert widgets.sort_order(ROWS, 2, descending=True) == [1, 0, 4, 3, 2]
    # 文字の列は文字として。英字の大文字・小文字は区別しない
    assert [ROWS[i][1] for i in widgets.sort_order(ROWS, 1)] == [
        "apple", "Banana", "ぶどう", "みかん", "りんご",
    ]  # fmt: skip
    # 数でない値が 1 つでもあれば、文字として比べる（"10" が "9" より前）
    assert widgets.sort_order([["9"], ["10"], ["x"]], 0) == [1, 0, 2]
    # 同じ値の行は、入れた順のまま（降順でも）
    rows = [["b", "1"], ["a", "2"], ["b", "3"], ["a", "4"]]
    assert widgets.sort_order(rows, 0) == [1, 3, 0, 2]
    assert widgets.sort_order(rows, 0, descending=True) == [0, 2, 1, 3]
    # 列が足りない行は、空の値として最後
    assert widgets.sort_order([["1", "x"], ["2"]], 1) == [0, 1]


def test_sorting_is_only_how_it_looks(root):
    """並べ替えても、ui.get・ui.selected_index・ui.items_of は入れた順のまま
    （プログラムが自分のリストを持ち、番号で読み書きしていても、ずれない）"""
    got = []
    ui = build(root, got)
    ui.set("tbl", 2)  # りんご
    press_heading(ui, 1)
    assert ui.selected_index("tbl") == 2 and ui.get("tbl") == ["010", "りんご", ""]
    assert ui.items_of("tbl") == ROWS
    assert got == []  # 並べ替えで on_tbl は呼ばない
    t = table(ui)
    assert t.tree.selection() == (t.iids[2],)  # 選んだ行は選んだまま
    ui.set("tbl", 0)  # 番号も入れた順で
    assert ui.get("tbl") == ROWS[0]


def test_reloading_rows_keeps_the_sort(root):
    ui = build(root)
    ui.sort("tbl", "値段", descending=True)
    ui.set_items("tbl", [*ROWS, ["005", "もも", "300"]])  # 入れ直しても、同じように並べる
    assert shown(ui, 2) == ["1,200", "300", "120", "98.5", "-5", ""]
    assert headings(ui)[2] == "値段 ▼"


def test_ui_sort_and_back_to_the_original_order(root):
    ui = build(root)
    ui.sort("tbl", 0)
    assert shown(ui) == ["001", "002", "003", "004", "010"] and ui.sorted_by("tbl") == (0, False)
    ui.sort("tbl", None)  # 入れた順に戻す
    assert shown(ui) == [r[0] for r in ROWS] and ui.sorted_by("tbl") is None
    assert headings(ui) == ["コード", "名前", "値段"]
    press_heading(ui, 2)
    assert ui.sorted_by("tbl") == (2, False)


def test_disabled_table_does_not_sort_on_click(root):
    ui = build(root)
    ui.disable("tbl")
    press_heading(ui, 0)
    assert ui.sorted_by("tbl") is None and shown(ui) == [r[0] for r in ROWS]
    ui.sort("tbl", 0)  # プログラムからは並べられる
    assert ui.sorted_by("tbl") == (0, False)


def test_sort_errors_are_friendly(root):
    ui = build(root)
    with pytest.raises(
        ValueError, match="見出し '価格' の列はありません（見出し: コード・名前・値段）"
    ):
        ui.sort("tbl", "価格")
    with pytest.raises(ValueError, match="列の番号 3 はありません"):
        ui.sort("tbl", 3)
    with pytest.raises(TypeError, match="番号（0 から）か見出しの文字"):
        ui.sort("tbl", 1.5)
    with pytest.raises(TypeError, match="ui.sort は表だけ"):
        ui.sort("msg", 0)
    with pytest.raises(TypeError, match="ui.sorted_by は表だけ"):
        ui.sorted_by("msg")


def test_real_heading_click(root):
    """本物のクリックで見出しを押しても並べ替える（表示していないと届かないので、画面に出す）"""
    ui = build(root)
    root.geometry("420x280")
    root.deiconify()
    root.update()
    t = table(ui)
    x, y = 10, 5
    assert t.tree.identify_region(x, y) == "heading"
    for _ in range(2):  # 2 回押すと降順
        t.tree.event_generate("<ButtonPress-1>", x=x, y=y)
        t.tree.event_generate("<ButtonRelease-1>", x=x, y=y)
        root.update()
    assert ui.sorted_by("tbl") == (0, True)
    assert shown(ui) == ["010", "004", "003", "002", "001"]
