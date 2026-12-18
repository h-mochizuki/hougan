"""表のセルをその場で編集する（columns の "edit"）"""

import time
import tkinter as tk
import types

import pytest

from hougan import core, widgets
from hougan.ui import UI

COLUMNS = [
    "コード",
    {"title": "名前", "edit": True},
    {"title": "寄せ方", "edit": ["左", "中央", "右"]},
    {"title": "数", "edit": True},
]
ROWS = [["b", "りんご", "左", "3"], ["a", "みかん", "右", "1"]]


@pytest.fixture
def made(root):
    """編集できる列のある表を組み立て、(ui, 表, 呼ばれた on_tbl_edit の記録) を返す"""
    calls = []
    h = types.SimpleNamespace(
        on_tbl_edit=lambda ui: calls.append(
            (ui.edited("tbl"), ui.items_of("tbl")[ui.edited("tbl")[0]])
        ),
        on_tbl_double=lambda ui: calls.append("double"),
    )
    wd = {"id": "tbl", "type": "table", "text": "", "x": 0, "y": 0, "w": 12, "h": 5}
    wd["columns"] = COLUMNS
    ui = UI(root)
    widgets.build_panel(root, {"cols": 12, "rows": 6, "widgets": [wd]}, 32, ui, h)
    ui.set_items("tbl", ROWS)
    return ui, ui.items["tbl"][1], calls


def test_typing_into_a_cell_changes_it_and_calls_on_edit(made):
    ui, w, calls = made
    ui.set("tbl", 1)
    assert w.start_edit(1, 1)
    w.editor.delete(0, "end")
    w.editor.insert(0, "ぶどう")
    w.finish_edit()
    assert w.editor is None
    assert ui.items_of("tbl")[1] == ["a", "ぶどう", "右", "1"]
    assert w.tree.set(w.iids[1], "1") == "ぶどう"  # 画面の表も変わる
    assert calls == [((1, 1), ["a", "ぶどう", "右", "1"])]


def test_unchanged_or_cancelled_edit_does_not_call_on_edit(made):
    ui, w, calls = made
    w.start_edit(0, 1)
    w.finish_edit()  # 変えずに決めた
    w.start_edit(0, 1)
    w.editor.insert("end", "!")
    w.cancel_edit()  # Esc
    assert ui.items_of("tbl")[0][1] == "りんご"
    assert calls == []


def test_only_editable_columns_can_be_edited(made):
    _, w, _ = made
    assert not w.start_edit(0, 0)
    assert w.editor is None


def test_choice_column_uses_a_readonly_combobox(made):
    ui, w, calls = made
    w.start_edit(0, 2)
    assert w.editor.winfo_class() == "TCombobox"
    assert str(w.editor.cget("state")) == "readonly"
    assert list(w.editor.cget("values")) == ["左", "中央", "右"]
    assert w.editor.get() == "左"
    w.editor.set("中央")
    w.editor.event_generate("<<ComboboxSelected>>")  # 選んだらすぐ決める
    assert w.editor is None
    assert calls == [((0, 2), ROWS[0][:2] + ["中央", "3"])]


def test_tab_moves_to_the_next_editable_cell_of_the_row(made):
    ui, w, calls = made
    w.start_edit(0, 1)
    w.editor.delete(0, "end")
    w.editor.insert(0, "もも")
    assert w._edit_next(1) == "break"
    assert w.editing == (0, 2)
    w._edit_next(1)
    assert w.editing == (0, 3)
    w._edit_next(1)  # 最後の列では、決めて終わる
    assert w.editor is None
    w.start_edit(0, 3)
    w._edit_next(-1)
    assert w.editing == (0, 2)
    w.cancel_edit()
    assert [c[0] for c in calls] == [(0, 1)]


def test_f2_edits_the_first_editable_cell_of_the_selected_row(made):
    ui, w, _ = made
    assert w._edit_key(None) is None  # 行を選んでいなければ何もしない
    ui.set("tbl", 1)
    assert w._edit_key(None) == "break"
    assert w.editing == (1, 1)


def test_row_numbers_stay_in_inserted_order_when_sorted(made):
    ui, w, calls = made
    ui.sort("tbl", "コード")  # a（2 行目）が上に来る
    w.start_edit(1, 3)
    w.editor.delete(0, "end")
    w.editor.insert(0, "10")
    w.finish_edit()
    assert calls[0][0] == (1, 3)
    assert ui.items_of("tbl")[1][3] == "10"


def test_editing_the_sorted_column_rearranges_the_rows(made):
    ui, w, _ = made
    ui.sort("tbl", "数")
    assert list(w.tree.get_children()) == [w.iids[1], w.iids[0]]
    ui.set_cell("tbl", 1, "数", "5")
    assert list(w.tree.get_children()) == [w.iids[0], w.iids[1]]


def test_set_cell_does_not_call_on_edit(made):
    ui, w, calls = made
    ui.set_cell("tbl", 0, 1, "なし")
    ui.set_cell("tbl", 0, "寄せ方", "右")
    assert ui.items_of("tbl")[0] == ["b", "なし", "右", "3"]
    assert calls == []
    with pytest.raises(ValueError, match="表 'tbl' の見出し '値段' の列はありません"):
        ui.set_cell("tbl", 0, "値段", "1")
    with pytest.raises(ValueError, match="列の番号 4 はありません"):
        ui.set_cell("tbl", 0, 4, "1")
    with pytest.raises(IndexError):
        ui.set_cell("tbl", 2, 0, "1")


def test_edited_is_none_before_any_edit(made):
    ui, _, _ = made
    assert ui.edited("tbl") is None


def test_set_items_and_sort_end_the_edit(made):
    ui, w, calls = made
    w.start_edit(0, 1)
    w.editor.insert("end", "!")
    ui.sort("tbl", 0)  # 見出しを押した: 決めてから並べる
    assert w.editor is None and calls[0][0] == (0, 1)
    w.start_edit(0, 1)
    ui.set_items("tbl", [["x", "y", "左", "0"]])  # 行を入れ替えた: やめる
    assert w.editor is None and len(calls) == 1


def test_double_click_on_a_plain_column_calls_on_double(made, monkeypatch):
    ui, w, calls = made
    click = types.SimpleNamespace(x=5, y=30)
    monkeypatch.setattr(w.tree, "identify_row", lambda y: w.iids[0])
    monkeypatch.setattr(w.tree, "identify_column", lambda x: "#1")  # コード（編集できない）
    w.on_double(click)
    assert calls == ["double"] and w.editor is None
    monkeypatch.setattr(w.tree, "identify_column", lambda x: "#2")  # 名前（編集できる）
    w.on_double(click)
    assert calls == ["double"] and w.editing == (0, 1)


def test_disabled_table_cannot_be_edited(made):
    ui, w, _ = made
    ui.disable("tbl")
    assert not w.start_edit(0, 1)


def test_edit_event_is_known():
    assert "table" in core.EXTRA_EVENTS["edit"][0]


# --- 画面に出して確かめる（CI で流す） ---------------------------------------------
def pump(root, ms=100):
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        root.update()
        time.sleep(0.005)


@pytest.mark.window
def test_editor_sits_on_the_cell_and_keys_work(made, root):
    ui, w, calls = made
    other = tk.Entry(root)
    other.place(x=0, y=200)
    root.geometry("420x260")
    root.deiconify()
    root.focus_force()
    pump(root)
    assert w.start_edit(0, 1)
    pump(root)
    x, y, width, height = w.tree.bbox(w.iids[0], "1")
    assert (w.editor.winfo_x() - w.tree.winfo_x(), w.editor.winfo_y() - w.tree.winfo_y()) == (x, y)
    assert (w.editor.winfo_width(), w.editor.winfo_height()) == (width, height)
    w.editor.delete(0, "end")
    w.editor.insert(0, "なし")
    w.editor.event_generate("<Return>")  # Enter で決める
    pump(root)
    assert w.editor is None and ui.items_of("tbl")[0][1] == "なし"
    w.start_edit(0, 3)
    pump(root)
    w.editor.insert(0, "1")
    w.editor.event_generate("<Escape>")  # Esc でやめる
    pump(root)
    assert w.editor is None and ui.items_of("tbl")[0][3] == "3"
    w.start_edit(1, 1)
    pump(root)
    w.editor.insert(0, "青")
    other.focus_force()  # ほかに移ったら決める
    pump(root)
    assert w.editor is None and ui.items_of("tbl")[1][1] == "青みかん"
    assert [c[0] for c in calls] == [(0, 1), (1, 1)]
    if root.tk.call("tk", "windowingsystem") == "aqua":
        # macOS の選択肢の一覧は OS のメニューで、出すと閉じるまで戻らない（フォーカスも移らない）
        return
    w.start_edit(0, 2)
    pump(root)
    root.tk.call("ttk::combobox::Post", w.editor)  # 選択肢の一覧を出しても、編集は続く
    pump(root)
    assert w.editing == (0, 2)
    root.tk.call("ttk::combobox::Unpost", w.editor)
    w.cancel_edit()
