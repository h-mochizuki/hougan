"""hougan.editor のテスト（動作のひな形づくり）。画面が無い環境ではスキップする。"""

import json
import shutil
import types
from pathlib import Path

import pytest

from hougan import core, screen
from hougan.editor import app as editor
from hougan.editor import model

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    root = make_root()
    root.withdraw()
    warnings = []
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda t, msg, **k: warnings.append(msg))
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "windows.json", layout)
    e = editor.Editor(root, str(layout))
    e.warnings = warnings
    yield e
    root.destroy()


def test_write_handlers_for_selected_widget(ed, tmp_path):
    ed.sel_id = "greet"
    ed.write_handlers()

    path = tmp_path / "sample_handlers.py"
    assert "def on_greet(ui):" in path.read_text(encoding="utf-8")
    assert "on_greet を追加しました" in ed.msg.get()

    ed.write_handlers()  # 2回目は追加しない
    assert path.read_text(encoding="utf-8").count("def on_greet(") == 1
    assert "既にあります" in ed.msg.get()


def test_write_handlers_rejects_widget_without_event(ed, tmp_path):
    ed.sel_id = "result"  # 表示欄
    ed.write_handlers()
    assert ed.warnings and "動作がありません" in ed.warnings[0]
    assert not (tmp_path / "sample_handlers.py").exists()


def test_write_handlers_for_every_widget_then_runner_finds_no_problem(ed, tmp_path):
    ed.write_handlers(every=True)

    layout = str(tmp_path / "sample.json")
    mod = screen.load_handlers(layout, None)
    names = sorted(n for n in vars(mod) if n.startswith("on_"))
    # トップのボタン等に加え、パネルやタブの中の部品の分も作られる
    assert {"on_greet", "on_loud", "on_name", "on_add", "on_items", "on_far", "on_sb1"} <= set(
        names
    )
    assert "on_result" not in names  # 表示欄は対象外
    assert screen.check_handlers(mod, editor.core.load(layout)) == []


def ids(ed):
    return [w["id"] for w in ed.cur_panel()["widgets"]]


def test_duplicate_then_undo_and_redo(ed):
    ed.sel_id = "greet"
    ed.duplicate_selected()

    assert "greet2" in ids(ed)
    assert ed.sel_id == "greet2"  # 複製が選ばれた状態になる
    assert "greet2 として複製しました" in ed.msg.get()

    ed.undo()
    assert "greet2" not in ids(ed)
    ed.redo()
    assert "greet2" in ids(ed)
    ed.redo()
    assert ed.msg.get() == "これ以上やり直せません"


def test_new_change_clears_redo(ed):
    ed.sel_id = "greet"
    ed.duplicate_selected()
    ed.undo()
    ed.sel_id = "greet"
    ed.delete_selected()  # 新しい変更
    ed.redo()
    assert ed.msg.get() == "これ以上やり直せません"
    assert "greet" not in ids(ed)


def test_duplicate_without_selection(ed):
    ed.sel_id = None
    ed.duplicate_selected()
    assert ed.msg.get() == "複製する部品を選んでください"
    assert ed.history.undo_stack == []


# --- id を変えたときの handlers の書き換え --------------------------------


def rename(ed, old, new, answer, monkeypatch):
    asked = []
    monkeypatch.setattr(
        editor.messagebox, "askyesno", lambda t, msg, **k: asked.append(msg) or answer
    )
    ed.sel_id = old
    ed.update_props()
    ed.vars["id"].set(new)
    ed.apply_props()
    return asked


def write_handlers(tmp_path, src):
    path = tmp_path / "sample_handlers.py"
    path.write_text(src, encoding="utf-8")
    return path


def test_rename_id_updates_handlers_when_confirmed(ed, tmp_path, monkeypatch):
    path = write_handlers(tmp_path, 'def on_greet(ui):\n    ui.set("result", ui.get("name"))\n')

    asked = rename(ed, "greet", "hello", True, monkeypatch)

    assert len(asked) == 1 and "関数名 on_greet（呼び出しを含む）: 1 か所" in asked[0]
    assert path.read_text(encoding="utf-8").startswith("def on_hello(ui):")
    assert "書き換えました" in ed.msg.get()
    assert "hello" in [w["id"] for w in ed.cur_panel()["widgets"]]


def test_rename_id_keeps_handlers_when_declined(ed, tmp_path, monkeypatch):
    src = "def on_greet(ui):\n    pass\n"
    path = write_handlers(tmp_path, src)
    rename(ed, "greet", "hello", False, monkeypatch)
    assert path.read_text(encoding="utf-8") == src
    assert "書き換えませんでした" in ed.msg.get()


def test_rename_id_of_display_updates_ui_calls(ed, tmp_path, monkeypatch):
    path = write_handlers(tmp_path, 'def on_greet(ui):\n    ui.set("result", "x")\n')
    asked = rename(ed, "result", "message", True, monkeypatch)
    assert "id: 1 か所" in asked[0]
    assert 'ui.set("message", "x")' in path.read_text(encoding="utf-8")


def test_rename_id_conflict_is_not_rewritten(ed, tmp_path, monkeypatch):
    src = "def on_greet(ui):\n    pass\n\n\ndef on_hello(ui):\n    pass\n"
    path = write_handlers(tmp_path, src)
    asked = rename(ed, "greet", "hello", True, monkeypatch)
    assert asked == []  # 聞かずに知らせる
    assert ed.warnings and "既にあるため" in ed.warnings[0]
    assert path.read_text(encoding="utf-8") == src


def test_rename_id_without_handlers_file_asks_nothing(ed, tmp_path, monkeypatch):
    asked = rename(ed, "greet", "hello", True, monkeypatch)
    assert asked == []
    assert not (tmp_path / "sample_handlers.py").exists()


# --- 伸びる列・行 ---------------------------------------------------------


@pytest.fixture
def no_grow(ed):
    """伸びる列・行の無い状態から始める（サンプルの内容に左右されないように）"""
    for axis in ("cols", "rows"):
        core.set_grow(ed.doc["panel"], axis, [])
    ed.refresh()
    return ed


def test_toggle_grow_marks_panel_and_can_undo(no_grow):
    ed = no_grow
    ed.toggle_grow("cols", 3)
    assert ed.doc["panel"]["grow_cols"] == [3]
    assert "列 3 を伸ばす設定にしました" in ed.msg.get()
    assert ed.vars["pgcols"].get() == "3"
    ed.undo()
    assert "grow_cols" not in ed.doc["panel"]


def test_apply_panel_size_sets_grow(no_grow):
    ed = no_grow
    ed.vars["pgcols"].set("2, 5")
    ed.vars["pgrows"].set("")
    ed.apply_panel_size()
    assert ed.doc["panel"]["grow_cols"] == [2, 5]
    assert "grow_rows" not in ed.doc["panel"]


@pytest.mark.parametrize("text", ["a", "999"])
def test_apply_panel_size_rejects_bad_grow(no_grow, text):
    ed = no_grow
    ed.vars["pgcols"].set(text)
    ed.apply_panel_size()
    assert "grow_cols" not in ed.doc["panel"]
    assert ed.warnings and "伸びる列" in ed.warnings[0]


def test_grow_mark_shows_which_widgets_stretch(ed):
    p = ed.doc["panel"]
    tabs = next(w for w in p["widgets"] if w["type"] == "tabs")
    button = next(w for w in p["widgets"] if w["type"] == "button")
    core.set_grow(p, "cols", [tabs["x"]])
    core.set_grow(p, "rows", [tabs["y"]])
    assert model.grow_mark(p, tabs) == "⤡"
    core.set_grow(p, "cols", [])
    core.set_grow(p, "rows", [button["y"]])
    assert model.grow_mark(p, button) == ""  # ボタンは縦に伸びない


def test_table_can_be_placed_and_gets_stub(ed, tmp_path):
    ed.doc = core.new_doc()
    ed.doc["panel"]["widgets"].append(core.make_widget(ed.doc, "table", 0, 0, 4, 3))
    ed.refresh()  # 描けること
    ed.sel_id = "table1"
    ed.write_handlers()
    src = (tmp_path / "sample_handlers.py").read_text(encoding="utf-8")
    assert "def on_table1(ui):" in src and "行が選ばれたとき" in src


# --- 表示の倍率 -----------------------------------------------------------


def test_zoom_changes_only_the_view(ed):
    cell = ed.doc["cell"]
    assert ed.grid.zoom_factor() == 1.0 and ed.grid.cell() == cell  # テストでは HOUGAN_SCALE=1
    before = json.dumps(ed.doc)
    ed.step_zoom(1)
    assert ed.grid.zoom == 1.25 and ed.grid.cell() == round(cell * 1.25)
    assert "表示の倍率: 125%" in ed.msg.get()
    assert json.dumps(ed.doc) == before and not ed.history.undo_stack  # レイアウトは変わらない
    ed.set_zoom(2.0)
    ed.step_zoom(1)
    assert ed.grid.zoom == 2.5
    ed.set_zoom(3.0)
    ed.step_zoom(1)  # いちばん大きい段階より上には行かない
    assert ed.grid.zoom == 3.0
    ed.set_zoom(None)
    assert ed.grid.cell() == cell


def test_zoomed_click_hits_same_cell(ed):
    ed.set_zoom(2.0)
    wd = ed.doc["panel"]["widgets"][0]
    s = ed.grid.cell()
    ev = types.SimpleNamespace(x=wd["x"] * s + s // 2, y=wd["y"] * s + s // 2)
    assert ed.grid.pos(ev)[2:] == (wd["x"], wd["y"])
    assert model.hit(ed.cur_panel(), *ed.grid.pos(ev)[2:]) is wd


def test_zoom_scales_canvas_font(ed):
    base = ed.grid.base_font_size
    ed.set_zoom(2.0)
    assert ed.grid.font.cget("size") == base * 2
    ed.set_zoom(None)
    assert ed.grid.font.cget("size") == base


def test_auto_zoom_follows_env(ed, monkeypatch):
    monkeypatch.setenv(core.SCALE_ENV, "1.5")
    assert ed.grid.find_auto_zoom() == 1.5
    monkeypatch.setenv(core.SCALE_ENV, "auto")
    monkeypatch.setattr(ed.canvas, "winfo_fpixels", lambda _: 144.0)
    assert ed.grid.find_auto_zoom() == 1.5


@pytest.mark.window
def test_ctrl_wheel_zooms(ed):
    ed.root.deiconify()  # 表示していない画面には、マウスのイベントが届かない
    ed.root.update()
    ed.canvas.event_generate("<Control-MouseWheel>", delta=120)
    assert ed.grid.zoom == 1.25
    ed.canvas.event_generate("<Control-MouseWheel>", delta=-120)
    assert ed.grid.zoom == 1.0


def test_zoom_keys_are_bound(ed):
    for key in ("<Control-plus>", "<Control-equal>", "<Control-minus>", "<Control-0>"):
        assert ed.root.bind(key), key


def test_align_selected_and_undo(ed):
    ed.new()
    p = ed.cur_panel()
    p["widgets"] += [
        core.make_widget(ed.doc, "button", 2, 0, 2, 1),
        core.make_widget(ed.doc, "label", 5, 2, 3, 1),
    ]
    ed.selection = ["button1", "label1"]
    ed.align_selected("left")
    assert [(w["x"], w["y"]) for w in p["widgets"]] == [(2, 0), (2, 2)]
    assert "2 個を「左端をそろえる」でそろえました" in ed.msg.get()
    assert ed.dirty

    ed.align_selected("left")
    assert ed.msg.get() == "もうそろっています"

    ed.undo()
    assert [(w["x"], w["y"]) for w in ed.cur_panel()["widgets"]] == [(2, 0), (5, 2)]


def test_align_selected_problem_changes_nothing(ed):
    ed.new()
    ed.cur_panel()["widgets"].append(core.make_widget(ed.doc, "button", 2, 0, 2, 1))
    ed.selection = ["button1"]
    before = json.dumps(ed.doc)
    ed.align_selected("top")
    assert "2 個以上" in ed.msg.get()
    assert json.dumps(ed.doc) == before
    assert not ed.history.undo_stack


def test_align_menu(ed):
    bar = ed.root.nametowidget(ed.root["menu"])
    # Windows の Tk では、メニューバーの先頭に名前の無い切り離し線（tearoff）が入るので、
    # 名前を持つ cascade の項目だけを見る
    cascades = {
        bar.entrycget(i, "label"): bar.entrycget(i, "menu")
        for i in range(bar.index("end") + 1)
        if bar.type(i) == "cascade"
    }
    assert "整列" in cascades
    sub = bar.nametowidget(cascades["整列"])
    commands = [i for i in range(sub.index("end") + 1) if sub.type(i) == "command"]
    items = [sub.entrycget(i, "label") for i in commands]
    assert items == [name for name, _ in model.ALIGNS.values()]


def test_save_warns_duplicate_id_once(ed, tmp_path):
    p = ed.cur_panel()
    dup = dict(p["widgets"][0])
    p["widgets"].append(dup)  # JSON を手で書き換えたときのような、同じ id の部品
    ed.save()
    assert ed.warnings and "保存しました。ただし" in ed.warnings[0]
    assert f"id '{dup['id']}' が重複しています" in ed.warnings[0]
    assert "問題が" in ed.msg.get()
    saved = json.loads((tmp_path / "sample.json").read_text(encoding="utf-8"))
    assert saved == ed.doc  # 問題があっても保存はする

    ed.warnings.clear()
    ed.save()  # 同じ問題は、ダイアログで出し直さない
    assert ed.warnings == []
    assert "問題が" in ed.msg.get()


def test_save_warns_unused_handler(ed, tmp_path):
    handlers = tmp_path / "sample_handlers.py"
    handlers.write_text("def on_greet(ui): pass\ndef on_gret(ui): pass\n", encoding="utf-8")
    ed.save()
    assert ed.warnings and "on_gret: id 'gret' の部品がレイアウトにありません" in ed.warnings[0]

    ed.warnings.clear()
    handlers.write_text("def on_greet(ui): pass\n", encoding="utf-8")
    ed.save()
    assert ed.warnings == []
    assert ed.msg.get().startswith("保存しました: ")


def test_save_without_problem_shows_no_dialog(ed):
    ed.save()
    assert ed.warnings == []
    assert ed.msg.get().startswith("保存しました: ")


def tab_editor(ed):
    ed.new()
    p = ed.cur_panel()
    # 置いた順: entry1, label1, button1, entry2（id は 1 つ置くごとに付く）
    placed = (("entry", 0, 2, 3), ("label", 0, 0, 2), ("button", 0, 4, 2), ("entry", 4, 0, 3))
    for t, x, y, w in placed:
        p["widgets"].append(core.make_widget(ed.doc, t, x, y, w, 1))
    return p


def test_grid_lines_are_drawn_over_widgets(ed):
    """部品の上にも、部品の色を少し暗くした方眼の線を、枠の内側にだけ描く（文字はその上）"""
    from hougan.editor import grid

    assert grid.shade("#ffffff") == grid.LINE  # 白い部品の上は、外の方眼と同じ色
    assert grid.shade("#cfe3ff") == "#b7c9e2"
    p = ed.cur_panel()
    p["widgets"] = [core.make_widget(ed.doc, "listbox", 1, 1, 4, 3)]
    wd = p["widgets"][0]
    assert (wd["w"], wd["h"]) == (4, 3)
    ed.selection = []
    ed.refresh()
    c, s = ed.grid.canvas, ed.grid.cell()
    lines = c.find_withtag("cell_line")
    assert len(lines) == 3 + 2  # 4 マス × 3 マスの部品の中の、縦 3 本・横 2 本
    assert {c.itemcget(i, "fill") for i in lines} == {grid.shade(grid.COLORS["listbox"])}
    x0, y0, x1, y1 = wd["x"] * s, wd["y"] * s, (wd["x"] + 4) * s, (wd["y"] + 3) * s
    for i in lines:
        lx0, ly0, lx1, ly1 = c.coords(i)
        assert x0 < lx0 <= lx1 < x1 and y0 < ly0 <= ly1 < y1  # 部品の枠の内側だけ
    items = c.find_all()
    rect = next(
        i
        for i in items
        if c.type(i) == "rectangle" and c.itemcget(i, "fill") == grid.COLORS["listbox"]
    )
    text = next(i for i in items if c.type(i) == "text" and wd["id"] in c.itemcget(i, "text"))
    assert items.index(rect) < min(items.index(i) for i in lines) and max(
        items.index(i) for i in lines
    ) < items.index(text)  # 部品の四角 → 方眼の線 → 文字 の順に重ねる

    ed.selection = [wd["id"]]  # 選ぶと枠が太くなるので、線はその分だけ内側から
    ed.refresh()
    lx0, ly0, lx1, ly1 = c.coords(ed.grid.canvas.find_withtag("cell_line")[0])
    assert ly0 == y0 + 3 and ly1 == y1 - 3


def canvas_texts(ed):
    c = ed.grid.canvas
    return [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"]


def test_tab_order_reorder_shows_numbers_and_undo(ed):
    p = tab_editor(ed)
    assert not ed.show_tab.get()
    ed.selection = ["entry2"]
    ed.reorder_tab("first")
    assert [wd["id"] for wd in p["widgets"]] == ["entry2", "label1", "entry1", "button1"]
    assert ed.show_tab.get()  # 順番を変えたら番号を出す
    assert {"1", "2", "3"} <= set(canvas_texts(ed))
    assert ed.msg.get() == "entry2 は Tab で 1 番目です"

    ed.reorder_tab("first")
    assert "これ以上動かせません" in ed.msg.get()

    ed.undo()
    assert [wd["id"] for wd in ed.cur_panel()["widgets"]] == [
        "entry1", "label1", "button1", "entry2",
    ]  # fmt: skip


def test_tab_order_sort_by_position(ed):
    p = tab_editor(ed)
    ed.sort_tab()
    assert [wd["id"] for wd in p["widgets"]] == ["entry2", "label1", "entry1", "button1"]
    assert "位置の順に並べ直しました" in ed.msg.get()
    ed.sort_tab()
    assert ed.msg.get() == "Tab の順番は変わりません"


def test_tab_order_needs_focusable_selection(ed):
    tab_editor(ed)
    ed.selection = ["label1"]
    ed.reorder_tab("first")
    assert "Tab キーで止まる部品" in ed.msg.get()
    assert not ed.history.undo_stack


def test_tab_numbers_hidden_by_default(ed):
    tab_editor(ed)
    ed.redraw()
    assert "1" not in canvas_texts(ed)


def test_write_handlers_for_custom_and_save_warns_missing_build(ed, tmp_path):
    ed.new()
    ed.path = str(tmp_path / "screen.json")
    wd = core.make_widget(ed.doc, "custom", 0, 0, 3, 3)
    ed.cur_panel()["widgets"].append(wd)
    ed.save()
    assert ed.warnings and "build_custom1(ui, frame) がありません" in ed.warnings[0]

    ed.warnings.clear()
    ed.sel_id = "custom1"
    ed.write_handlers()
    src = (tmp_path / "screen_handlers.py").read_text(encoding="utf-8")
    assert "def build_custom1(ui, frame):" in src
    assert "build_custom1 を追加しました" in ed.msg.get()
    ed.save()
    assert ed.warnings == []
    assert ed.msg.get().startswith("保存しました: ")


def test_panel_title_is_shown_on_the_grid(ed):
    ed.new()
    p = ed.cur_panel()
    box = core.make_widget(ed.doc, "panel", 0, 0, 4, 3)
    p["widgets"].append(box)
    ed.redraw()
    assert "パネル\n[panel1]" in canvas_texts(ed)  # 見出しが無ければ、種類の名前
    box["text"] = "選択中の部品"
    ed.redraw()
    assert "選択中の部品\n[panel1]" in canvas_texts(ed)


def test_align_of_label_and_display(ed):
    """ラベル・表示欄は、右の欄の「寄せ方」で文字の寄せ方を決められる（左なら書かない）"""
    find = lambda wid: next(w for w in core.all_widgets(ed.doc["panel"]) if w["id"] == wid)  # noqa: E731
    ed.sel_id = "lbl_name"
    ed.update_props()
    assert str(ed.align_box.cget("state")) == "readonly" and ed.vars["align"].get() == "左"
    ed.vars["align"].set("右")
    ed.apply_props()
    assert find("lbl_name")["align"] == "right"
    ed.vars["align"].set("左")
    ed.apply_props()
    assert "align" not in find("lbl_name")
    ed.sel_id = "greet"  # ボタンには使えない
    ed.update_props()
    assert str(ed.align_box.cget("state")) == "disabled" and ed.vars["align"].get() == ""
