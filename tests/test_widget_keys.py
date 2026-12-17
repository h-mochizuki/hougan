"""部品ごとのキー（ui.bind_key・ui.unbind_key・ui.focused）のテスト。
画面は withdraw した root の上に組み立てる（ウィンドウを出さない）。隠した画面にはカーソルが入らず、
キーのイベントを送っても部品に届かないので、登録した処理（ui._widget_keys）を直接呼び、
部品の元の動きより先に来るように結び付いていること（bindtags の順）を確かめる"""

import tkinter as tk
import types

import pytest

from hougan import menu, widgets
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


def build(root, handlers=None):
    panel = {
        "cols": 20,
        "rows": 12,
        "widgets": [
            {"id": "name", "type": "entry", "text": "", "x": 0, "y": 0, "w": 6, "h": 1},
            {"id": "files", "type": "tree", "text": "a,b", "x": 0, "y": 1, "w": 6, "h": 4},
            {"id": "lst", "type": "listbox", "text": "x,y", "x": 6, "y": 1, "w": 4, "h": 4},
            {"id": "memo", "type": "text", "text": "", "x": 10, "y": 1, "w": 4, "h": 4},
            {"id": "pick", "type": "radio", "text": "赤,青", "x": 14, "y": 1, "w": 4, "h": 2},
            {"id": "board", "type": "canvas", "text": "", "x": 0, "y": 5, "w": 6, "h": 4},
            {"id": "title", "type": "label", "text": "見出し", "x": 6, "y": 5, "w": 4, "h": 1},
            {"id": "box", "type": "panel", "text": "", "x": 10, "y": 5, "w": 6, "h": 4,
             "panel": {"cols": 6, "rows": 4, "widgets": [
                 {"id": "inner", "type": "button", "text": "押す", "x": 0, "y": 0, "w": 3, "h": 1},
             ]}},
        ],
    }  # fmt: skip
    ui = UI(root)
    widgets.build_panel(root, panel, 32, ui, handlers)
    root.update_idletasks()
    return ui


def press(ui, wid, key):
    """部品 wid で key を押したことにする（登録した処理を呼ぶ）。呼ばれた処理の戻り値を返す"""
    return ui._widget_keys[(wid, menu.parse_key(key))]()


def test_bind_key_calls_the_function(root):
    ui = build(root)
    got = []
    ui.bind_key("files", "Delete", lambda u: got.append(("del", u is ui)))
    assert press(ui, "files", "Delete") == "break"  # 部品の元の動き・画面全体のキーは呼ばない
    assert got == [("del", True)]
    ui.bind_key("files", "Delete", lambda u: got.append("新しい関数"))  # 登録し直すと替わる
    press(ui, "files", "Delete")
    assert got[-1] == "新しい関数"


def test_one_function_for_many_widgets_and_keys(root):
    ui = build(root)
    got = []
    ui.bind_key(["files", "lst"], "Delete", lambda u: got.append("del"))
    ui.bind_key("files", "F2", lambda u: got.append("f2"))
    ui.bind_key("memo", "Ctrl+Enter", lambda u: got.append("ctrl+enter"))
    press(ui, "files", "Delete")
    press(ui, "lst", "Delete")
    press(ui, "files", "F2")
    press(ui, "memo", "Ctrl+Enter")
    assert got == ["del", "del", "f2", "ctrl+enter"]
    assert ("lst", menu.parse_key("F2")) not in ui._widget_keys  # 登録していない部品・キーは無い


def test_keys_come_before_the_widgets_own_bindings(root):
    """部品の中のカーソルが入る所の名札（bindtags）の先頭に付け、キーを結び付ける"""
    ui = build(root)
    ui.bind_key(["name", "files", "lst", "memo", "pick", "board"], "Delete", lambda u: None)
    _, tree_view, _ = ui._item("files")
    _, lst, _ = ui._item("lst")
    _, pick, _ = ui._item("pick")
    targets = {
        "name": [ui._item("name")[1]],
        "files": [tree_view.tree],  # ツリー・表は中の Treeview
        "lst": [lst.listbox],  # リストは中の Listbox
        "memo": [ui._item("memo")[1]],
        "pick": pick.winfo_children(),  # ラジオは 1 つずつのボタン
        "board": [ui._item("board")[1]],
    }
    for wid, ws in targets.items():
        tag = ui._key_tag(wid)
        assert root.bind_class(tag, "<Key-Delete>"), wid
        for w in ws:
            assert w.bindtags()[0] == tag, wid


def test_entry_enter_is_replaced(root):
    """入力欄の Enter に登録すると、on_<id>（Enter で呼ぶ）より先に呼び、on_<id> は呼ばない"""
    got = []
    ui = build(root, types.SimpleNamespace(on_name=lambda u: got.append("on_name")))
    entry = ui._item("name")[1]
    ui.bind_key("name", "Enter", lambda u: got.append("key"))
    assert entry.bindtags()[0] == ui._key_tag("name")  # 部品の <Return>（on_name）より先
    assert press(ui, "name", "Enter") == "break" and got == ["key"]


def test_radio_buttons_rebuilt_keep_the_keys(root):
    ui = build(root)
    ui.bind_key("pick", "Delete", lambda u: None)
    ui.set_items("pick", ["赤", "青", "黄"])
    _, pick, _ = ui._item("pick")
    assert len(pick.winfo_children()) == 3
    assert all(b.bindtags()[0] == ui._key_tag("pick") for b in pick.winfo_children())


def test_disabled_widgets_do_not_call(root):
    ui = build(root)
    got = []
    ui.bind_key("files", "Delete", lambda u: got.append("del"))
    ui.disable("files")
    assert press(ui, "files", "Delete") is None and got == []  # 部品の元の動きのまま
    ui.enable("files")
    press(ui, "files", "Delete")
    assert got == ["del"]


def test_unbind_key(root):
    ui = build(root)
    ui.bind_key(["files", "lst"], "Delete", lambda u: None)
    ui.unbind_key("files", "Delete")
    assert ("files", menu.parse_key("Delete")) not in ui._widget_keys
    assert not root.bind_class(ui._key_tag("files"), "<Key-Delete>")
    assert ("lst", menu.parse_key("Delete")) in ui._widget_keys
    ui.unbind_key("files", "Delete")  # 登録していなければ何もしない


def test_errors_are_friendly(root):
    ui = build(root)
    f = lambda u: None  # noqa: E731
    with pytest.raises(ValueError, match="ui.bind_key: キー 'Ctlr\\+S' の 'Ctlr' が読めません"):
        ui.bind_key("files", "Ctlr+S", f)
    with pytest.raises(TypeError, match="カーソルが入らず"):
        ui.bind_key("title", "Delete", f)  # ラベル
    with pytest.raises(TypeError, match="カーソルが入らず"):
        ui.bind_key("box", "Delete", f)  # パネル
    with pytest.raises(KeyError, match="fils"):
        ui.bind_key("fils", "Delete", f)
    with pytest.raises(TypeError, match="呼ぶ関数を書いてください"):
        ui.bind_key("files", "Delete", "on_delete")
    with pytest.raises(TypeError, match="文字で書いてください"):
        ui.bind_key("files", 46, f)
    # リストの途中に間違いがあれば、どれも登録しない
    with pytest.raises(TypeError):
        ui.bind_key(["files", "title"], "Delete", f)
    assert ui._widget_keys == {}


def test_focused(root, monkeypatch):
    ui = build(root)
    _, tree_view, _ = ui._item("files")
    _, pick, _ = ui._item("pick")
    cases = [
        (tree_view.tree, "files"),  # 中の部品にカーソルがあっても、部品の id
        (pick.winfo_children()[1], "pick"),
        (ui._item("inner")[1], "inner"),  # パネルの中の部品は、パネルではなく、その部品
        (root, None),
        (None, None),
    ]
    for w, expected in cases:
        monkeypatch.setattr(root, "focus_get", lambda w=w: w)
        assert ui.focused() == expected


def show(root):
    root.geometry("700x420")
    root.deiconify()
    root.update()


def test_real_keys_and_clicks(root):
    """本物のキー・クリックでも動く（表示していないと届かないので、画面に出す）"""
    got = []
    ui = build(root, types.SimpleNamespace(on_name=lambda u: got.append("on_name")))
    show(root)
    ui.bind_key(["files", "lst"], "Delete", lambda u: got.append(("del", u.focused())))
    ui.bind_key("name", "Enter", lambda u: got.append("enter"))
    ui.bind_key("board", "Delete", lambda u: got.append("board"))

    _, tree_view, _ = ui._item("files")
    for target in (tree_view.tree, ui._item("lst")[1].listbox):
        target.focus_force()
        root.update()
        target.event_generate("<KeyPress-Delete>")
        root.update()
    assert got == [("del", "files"), ("del", "lst")]

    entry = ui._item("name")[1]
    entry.focus_force()
    root.update()
    entry.event_generate("<KeyPress-Return>")
    root.update()
    assert got[-1] == "enter" and "on_name" not in got  # 入力欄の Enter（on_name）は呼ばない

    board = ui._item("board")[1]
    board.event_generate("<ButtonPress-1>", x=5, y=5)
    board.event_generate("<ButtonRelease-1>", x=5, y=5)
    root.update()
    assert root.focus_get() is board  # キャンバスは、クリックでカーソルが入る（もとからの決まり）
    board.event_generate("<KeyPress-Delete>")
    root.update()
    assert got[-1] == "board"
