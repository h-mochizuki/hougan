"""hougan で作り直しているエディタの画面（src/hougan/editor/ui/editor.json）のテスト"""

from pathlib import Path

import pytest

from hougan import core, menu, screen, widgets
from hougan.ui import UI

LAYOUT = str(
    Path(__file__).resolve().parent.parent / "src" / "hougan" / "editor" / "ui" / "editor.json"
)


def test_layout_and_handlers_have_no_problem():
    doc = core.load(LAYOUT)
    assert core.validate(doc) == []
    assert screen.check_handlers(screen.load_handlers(LAYOUT), doc) == []
    assert screen.check_handlers_file(core.handlers_path(LAYOUT), doc) == []


def test_palette_lists_every_widget_type():
    doc = core.load(LAYOUT)
    palette = next(w for w in core.all_widgets(doc["panel"]) if w["id"] == "palette")
    names = core.split_items(palette["text"])
    assert names[1:] == [core.WIDGET_TYPES[t][0] for t in core.ORDER]  # 先頭は「選択・移動」


@pytest.fixture
def editor(root, tmp_path):
    """エディタの画面を隠した root に組み立てて startup まで呼び、(ui, handlers) を返す。
    tmp_path に、パネル・タブ・表のあるレイアウト t.json を置いておく"""
    doc, h = core.load(LAYOUT), screen.load_handlers(LAYOUT)
    ui = UI(root, layout_path=LAYOUT)
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, h)
    menu.build_menubar(root, doc, ui, h)
    menu.build_popups(root, doc, ui, h)
    h.startup(ui)
    sample = core.new_doc()
    box = {"id": "box", "type": "panel", "text": "枠", "x": 0, "y": 0, "w": 6, "h": 4}
    box["panel"] = {
        "cols": 5,
        "rows": 3,
        "widgets": [
            {"id": "inner", "type": "button", "text": "中", "x": 0, "y": 0, "w": 3, "h": 1}
        ],
    }
    sample["panel"]["widgets"] += [
        box,
        {"id": "ok", "type": "button", "text": "OK", "x": 8, "y": 0, "w": 3, "h": 1},
        {"id": "tbl", "type": "table", "text": "a,b", "x": 8, "y": 2, "w": 6, "h": 4,
         "columns": [{"title": "a", "width": 2, "align": "right"}, "b"]},
    ]  # fmt: skip
    core.save(str(tmp_path / "t.json"), sample)
    return ui, h


def open_sample(ui, h, tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "ask_open_file", lambda **k: str(tmp_path / "t.json"))
    h.on_open(ui)


def click(ui, h, cx, cy, shift=False, double=False):
    """方眼のマス (cx, cy) の真ん中をクリックする"""
    cv = ui.canvas("grid")
    s = h.editor_draw.cell_px(ui, h.state.doc)
    cv.mouse = (cx * s + s // 2, cy * s + s // 2)
    cv.shift, cv.ctrl = shift, False
    (h.on_grid_double if double else h.on_grid)(ui)


def drawn_ids(ui):
    cv = ui.canvas("grid")
    return [t for i in cv.items("widget") for t in cv.tags_of(i) if t != "widget"]


def test_open_draws_widgets_and_sets_title(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    assert ui.root.title() == "方眼GUIエディタ - t.json"
    assert ui.get("crumb") == "画面"
    assert not ui.is_enabled("go_up")
    assert ui.get("panel_cols") == "24"


def test_click_selects_and_fills_the_side_panel(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    assert h.state.selection == ["ok"]
    assert (ui.get("prop_id"), ui.get("prop_text"), ui.get("prop_w")) == ("ok", "OK", "3")
    assert len(ui.canvas("grid").items("handle")) == 1  # 右下のつまみ
    click(ui, h, 9, 3, shift=True)  # Shift で足す
    assert h.state.selection == ["ok", "tbl"]
    assert ui.get("prop_id") == ""  # 2 つ選んでいるときは右の欄は空
    assert "2 個を選択中" in ui.get("status")
    assert ui.canvas("grid").items("handle") == []
    click(ui, h, 20, 10)  # 空いた所: 選択を外す
    assert h.state.selection == []


def test_table_columns_are_listed(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 3)
    assert ui.items_of("columns") == [["a", "2", "右"], ["b", "", "左"]]
    click(ui, h, 9, 0)
    assert ui.items_of("columns") == []


def test_double_click_enters_a_panel_and_go_up_returns(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 1, 1, double=True)
    assert drawn_ids(ui) == ["inner"]
    assert ui.get("crumb") == "画面  >  box"
    assert ui.is_enabled("go_up")
    assert ui.get("panel_cols") == "5"
    h.on_go_up(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    assert h.state.selection == ["box"]  # 中にいたパネルを選ぶ
    assert ui.get("inner_cols") == "5"


def test_enter_button_needs_a_panel(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    alerts = []
    monkeypatch.setattr(ui, "alert", lambda msg, *a, **k: alerts.append(msg))
    click(ui, h, 9, 0)
    h.on_btn_enter_inner(ui)
    assert alerts == ["パネルかタブを選んでください"]
    click(ui, h, 0, 0)
    h.on_btn_enter_inner(ui)
    assert drawn_ids(ui) == ["inner"]


def test_zoom(editor):
    ui, h = editor
    cv = ui.canvas("grid")
    h.on_zoom_in(ui)
    assert cv.zoom > 1
    assert "表示の倍率" in ui.get("status")
    h.on_zoom_auto(ui)
    assert cv.zoom == 1
    cv.mouse, cv.ctrl, cv.shift, cv.wheel = (10, 10), True, False, -1
    h.on_grid_wheel(ui)  # Ctrl+ホイールを手前へ: 縮小
    assert cv.zoom < 1


def test_palette_sets_the_tool(editor):
    ui, h = editor
    assert ui.get("palette") == "▶ 選択・移動"
    ui.set("palette", "ボタン")
    h.on_palette(ui)
    assert h.state.tool == "button"
    assert "ボタン: 最小" in ui.get("status")
    ui.set("palette", "▶ 選択・移動")
    h.on_palette(ui)
    assert h.state.tool is None


def test_startup_draws_an_empty_grid(root):
    doc, h = core.load(LAYOUT), screen.load_handlers(LAYOUT)
    ui = UI(root, layout_path=LAYOUT)
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, h)
    menu.build_menubar(root, doc, ui, h)
    menu.build_popups(root, doc, ui, h)
    h.startup(ui)
    empty = core.new_doc()["panel"]
    lines = [i for i in ui.canvas("grid").items() if ui.canvas("grid").kind(i) == "line"]
    assert len(lines) == (empty["cols"] - 1) + (empty["rows"] - 1)
