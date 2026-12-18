"""ui.enable / disable / show / hide / focus / set_title のテスト。
画面は withdraw したまま（ウィンドウを出さない）。画面が無い環境ではスキップする。"""

import tkinter as tk
import types

import pytest

from hougan import errors, widgets
from hougan.ui import UI

CELL = 32


def wd(t, wid, x, y, w, h, text="", **extra):
    return {"type": t, "id": wid, "x": x, "y": y, "w": w, "h": h, "text": text, **extra}


def sub_panel(*items, cols=6, rows=4):
    return {"cols": cols, "rows": rows, "widgets": list(items)}


LAYOUT = sub_panel(
    wd("button", "go", 0, 0, 2, 1, "実行"),
    wd("label", "lbl", 2, 0, 2, 1, "見出し"),
    wd("display", "out", 4, 0, 3, 1),
    wd("entry", "name", 0, 1, 3, 1),
    wd("checkbox", "chk", 3, 1, 2, 1, "はい"),
    wd("combobox", "cmb", 5, 1, 3, 1, "a,b"),
    wd("listbox", "lst", 0, 2, 3, 3, "x,y"),
    wd("table", "tbl", 3, 2, 4, 3, "列1,列2"),
    wd("text", "memo", 7, 2, 4, 3),
    wd("progress", "bar", 0, 5, 3, 1),
    wd("radio", "rad", 3, 5, 3, 1, "上,下"),
    wd("spinbox", "num", 6, 5, 2, 1, "0,10"),
    wd("scale", "sld", 8, 5, 3, 1, "0,10"),
    wd(
        "panel",
        "side",
        0,
        6,
        6,
        4,
        panel=sub_panel(
            wd("entry", "inner", 0, 0, 3, 1),
            wd("panel", "deep", 0, 1, 4, 2, panel=sub_panel(wd("button", "deepbtn", 0, 0, 2, 1))),
        ),
    ),
    wd(
        "tabs",
        "tabs",
        6,
        6,
        6,
        5,
        tabs=[
            {"title": "一", "panel": sub_panel(wd("entry", "t1", 0, 0, 3, 1))},
            {"title": "二", "panel": sub_panel(wd("entry", "t2", 0, 0, 3, 1))},
        ],
    ),
    cols=14,
    rows=12,
)

ALL_IDS = [
    "go", "lbl", "out", "name", "chk", "cmb", "lst", "tbl", "memo", "bar", "rad", "num", "sld",
    "side", "inner", "deep", "deepbtn", "tabs", "t1", "t2",
]  # fmt: skip


@pytest.fixture
def ui(root):
    u = UI(root)
    widgets.build_panel(root, LAYOUT, CELL, u, types.SimpleNamespace())
    root.update_idletasks()
    return u


def state_of(ui, wid):
    """部品の Tk 上の状態（ttk は instate で調べる）"""
    t, w, _ = ui.items[wid]
    if t == "listbox":
        return str(w.listbox.cget("state"))
    if t == "table":
        return "disabled" if w.tree.instate(["disabled"]) else "normal"
    if t == "progress":
        return "disabled" if w.instate(["disabled"]) else "normal"
    if t == "radio":
        states = {str(b.cget("state")) for b in w.winfo_children()}
        assert len(states) == 1
        return states.pop()
    return str(w.cget("state"))


# --- enable / disable -----------------------------------------------------

LEAF_IDS = [i for i in ALL_IDS if i not in ("side", "deep", "tabs")]


@pytest.mark.parametrize("wid", LEAF_IDS)
def test_disable_and_enable_each_widget(ui, wid):
    before = state_of(ui, wid)
    ui.disable(wid)
    assert state_of(ui, wid) == "disabled"
    assert not ui.is_enabled(wid)
    ui.enable(wid)
    assert state_of(ui, wid) == before
    assert ui.is_enabled(wid)


def test_enable_with_false_disables(ui):
    ui.enable("go", False)
    assert not ui.is_enabled("go")
    ui.enable("go", True)
    assert ui.is_enabled("go")


def test_disable_list_of_ids(ui):
    ui.disable(["go", "name"])
    assert not ui.is_enabled("go") and not ui.is_enabled("name")
    assert ui.is_enabled("chk")


def test_disable_panel_disables_everything_inside(ui):
    ui.disable("side")
    for wid in ("side", "inner", "deep", "deepbtn"):
        assert not ui.is_enabled(wid)
    assert state_of(ui, "deepbtn") == "disabled"
    assert ui.is_enabled("go")
    ui.enable("side")
    assert all(ui.is_enabled(w) for w in ("side", "inner", "deep", "deepbtn"))
    assert state_of(ui, "inner") == "normal"


def test_disable_tabs_disables_every_tab(ui):
    ui.disable("tabs")
    assert state_of(ui, "t1") == "disabled" and state_of(ui, "t2") == "disabled"


def test_combobox_returns_to_readonly(ui):
    ui.disable("cmb")
    ui.enable("cmb")
    assert state_of(ui, "cmb") == "readonly"


def test_disabled_table_cannot_be_clicked_but_can_be_set(ui):
    ui.set_items("tbl", [["1", "a"], ["2", "b"]])
    ui.disable("tbl")
    assert str(ui.items["tbl"][1].tree.cget("selectmode")) == "none"
    ui.set("tbl", 1)
    assert ui.get("tbl") == ["2", "b"]
    ui.enable("tbl")
    assert str(ui.items["tbl"][1].tree.cget("selectmode")) == "browse"


def test_set_still_works_while_disabled(ui):
    ui.disable(LEAF_IDS)
    ui.set("name", "太郎")
    ui.set("memo", "一行目\n二行目")
    ui.set("lst", "y")
    ui.set("chk", True)
    ui.set("num", 3)
    ui.set("sld", 7)
    ui.set("rad", "下")
    assert ui.get("name") == "太郎"
    assert ui.get("memo") == "一行目\n二行目"
    assert ui.get("lst") == "y"
    assert ui.get("chk") is True
    assert ui.get("num") == 3
    assert ui.get("sld") == 7
    assert ui.get("rad") == "下"
    # 使えないまま
    assert state_of(ui, "memo") == "disabled" and state_of(ui, "lst") == "disabled"


def test_set_items_on_disabled_listbox_and_radio(ui):
    ui.disable(["lst", "rad"])
    ui.set_items("lst", ["p", "q", "r"])
    ui.set_items("rad", ["左", "中", "右"])
    assert ui.items_of("lst") == ["p", "q", "r"]
    assert state_of(ui, "lst") == "disabled"
    assert state_of(ui, "rad") == "disabled"  # 作り直した項目も押せない


def test_enable_unknown_id_is_error(ui):
    with pytest.raises(errors.UnknownIdError):
        ui.disable("nope")
    with pytest.raises(errors.UnknownIdError):
        ui.is_enabled("nope")


# --- show / hide ----------------------------------------------------------


def test_hide_and_show(ui, root):
    w = ui.outer["go"]
    info = w.place_info()
    ui.hide("go")
    assert w.place_info() == {}
    assert not ui.is_shown("go")
    ui.show("go")
    assert w.place_info() == info
    assert ui.is_shown("go")


def test_hide_text_hides_its_frame(ui):
    ui.hide("memo")
    assert ui.outer["memo"].place_info() == {}
    assert ui.items["memo"][1] is not ui.outer["memo"]  # Text の外側の枠ごと隠す


def test_show_with_false_hides(ui):
    ui.show(["go", "name"], False)
    assert not ui.is_shown("go") and not ui.is_shown("name")


def test_inside_of_hidden_panel_is_not_shown(ui):
    ui.hide("side")
    assert not ui.is_shown("side")
    assert not ui.is_shown("inner") and not ui.is_shown("deepbtn")
    assert ui.is_shown("go")


def test_hidden_widget_stays_hidden_when_relaid_out(ui):
    """伸びるパネルは大きさが変わるたびに _place で並べ直す。隠した部品は置かず、位置だけ覚える"""
    w = ui.outer["go"]
    ui.hide("go")
    widgets.build._place(w, (10, 20, 100, 40))
    assert w.place_info() == {}
    ui.show("go")
    info = w.place_info()
    assert (info["x"], info["y"], info["width"], info["height"]) == ("12", "22", "96", "36")


# --- focus ----------------------------------------------------------------


@pytest.fixture
def focused(monkeypatch):
    """focus_set を呼ばれたウィジェットを記録する
    （隠したウィンドウでは、Tk がフォーカスを持たないため）"""
    got = []
    monkeypatch.setattr(tk.Misc, "focus_set", lambda self: got.append(self))
    return got


@pytest.mark.parametrize(
    ("wid", "inner"),
    [("name", None), ("memo", None), ("lst", "listbox"), ("tbl", "tree"), ("num", None)],
)
def test_focus_moves_to_widget(ui, focused, wid, inner):
    ui.focus(wid)
    w = ui.items[wid][1]
    assert focused == [getattr(w, inner) if inner else w]


def test_focus_radio_moves_to_chosen_button(ui, focused):
    ui.set("rad", "下")
    ui.focus("rad")
    assert [b.cget("text") for b in focused] == ["下"]


def test_focus_inside_tab_opens_the_tab(ui, focused):
    nb = ui.items["tabs"][1]
    assert nb.index("current") == 0
    ui.focus("t2")
    assert nb.index("current") == 1
    assert focused == [ui.items["t2"][1]]


def test_focus_panel_is_error(ui):
    with pytest.raises(TypeError, match="パネル"):
        ui.focus("side")


# --- set_title ------------------------------------------------------------


def test_set_title(ui, root):
    ui.set_title("新しいタイトル")
    assert root.title() == "新しいタイトル"


def test_set_title_on_frame_does_nothing(root):
    frame = tk.Frame(root)
    UI(frame).set_title("x")  # エラーにならない
    assert root.title() != "x"


def scrollbars(w):
    """部品 w の中のスクロールバー（ttk.Scrollbar）"""
    return [c for c in w.winfo_children() if c.winfo_class() == "TScrollbar"]


@pytest.mark.parametrize(("wid", "count"), [("lst", 1), ("tbl", 2), ("memo", 1)])
def test_scrollbars_show_only_when_needed(ui, wid, count):
    """リスト・表・複数行入力のスクロールバーは、中身が入りきらないときだけ出る。
    （隠した画面では Tk が見えている範囲を知らせてこないので、知らせる関数を直接呼ぶ）"""
    t, w, _ = ui.items[wid]
    target = w.master if t == "text" else w
    inner = w.listbox if t == "listbox" else w.tree if t == "table" else w
    bars = scrollbars(target)
    assert len(bars) == count
    for name in ("yscrollcommand", "xscrollcommand")[:count]:
        bar = next(
            b
            for b in bars
            if str(b.cget("orient")) == ("vertical" if name[0] == "y" else "horizontal")
        )
        ui.root.tk.call(inner.cget(name), 0.0, 1.0)  # 全部見えている
        assert not bar.grid_info()
        ui.root.tk.call(inner.cget(name), 0.0, 0.5)  # 半分だけ見えている
        assert bar.grid_info() and bar.get() == (0.0, 0.5)


@pytest.mark.window
def test_real_scrollbars_follow_contents(root):
    """本物の画面で、中身の量に合わせてスクロールバーが出る・消える
    （画面に出すので、手元では流さず CI で）"""
    u = UI(root)
    layout = sub_panel(wd("listbox", "lst", 0, 0, 3, 3, "x,y"), wd("table", "tbl", 3, 0, 4, 3, "a"))
    widgets.build_panel(root, layout, CELL, u, types.SimpleNamespace())
    root.deiconify()
    lb_bar = scrollbars(u.items["lst"][1])[0]
    tb_bars = scrollbars(u.items["tbl"][1])
    root.update()
    assert not lb_bar.winfo_ismapped() and not any(b.winfo_ismapped() for b in tb_bars)
    u.set_items("lst", [str(i) for i in range(50)])
    u.set_items("tbl", [[str(i)] for i in range(50)])
    root.update()
    vertical = [b for b in tb_bars if str(b.cget("orient")) == "vertical"]
    assert lb_bar.winfo_ismapped() and vertical[0].winfo_ismapped()
    u.set_items("lst", ["x"])
    root.update()
    assert not lb_bar.winfo_ismapped()


@pytest.mark.parametrize(("align", "anchor"), [(None, "w"), ("center", "center"), ("right", "e")])
def test_label_and_display_align(root, align, anchor):
    u = UI(root)
    extra = {} if align is None else {"align": align}
    layout = sub_panel(
        wd("label", "l", 0, 0, 3, 1, "見出し", **extra), wd("display", "d", 3, 0, 3, 1, **extra)
    )
    widgets.build_panel(root, layout, CELL, u, types.SimpleNamespace())
    for wid in ("l", "d"):
        w = u.items[wid][1]
        assert (str(w.cget("anchor")), str(w.cget("justify"))) == (anchor, align or "left")
