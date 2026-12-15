"""エディタのマウス操作（置く・動かす・大きさを変える・中に入る・右クリック）のテスト。
ウィンドウは表示せず、マウスのイベントの代わりに位置だけを持つ物を作って、押す・動かす・離すの処理を
直接呼ぶ。画面が無い環境ではスキップする。"""

import tkinter as tk
import types

import pytest

from hougan import core
from hougan.editor import app

PANEL_TOOL = 0  # 部品の一覧の先頭（▶ 選択・移動）


@pytest.fixture
def ed(monkeypatch, make_root):
    """方眼に button1（左上）だけがある、新しいレイアウトのエディタ"""
    root = make_root()
    root.withdraw()
    warnings = []
    monkeypatch.setattr(app.messagebox, "showwarning", lambda t, msg, **k: warnings.append(msg))
    e = app.Editor(root)
    e.warnings = warnings
    put(e, "button", 0, 0)
    e.refresh()
    yield e
    root.destroy()


def put(ed, type_, x, y, w=None, h=None, panel=None):
    """部品をレイアウトに直接置く（元に戻すの履歴には残さない）"""
    mw, mh = core.min_size(type_)
    wd = core.make_widget(ed.doc, type_, x, y, w or mw, h or mh)
    (panel or ed.doc["panel"])["widgets"].append(wd)
    return wd


def at(ed, cx, cy, fx=0.5, fy=0.5):
    """マス (cx, cy) の中（fx, fy はマスの中の割合）を指すマウスのイベント"""
    s = ed.grid.cell()
    return types.SimpleNamespace(x=int((cx + fx) * s), y=int((cy + fy) * s), x_root=0, y_root=0)


def drag(ed, start, end, grab=(0.5, 0.5)):
    """start のマスで押し、end のマスまで動かして離す"""
    ed.on_press(at(ed, *start, *grab))
    ed.on_motion(at(ed, *end))
    ed.on_release(at(ed, *end))


def choose(ed, type_):
    """左の部品の一覧で type_ を選ぶ"""
    ed.palette.selection_clear(0, "end")
    ed.palette.selection_set(core.ORDER.index(type_) + 1)
    # Tk は表示するまで部品の X のウィンドウを作らず、宛先の無いイベントは捨てられる。
    # winfo_id で、表示せずに X のウィンドウだけを作っておく
    ed.palette.winfo_id()
    ed.palette.event_generate("<<ListboxSelect>>")
    assert ed.tool == type_


def widget(ed, wid):
    return next(w for w in ed.cur_panel()["widgets"] if w["id"] == wid)


def rect(wd):
    return wd["x"], wd["y"], wd["w"], wd["h"]


def test_mouse_events_are_bound(ed):
    for seq in (
        "<ButtonPress-1>",
        "<B1-Motion>",
        "<ButtonRelease-1>",
        "<Double-Button-1>",
        "<Button-3>",
        "<Key-Left>",
    ):
        assert ed.canvas.bind(seq), seq


# --- 置く -----------------------------------------------------------------


def test_click_places_widget_of_min_size(ed):
    choose(ed, "label")
    drag(ed, (2, 3), (2, 3))
    wd = widget(ed, "label1")
    assert rect(wd) == (2, 3, *core.min_size("label"))
    assert ed.sel_id == "label1" and ed.vars["id"].get() == "label1"
    assert "label1 を置きました" in ed.msg.get()
    # 置いたら「選択・移動」に戻る
    assert ed.tool is None and ed.palette.curselection() == (PANEL_TOOL,)
    ed.undo()
    assert [w["id"] for w in ed.cur_panel()["widgets"]] == ["button1"]


def test_drag_places_widget_with_dragged_size(ed):
    choose(ed, "listbox")
    mw, mh = core.min_size("listbox")
    drag(ed, (10, 8), (10 - mw - 2, 8 - mh - 1))  # 左上へ向かってドラッグしてもよい
    assert rect(widget(ed, "listbox1")) == (10 - mw - 2, 8 - mh - 1, mw + 3, mh + 2)


def test_cannot_place_on_other_widget(ed):
    choose(ed, "label")
    drag(ed, (0, 0), (0, 0))
    assert [w["id"] for w in ed.cur_panel()["widgets"]] == ["button1"]
    assert "そこには置けません" in ed.msg.get()
    assert ed.tool == "label"  # 置けなかったら、続けて同じ部品を置ける
    assert not ed.history.undo_stack and not ed.dirty


def test_press_outside_panel_places_nothing(ed):
    choose(ed, "label")
    p = ed.cur_panel()
    drag(ed, (p["cols"] + 2, 0), (p["cols"] + 2, 0))
    assert [w["id"] for w in ed.cur_panel()["widgets"]] == ["button1"]
    assert not ed.history.undo_stack


def test_ghost_shows_while_dragging(ed):
    def ghost_color():
        items = ed.canvas.find_withtag("ghost")
        return ed.canvas.itemcget(items[0], "outline") if items else None

    choose(ed, "label")
    ed.on_press(at(ed, 5, 5))
    assert ed.ghost[4] is True and ghost_color() == "#1a7"  # 置ける: 緑
    ed.on_motion(at(ed, 0, 0))
    assert ed.ghost[4] is False and ghost_color() == "#d22"  # 重なる: 赤
    ed.on_release(at(ed, 0, 0))
    assert ed.ghost is None and ghost_color() is None


# --- 選ぶ・動かす・大きさを変える -------------------------------------------


def test_click_selects_and_click_on_empty_clears(ed):
    ed.on_press(at(ed, 0, 0))
    ed.on_motion(at(ed, 3, 3))
    ed.on_motion(at(ed, 0, 0))  # 元の位置に戻して離す
    ed.on_release(at(ed, 0, 0))
    assert ed.sel_id == "button1" and ed.vars["x"].get() == "0"
    assert not ed.history.undo_stack and not ed.dirty  # 位置が変わらなければ変更にならない
    ed.on_press(at(ed, 10, 10))
    ed.on_release(at(ed, 10, 10))
    assert ed.sel_id is None and ed.vars["id"].get() == ""


def test_drag_moves_widget_keeping_grab_point_and_can_undo(ed):
    w, h = core.min_size("button")
    drag(ed, (w - 1, 0), (w + 4, 2))  # 右端のマスをつかんで動かす
    assert rect(widget(ed, "button1")) == (5, 2, w, h)
    assert ed.dirty and ed.root.title().endswith(" *")
    ed.undo()
    assert rect(widget(ed, "button1")) == (0, 0, w, h)


def test_move_is_kept_inside_panel(ed):
    p = ed.cur_panel()
    w, h = core.min_size("button")
    drag(ed, (0, 0), (p["cols"] + 5, p["rows"] + 5))
    assert rect(widget(ed, "button1"))[:2] == (p["cols"] - w, p["rows"] - h)


def test_move_onto_other_widget_is_refused(ed):
    other = put(ed, "label", 8, 0)
    ed.refresh()
    drag(ed, (0, 0), (other["x"], 0))
    assert widget(ed, "button1")["x"] == 0
    assert "そこには置けません" in ed.msg.get()
    assert not ed.history.undo_stack


def test_resize_with_handle(ed):
    w, h = core.min_size("button")
    ed.on_press(at(ed, 0, 0))  # まず選ぶ（つまみは選んだ部品にだけ出る）
    ed.on_release(at(ed, 0, 0))
    drag(ed, (w - 1, h - 1), (w + 2, h + 1), grab=(0.95, 0.95))
    assert rect(widget(ed, "button1")) == (0, 0, w + 3, h + 2)
    drag(ed, (w + 2, h + 1), (0, 0), grab=(0.95, 0.95))  # 最小より小さくはならない
    assert rect(widget(ed, "button1")) == (0, 0, w, h)
    assert len(ed.history.undo_stack) == 2


def test_handle_only_for_selected_widget(ed):
    w, h = core.min_size("button")
    ed.sel_id = None
    drag(ed, (w - 1, h - 1), (w + 2, h + 1), grab=(0.95, 0.95))
    assert rect(widget(ed, "button1"))[2:] == (w, h)  # 選んでいなければ、動かすことになる


def test_mouse_works_when_zoomed(ed):
    ed.set_zoom(2.0)
    w, h = core.min_size("button")
    drag(ed, (0, 0), (3, 4))
    assert rect(widget(ed, "button1")) == (3, 4, w, h)


# --- キー -----------------------------------------------------------------


def test_arrow_keys_nudge_selected_widget(ed):
    ed.sel_id = "button1"
    assert ed.nudge(1, 0) == "break"  # 方眼のスクロールは起こさない
    assert widget(ed, "button1")["x"] == 1
    ed.nudge(0, -1)  # パネルの外へは動かない
    assert widget(ed, "button1")["y"] == 0
    assert len(ed.history.undo_stack) == 1


# --- パネルの中に入る ------------------------------------------------------


def test_double_click_enters_panel_and_places_inside(ed):
    panel = put(ed, "panel", 0, 4, 8, 6)
    ed.refresh()
    ed.on_double(at(ed, 1, 5))
    assert ed.stack == [(panel["id"], 0)]
    assert ed.crumb.cget("text") == f"画面  >  {panel['id']}"
    assert ed.up_btn.cget("state") == "normal"
    choose(ed, "label")
    drag(ed, (0, 0), (0, 0))  # 中のパネルの左上（外の button1 とは重ならない）
    assert [w["id"] for w in panel["panel"]["widgets"]] == ["label1"]
    ed.go_up()
    assert ed.stack == [] and ed.sel_id == panel["id"]


def test_double_click_on_other_widget_does_nothing(ed):
    ed.on_double(at(ed, 0, 0))
    assert ed.stack == [] and not ed.warnings


# --- 右クリック -------------------------------------------------------------


@pytest.fixture
def popups(monkeypatch):
    """右クリックのメニューを、画面に出さずに記録する"""
    shown = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda menu, x, y, entry="": shown.append(menu))
    return shown


def test_right_click_menu_toggles_grow(ed, popups):
    ed.on_context(at(ed, 3, 2))
    (menu,) = popups
    labels = [menu.entrycget(i, "label") for i in range(menu.index("end") + 1)]
    assert labels == ["列 3 を伸ばす", "行 2 を伸ばす"]
    menu.invoke(0)
    assert ed.doc["panel"]["grow_cols"] == [3]
    ed.on_context(at(ed, 3, 2))
    assert popups[1].grow_vars[0].get() is True  # 次に開くと、チェックが付いている
    popups[1].invoke(0)
    assert "grow_cols" not in ed.doc["panel"]


def test_right_click_outside_panel_shows_no_menu(ed, popups):
    p = ed.cur_panel()
    ed.on_context(at(ed, p["cols"] + 1, 0))
    assert popups == []
