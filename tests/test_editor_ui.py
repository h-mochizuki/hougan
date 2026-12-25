"""hougan で作り直しているエディタの画面（src/hougan/editor/ui/editor.json）のテスト"""

import tkinter as tk
from pathlib import Path

import pytest

from hougan import core, look, menu, screen, widget_types, widgets
from hougan import ui as ui_module
from hougan.editor import model
from hougan.editor.ui import editor_draw
from hougan.ui import UI
from hougan.widget_types import Prop, WidgetType

LAYOUT = str(
    Path(__file__).resolve().parent.parent / "src" / "hougan" / "editor" / "ui" / "editor.json"
)


PARTS = [
    "editor_grid",
    "editor_palette",
    "editor_props",
    "editor_columns",
    "editor_inner",
    "editor_panel",
]


@pytest.mark.parametrize("name", ["editor", "menu_dialog", "check_dialog", "props_dialog", *PARTS])
def test_layout_and_handlers_have_no_problem(name):
    path = str(Path(LAYOUT).with_name(name + ".json"))
    doc = core.load(path)
    assert screen.layout_problems(path, doc) == []  # 「問題を調べる」と同じ
    # 開いたときに知らせるもの（読み込んだ handlers で調べる）
    assert screen.layout_problems(path, doc, handlers=screen.load_handlers(path), deep=False) == []


def test_palette_lists_every_widget_type_by_group(editor):
    """部品の一覧は、先頭に「選択・移動」、続けて宣言の分類ごとに、すべての部品の種類"""
    ui, h = editor
    items = palette_shown(ui)
    assert items[0] == "▶ 選択・移動"
    groups = [g for g, _ in items[1:]]
    assert groups == [g for g in widget_types.GROUPS if g in groups]  # 分類は組み込みの順
    shown = [name for _, names in items[1:] for name in names]
    assert sorted(shown) == sorted(core.WIDGET_TYPES[t][0] for t in core.ORDER)
    assert (
        "入力",
        ["入力欄", "チェック", "選択肢", "複数行入力", "ラジオ", "数値入力", "スライダー"],
    ) in items
    assert part_of(ui, "palette").tree("palette").is_open(["入力"])  # 分類は開いておく


def test_palette_shows_a_type_added_by_an_app(root, monkeypatch):
    """アプリが宣言した部品の種類も、その分類（新しい分類なら後ろ）に出て、選んで置ける"""
    from hougan.widget_types import WidgetType

    widget_types.register(WidgetType("demo.stamp", "はんこ", "試しの分類", (2, 2)))
    try:
        ui, h = build_editor(root)
        h.startup(ui)
        assert palette_shown(ui)[-1] == ("試しの分類", ["はんこ"])
        pick(ui, "demo.stamp")
        assert h.state.tool == "demo.stamp" and "はんこ: 最小 2×2" in ui.get("status")
    finally:
        widget_types.unregister("demo.stamp")


def grid_of(ui):
    """方眼のパーツ（editor_grid.json）の ui"""
    return part_of(ui, "grid")


def part_of(ui, wid):
    """右の欄・部品の一覧の欄 wid がある、パーツの ui"""
    return next(p for p in ui.parts().values() if wid in p.items)


def palette_shown(ui):
    """部品の一覧の見えている文字: ["▶ 選択・移動", (分類, [部品, ...]), ...]"""
    return [
        (i["text"], [c["text"] for c in i["children"]]) if i.get("children") else i["text"]
        for i in part_of(ui, "palette").items_of("palette")
    ]


def pick(ui, type_name):
    """部品の一覧で、種類 type_name の項目（"" なら「選択・移動」）を選ぶ"""
    for item in part_of(ui, "palette").items_of("palette"):
        children = item.get("children") or [item]
        for c in children:
            if c.get("value") == type_name:
                path = [item["text"], c["text"]] if item.get("children") else [c["text"]]
                part_of(ui, "palette").tree("palette").select(path)
                ui.part("palette_box").call("on_palette")
                return
    raise AssertionError(type_name)


def value(ui, wid):
    return part_of(ui, wid).get(wid)


def put(ui, wid, v):
    part_of(ui, wid).set(wid, v)


def build_editor(root):
    """エディタの画面を隠した root に組み立てる（startup の前まで）。(ui, handlers) を返す"""
    doc, h = core.load(LAYOUT), screen.load_handlers(LAYOUT)
    ui = UI(root, layout_path=LAYOUT)
    ui._handlers, ui._cell, ui._scale = h, doc["cell"], 1
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, h)
    menu.build_menubar(root, doc, ui, h)
    menu.build_popups(root, doc, ui, h)
    screen.open_parts(ui)  # 右の欄・部品の一覧（別のファイルのパーツ）
    return ui, h


@pytest.fixture
def editor(root, tmp_path):
    """エディタの画面を隠した root に組み立てて startup まで呼び、(ui, handlers) を返す。
    tmp_path に、パネル・タブ・表のあるレイアウト t.json を置いておく"""
    ui, h = build_editor(root)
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


def test_opens_the_layout_given_in_data(root, tmp_path, editor):
    """hougan edit --new レイアウト.json: 起動したときに、渡されたレイアウトを開く"""
    ui, h = editor
    ui.data = {"path": str(tmp_path / "t.json")}
    h.startup(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    assert ui.root.title() == "方眼GUIエディタ - t.json"


def open_sample(ui, h, tmp_path, monkeypatch):
    monkeypatch.setattr(ui, "ask_open_file", lambda **k: str(tmp_path / "t.json"))
    h.on_open(ui)


def click(ui, h, cx, cy, shift=False, double=False):
    """方眼のマス (cx, cy) の真ん中をクリックする"""
    cv = grid_of(ui).canvas("grid")
    s = editor_draw.cell_px(ui, h.state.doc)
    cv.mouse = (cx * s + s // 2, cy * s + s // 2)
    cv.shift, cv.ctrl = shift, False
    grid_of(ui).call("on_grid_double" if double else "on_grid")


def drawn_ids(ui):
    cv = grid_of(ui).canvas("grid")
    return [t for i in cv.items("widget") for t in cv.tags_of(i) if t != "widget"]


def test_open_draws_widgets_and_sets_title(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    assert ui.root.title() == "方眼GUIエディタ - t.json"
    assert ui.get("crumb") == "画面"
    assert not ui.is_enabled("go_up")
    assert value(ui, "panel_cols") == "24"


def test_click_selects_and_fills_the_side_panel(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    assert h.state.selection == ["ok"]
    assert (
        value(ui, "prop_id"),
        value(ui, "prop_text"),
        value(ui, "prop_w"),
    ) == ("ok", "OK", "3")
    assert len(grid_of(ui).canvas("grid").items("handle")) == 1  # 右下のつまみ
    click(ui, h, 9, 3, shift=True)  # Shift で足す
    assert h.state.selection == ["ok", "tbl"]
    assert value(ui, "prop_id") == ""  # 2 つ選んでいるときは右の欄は空
    assert "2 個を選択中" in ui.get("status")
    assert grid_of(ui).canvas("grid").items("handle") == []
    click(ui, h, 20, 10)  # 空いた所: 選択を外す
    assert h.state.selection == []


def test_table_columns_are_listed(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 3)
    assert part_of(ui, "columns").items_of("columns") == [["a", "2", "右"], ["b", "", "左"]]
    click(ui, h, 9, 0)
    assert part_of(ui, "columns").items_of("columns") == []


def test_double_click_enters_a_panel_and_go_up_returns(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 1, 1, double=True)
    assert drawn_ids(ui) == ["inner"]
    assert ui.get("crumb") == "画面  >  box"
    assert ui.is_enabled("go_up")
    assert value(ui, "panel_cols") == "5"
    h.on_go_up(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    assert h.state.selection == ["box"]  # 中にいたパネルを選ぶ
    assert value(ui, "inner_cols") == "5"


def test_enter_button_needs_a_panel(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    alerts = []
    monkeypatch.setattr(ui, "alert", lambda msg, *a, **k: alerts.append(msg))
    click(ui, h, 9, 0)
    ui.part("inner_box").call("on_btn_enter_inner")
    assert alerts == ["パネルかタブを選んでください"]
    click(ui, h, 0, 0)
    ui.part("inner_box").call("on_btn_enter_inner")
    assert drawn_ids(ui) == ["inner"]


def drag(ui, h, start, end, shift=False, handle=False):
    """方眼をマス start から end までドラッグする（handle: 選んでいる部品の右下のつまみから）"""
    cv = grid_of(ui).canvas("grid")
    s = editor_draw.cell_px(ui, h.state.doc)
    cv.shift, cv.ctrl = shift, False
    if handle:
        wd = h.state.widget()
        cv.mouse = ((wd["x"] + wd["w"]) * s - 2, (wd["y"] + wd["h"]) * s - 2)
    else:
        cv.mouse = (start[0] * s + s // 2, start[1] * s + s // 2)
    grid_of(ui).call("on_grid")
    cv.mouse = (end[0] * s + s // 2, end[1] * s + s // 2)
    grid_of(ui).call("on_grid_drag")
    ghosts = [cv.style(i) for i in cv.items("ghost")]
    grid_of(ui).call("on_grid_release")
    return ghosts


def rect_of(h, wid):
    wd = model.find(h.state.panel(), wid)
    return wd["x"], wd["y"], wd["w"], wd["h"]


def test_place_a_widget_by_dragging(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    pick(ui, "button")  # ボタン
    ghosts = drag(ui, h, (2, 8), (6, 9))
    assert ghosts[0]["dash"] == (4, 3) and ghosts[0]["color"] == "#1a7"  # 置ける: 緑の破線
    assert h.state.selection == ["button1"]
    assert rect_of(h, "button1") == (2, 8, 5, 2)
    assert "button1 を置きました" in ui.get("status")
    assert value(ui, "palette") == "▶ 選択・移動" and h.state.tool is None  # 選択・移動に戻る
    assert ui.root.title().endswith(" *")  # 変えた印
    assert grid_of(ui).canvas("grid").items("ghost") == []  # 離したら枠は消える


def test_cannot_place_over_another_widget(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    pick(ui, "button")
    ghosts = drag(ui, h, (8, 0), (9, 0))
    assert ghosts[0]["color"] == "#d22"  # 置けない: 赤
    assert "そこには置けません" in ui.get("status")
    assert len(h.state.panel()["widgets"]) == 3


def test_move_and_resize(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    drag(ui, h, (9, 0), (9, 8))  # OK ボタンをつかんで下へ
    assert rect_of(h, "ok") == (8, 8, 3, 1)
    assert h.state.selection == ["ok"]
    drag(ui, h, None, (13, 9), handle=True)  # 右下のつまみで大きく
    assert rect_of(h, "ok") == (8, 8, 6, 2)
    assert value(ui, "prop_w") == "6"


def test_band_selects_and_group_moves(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    ghosts = drag(ui, h, (7, 7), (15, 0))  # 空いた所から、範囲で選ぶ
    assert ghosts[-1]["dash"] == (2, 2)
    assert h.state.selection == ["ok", "tbl"]
    assert "2 個を選択中" in ui.get("status")
    drag(ui, h, (9, 0), (9, 2))  # 選んだ部品をまとめて 2 マス下へ
    assert rect_of(h, "ok")[1] == 2 and rect_of(h, "tbl")[1] == 4
    grid_of(ui).call("nudge", 1, 0)  # 矢印キー
    assert rect_of(h, "ok")[0] == 9 and rect_of(h, "tbl")[0] == 9
    assert not h.state.move_selected(0, -10)  # はみ出すなら動かさない
    h.on_delete(ui)
    assert "2 個を削除しました" in ui.get("status")
    assert drawn_ids(ui) == ["box"]


def test_undo_and_redo(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    h.on_undo(ui)
    assert ui.get("status") == "これ以上戻せません"
    drag(ui, h, (9, 0), (9, 8))  # 動かす
    click(ui, h, 9, 8)
    h.on_delete(ui)  # 消す
    assert drawn_ids(ui) == ["box", "tbl"]
    h.on_undo(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"] and rect_of(h, "ok")[1] == 8
    h.on_undo(ui)
    assert rect_of(h, "ok")[1] == 0
    h.on_redo(ui)
    assert rect_of(h, "ok")[1] == 8
    h.on_redo(ui)
    assert drawn_ids(ui) == ["box", "tbl"]
    h.on_redo(ui)
    assert ui.get("status") == "これ以上やり直せません"


def test_save_and_close_confirmation(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    assert not ui.is_confirm_close_on()
    drag(ui, h, (9, 0), (9, 8))
    assert ui.is_confirm_close_on()  # 変えたら、閉じるときに聞く
    h.on_save(ui)
    assert core.load(str(tmp_path / "t.json"))["panel"]["widgets"][1]["y"] == 8
    assert ui.root.title() == "方眼GUIエディタ - t.json"  # 「*」が消える
    assert not ui.is_confirm_close_on()
    assert ui.get("status").startswith("保存しました")


def test_save_as_for_a_new_layout_and_problems(editor, tmp_path, monkeypatch):
    ui, h = editor
    alerts = []
    monkeypatch.setattr(ui, "alert", lambda msg, *a, **k: alerts.append(msg))
    target = tmp_path / "new.json"
    monkeypatch.setattr(ui, "ask_save_file", lambda **k: str(target))
    pick(ui, "button")
    drag(ui, h, (0, 0), (0, 0))
    (tmp_path / "new_handlers.py").write_text("def on_nothing(ui):\n    pass\n", encoding="utf-8")
    h.on_save(ui)  # ファイル名が無いので、保存先を聞く
    assert core.load(str(target))["panel"]["widgets"][0]["id"] == "button1"
    assert len(alerts) == 1 and "on_nothing" in alerts[0]  # 呼ばれない関数を知らせる
    h.on_save(ui)
    assert len(alerts) == 1  # 同じ問題は、ダイアログで知らせ直さない
    assert "問題が 1 件あります" in ui.get("status")


def test_new_asks_before_discarding(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    drag(ui, h, (9, 0), (9, 8))
    monkeypatch.setattr(ui, "ask_yes_no_cancel", lambda *a, **k: None)  # キャンセル
    h.on_new(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    monkeypatch.setattr(ui, "ask_yes_no_cancel", lambda *a, **k: False)  # 保存しない
    h.on_new(ui)
    assert drawn_ids(ui) == []
    assert core.load(str(tmp_path / "t.json"))["panel"]["widgets"][1]["y"] == 0


class NoDialogs:
    """本物のメッセージボックスの代わり。使われたら、画面に出さずにテストを失敗させる
    （出すと、閉じるまでテストが止まるため）"""

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise AssertionError(f"テストで messagebox.{name} が使われました: {args}")

        return fail


class HiddenToplevel(tk.Toplevel):  # 別の画面のウィンドウは、作ったらすぐ隠す
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.withdraw()


@pytest.fixture(autouse=True)
def no_real_dialogs(monkeypatch):
    """本物のダイアログ・別の画面を出さない。ui.open_modal は、差し替えなければ待たずに失敗する
    （待つと、テストが止まる）。ダイアログを操作するテストは modal を使う"""
    monkeypatch.setattr(ui_module, "messagebox", NoDialogs())
    monkeypatch.setattr(screen.tk, "Toplevel", HiddenToplevel)

    def no_wait(owner, child):
        raise AssertionError(
            f"{child.layout_path} をモーダルで開きました（modal で差し替えてください）"
        )

    monkeypatch.setattr(ui_module, "wait_modal", no_wait)


@pytest.fixture
def alerts(monkeypatch):
    """ui.alert で出した文（エディタからも、エディタから開いたダイアログからも）"""
    got = []
    monkeypatch.setattr(ui_module.UI, "alert", lambda self, msg, *a, **k: got.append(msg))
    return got


def test_apply_props(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    put(ui, "prop_text", "決定")
    put(ui, "prop_y", "8")
    put(ui, "prop_tip", "押すと決まる")
    ui.part("props").call("on_prop_y")  # 入力欄で Enter
    wd = model.find(h.state.panel(), "ok")
    assert (wd["text"], wd["y"], wd["tip"]) == ("決定", 8, "押すと決まる")
    h.on_undo(ui)
    assert model.find(h.state.panel(), "ok")["y"] == 0
    for field, value, problem in [
        ("prop_x", "a", "整数で入力"),
        ("prop_id", "1abc", "id は英数字と _ だけ"),
        ("prop_id", "tbl", "他の部品が使っています"),
        ("prop_w", "1", "最小サイズ"),
    ]:
        click(ui, h, 9, 0)
        put(ui, field, value)
        ui.part("props").call("on_btn_apply")
        assert problem in alerts[-1]
    assert model.find(h.state.panel(), "ok")["w"] == 3  # 変わっていない


def test_rename_rewrites_handlers(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    handlers = tmp_path / "t_handlers.py"
    handlers.write_text('def on_ok(ui):\n    ui.get("ok")\n', encoding="utf-8")
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    click(ui, h, 9, 0)
    put(ui, "prop_id", "decide")
    ui.part("props").call("on_btn_apply")
    assert h.state.selection == ["decide"]
    assert handlers.read_text(encoding="utf-8") == 'def on_decide(ui):\n    ui.get("decide")\n'
    assert "2 か所" in ui.get("status")


def test_table_column_cells_apply_at_once(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 3)
    part_of(ui, "columns").set_cell("columns", 1, 1, "3")
    part_of(ui, "columns").set_cell("columns", 1, 2, "中央")
    ui.part("columns_box").call("on_columns_edit")
    wd = model.find(h.state.panel(), "tbl")
    assert wd["columns"] == [
        {"title": "a", "width": 2, "align": "right"},
        {"title": "b", "width": 3, "align": "center"},
    ]
    assert part_of(ui, "columns").items_of("columns") == [["a", "2", "右"], ["b", "3", "中央"]]
    part_of(ui, "columns").set_cell("columns", 0, 1, "x")
    ui.part("columns_box").call("on_columns_edit")
    assert "列「a」の幅は" in alerts[-1]
    assert part_of(ui, "columns").items_of("columns")[0] == [
        "a",
        "2",
        "右",
    ]  # 決められなければ元に戻す
    part_of(ui, "prop_text").set(
        "prop_text", "b,c"
    )  # 見出しを変えると、同じ見出しの列の幅・寄せ方を引き継ぐ
    ui.part("props").call("on_btn_apply")
    assert part_of(ui, "columns").items_of("columns") == [["b", "3", "中央"], ["c", "", "左"]]


def test_align_of_label(editor, tmp_path, monkeypatch):
    """ラベル・表示欄だけ、右の欄の「寄せ方」を選ぶと、すぐ文字の寄せ方が変わる"""
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)  # ボタン
    assert not part_of(ui, "prop_align").is_enabled("prop_align") and value(ui, "prop_align") == ""
    pick(ui, "label")  # ラベルを置く
    drag(ui, h, (0, 8), (3, 8))
    assert part_of(ui, "prop_align").is_enabled("prop_align") and value(ui, "prop_align") == "左"
    put(ui, "prop_align", "右")
    ui.part("props").call("on_prop_align")
    assert model.find(h.state.panel(), "label1")["align"] == "right"
    h.on_undo(ui)
    assert "align" not in model.find(h.state.panel(), "label1")
    assert value(ui, "prop_align") == "左"


def test_part_panel_is_not_entered(editor, alerts, tmp_path, monkeypatch):
    """別のファイルを埋め込むパネルは、ダブルクリックしても中に入らない（中身は別のファイル）"""
    ui, h = editor
    part = core.new_doc(cols=4, rows=2)
    core.save(tmp_path / "p.json", part)
    doc = core.new_doc()
    doc["panel"]["widgets"].append(
        {"id": "box", "type": "panel", "text": "", "x": 0, "y": 0, "w": 5, "h": 3, "file": "p.json"}
    )
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    assert alerts == [] and drawn_ids(ui) == ["box"]
    click(ui, h, 1, 1)
    opened = []  # ダブルクリックは、中に入らずに、そのファイルをモーダルのエディタで開く
    monkeypatch.setattr(ui, "open_modal", lambda layout, data=None: opened.append(data["path"]))
    click(ui, h, 1, 1, double=True)
    assert opened == [str(tmp_path / "p.json")]
    assert h.state.stack == [] and h.state.selection == ["box"]
    assert value(ui, "inner_cols") == ""


def test_split_embed_and_inline_part(editor, alerts, tmp_path, monkeypatch):
    """パネルの中身を別のファイルに分ける → 埋め込みをやめて取り込む → また埋め込む"""
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    assert preview_texts(ui) == ["中"]  # 分ける前から、パネルの中身を灰色で描く
    click(ui, h, 0, 0)  # パネル box（中にボタン inner）
    assert ui.is_enabled("split_part") and not ui.is_enabled("inline_part")
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(tmp_path / "parts" / "box.json"))
    (tmp_path / "parts").mkdir()
    h.on_split_part(ui)
    box = model.find(h.state.panel(), "box")
    assert box["file"] == "parts/box.json" and "panel" not in box
    part = core.load(tmp_path / "parts" / "box.json")
    assert [w["id"] for w in part["panel"]["widgets"]] == ["inner"]
    assert "box.json に分けました" in ui.get("status")
    assert ui.is_enabled("inline_part") and not ui.is_enabled("split_part")
    cv = grid_of(ui).canvas("grid")  # 分けたファイルの中身（ボタン inner）を、灰色で描く
    assert [cv.style(i).get("text") for i in cv.items("part_preview") if cv.kind(i) == "text"] == [
        "中"
    ]
    assert any("→ parts/box.json" in grid_of(ui).canvas("grid").style(i).get("text", "")
               for i in grid_of(ui).canvas("grid").items())  # fmt: skip
    opened = []
    monkeypatch.setattr(ui, "open_modal", lambda layout, data=None: opened.append((layout, data)))
    click(ui, h, 0, 0, double=True)  # ダブルクリックで、そのファイルをモーダルのエディタで開く
    assert opened == [("editor.json", {"path": str(tmp_path / "parts" / "box.json")})]
    assert "box.json の編集を終えました" in ui.get("status")
    h.on_inline_part(ui)
    box = model.find(h.state.panel(), "box")
    assert "file" not in box and box["panel"]["widgets"][0]["id"] == "inner"
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(tmp_path / "parts" / "box.json"))
    h.on_embed_part(ui)
    assert model.find(h.state.panel(), "box")["file"] == "parts/box.json"
    h.on_undo(ui)
    assert "file" not in model.find(h.state.panel(), "box")
    assert alerts == []


def test_new_part_makes_an_empty_layout_that_fits(editor, alerts, tmp_path, monkeypatch):
    """新しいパーツを作って埋め込む: パネルにちょうど入る空のレイアウトと、handlers を作る"""
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 0, 0)  # パネル box（6x4、見出し「枠」、中にボタン inner）
    assert ui.is_enabled("new_part")
    asked = []
    monkeypatch.setattr(ui, "confirm", lambda text, *a, **k: asked.append(text) or True)
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(tmp_path / "card.json"))
    h.on_new_part(ui)
    assert "部品 1 個は消えます" in asked[0]
    box = model.find(h.state.panel(), "box")
    assert box["file"] == "card.json" and "panel" not in box
    part = core.load(tmp_path / "card.json")
    assert (part["title"], part["panel"]["cols"], part["panel"]["rows"]) == ("枠", 6, 3)
    assert part["panel"]["widgets"] == [] and part["cell"] == h.state.doc["cell"]
    handlers = (tmp_path / "card_handlers.py").read_text(encoding="utf-8")
    assert handlers.startswith('"""card.json 用の動作')
    assert "空のパーツ card.json（6x3 マス）を作って埋め込みました" in ui.get("status")
    assert h.state.problems() == []  # 大きさの警告も出ない
    h.on_undo(ui)
    assert "file" not in model.find(h.state.panel(), "box")
    assert alerts == []


def test_new_part_keeps_existing_files(editor, alerts, tmp_path, monkeypatch):
    """同じ名前のレイアウトがあれば作らない。handlers だけあれば、書き換えずに使う"""
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 0, 0)
    monkeypatch.setattr(ui, "confirm", lambda *a, **k: True)
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(tmp_path / "t.json"))
    h.on_new_part(ui)  # 編集中のファイル（もうある）
    assert "t.json はもうあります" in alerts[0]
    assert "file" not in model.find(h.state.panel(), "box")
    (tmp_path / "card_handlers.py").write_text("def on_x(ui):\n    pass\n", encoding="utf-8")
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(tmp_path / "card.json"))
    h.on_new_part(ui)
    assert (tmp_path / "card_handlers.py").read_text(encoding="utf-8").startswith("def on_x")
    assert "もとからある card_handlers.py を使います" in ui.get("status")


def test_check_all_looks_into_part_files(editor, alerts, tmp_path):
    """「問題を調べる」は、埋め込んだファイルの中と、その handlers まで調べる"""
    ui, h = editor
    part = core.new_doc(cols=4, rows=1)
    part["panel"]["widgets"].append(
        {"id": "x", "type": "button", "text": "", "x": 0, "y": 0, "w": 4, "h": 1}
    )
    core.save(tmp_path / "p.json", part)
    (tmp_path / "p_handlers.py").write_text("def on_nope(ui):\n    pass\n", encoding="utf-8")
    doc = core.new_doc()
    doc["panel"]["widgets"].append(
        {"id": "box", "type": "panel", "text": "", "x": 0, "y": 0, "w": 5, "h": 3, "file": "p.json"}
    )
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    alerts.clear()  # 開いたときに知らせた分
    ui.part("props")  # 右の欄はパーツ（エディタ自身も、分けたファイルでできている）
    h.on_check_all(ui)
    assert "問題が 2 件あります" in ui.get("status")
    assert "'box' の中に入るのは 5x3 マスですが、p.json の方眼は 4x1 マスです" in alerts[-1]
    assert "p.json: on_nope: id 'nope' の部品がレイアウトにありません" in alerts[-1]
    (tmp_path / "p_handlers.py").unlink()
    part["panel"]["rows"] = 2
    core.save(tmp_path / "p.json", part)
    h.on_check_all(ui)
    assert alerts[-1] == "問題はありません（埋め込んだファイルも調べました）"


def test_split_part_moves_handlers(editor, alerts, tmp_path, monkeypatch):
    """パネルを分けたら、中の部品の動作を、パーツの handlers に移すか聞いて移す"""
    ui, h = editor
    (tmp_path / "t_handlers.py").write_text(
        "def on_inner(ui):\n    ui.set('inner', 'x')\n\n\ndef on_ok(ui):\n    pass\n",
        encoding="utf-8",
    )
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 0, 0)  # パネル box（中にボタン inner）
    asked = []
    monkeypatch.setattr(ui, "confirm", lambda msg, *a, **k: asked.append(msg) or True)
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(tmp_path / "box.json"))
    h.on_split_part(ui)
    assert "on_inner" in asked[0] and "t_handlers.py から box_handlers.py に移しますか" in asked[0]
    moved = (tmp_path / "box_handlers.py").read_text(encoding="utf-8")
    assert moved.startswith('"""box.json の動作（t_handlers.py から移した）"""')
    assert "def on_inner(ui):" in moved
    kept = (tmp_path / "t_handlers.py").read_text(encoding="utf-8")
    assert "on_inner" not in kept and "def on_ok(ui):" in kept
    assert "動作 1 個を box_handlers.py に移しました" in ui.get("status")
    assert alerts == []


def preview_texts(ui):
    cv = grid_of(ui).canvas("grid")
    return [cv.style(i).get("text") for i in cv.items("part_preview") if cv.kind(i) == "text"]


def test_inner_of_panel_and_tabs_is_drawn_in_gray(editor, alerts, tmp_path):
    """パネル・タブの中身も、方眼に灰色で描く（タブは、選んでいればタブ番号のもの）"""
    ui, h = editor
    doc = core.new_doc()
    button = {"id": "b1", "type": "button", "text": "一", "x": 0, "y": 0, "w": 3, "h": 1}
    tabs = {"id": "tb", "type": "tabs", "text": "A,B", "x": 0, "y": 0, "w": 8, "h": 5}
    tabs["tabs"] = [
        {"title": "A", "panel": {"cols": 8, "rows": 4, "widgets": [button]}},
        {"title": "B", "panel": {"cols": 8, "rows": 4,
                                 "widgets": [{**button, "id": "b2", "text": "二"}]}},
    ]  # fmt: skip
    doc["panel"]["widgets"].append(tabs)
    core.save(tmp_path / "tb.json", doc)
    h.load_path(ui, str(tmp_path / "tb.json"))
    assert preview_texts(ui) == ["一"]
    assert any("▸ A（1/2）" in (grid_of(ui).canvas("grid").style(i).get("text") or "")
               for i in grid_of(ui).canvas("grid").items())  # fmt: skip
    click(ui, h, 1, 0)
    put(ui, "inner_tab", 2)
    ui.part("inner_box").call("on_inner_tab")
    assert preview_texts(ui) == ["二"]
    assert alerts == []


def test_part_data_is_set_with_json(editor, alerts, tmp_path, monkeypatch):
    """埋め込んだパネルの「パーツに渡す値」を JSON で決める。元に戻せ、取り込むと外れる"""
    ui, h = editor
    core.save(tmp_path / "p.json", core.new_doc(cols=5, rows=3))
    doc = core.new_doc()
    doc["panel"]["widgets"].append(
        {"id": "box", "type": "panel", "text": "", "x": 0, "y": 0, "w": 5, "h": 3, "file": "p.json"}
    )
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    click(ui, h, 1, 1)
    assert ui.is_enabled("part_data")
    answers = ['{"title": "売上"', "[1]", '{"title": "売上"}']
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: answers.pop(0))
    h.on_part_data(ui)
    assert "JSON として読めません" in alerts[-1]
    h.on_part_data(ui)
    assert alerts[-1] == '{"名前": 値, ...} の形で書いてください'
    h.on_part_data(ui)
    box = model.find(h.state.panel(), "box")
    assert box["data"] == {"title": "売上"} and "ui.data で読む" in ui.get("status")
    assert h.state.part_data_text() == '{"title": "売上"}'
    h.on_undo(ui)
    assert "data" not in model.find(h.state.panel(), "box")
    h.on_redo(ui)
    h.on_inline_part(ui)
    assert "data" not in model.find(h.state.panel(), "box")


def test_fit_part_panel_to_its_file(editor, alerts, tmp_path):
    """「パネルを中身の大きさに合わせる」: 埋め込んだファイルの方眼がちょうど入る大きさにする"""
    ui, h = editor
    core.save(tmp_path / "p.json", core.new_doc(cols=6, rows=4))
    doc = core.new_doc()
    doc["panel"]["widgets"] += [
        {"id": "box", "type": "panel", "text": "見出し", "x": 0, "y": 0, "w": 4, "h": 3,
         "file": "p.json"},
        {"id": "ok", "type": "button", "text": "OK", "x": 5, "y": 0, "w": 3, "h": 1},
    ]  # fmt: skip
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    alerts.clear()
    h.on_check_all(ui)
    assert "「パネルを中身の大きさに合わせる」で直せます" in alerts[-1]
    click(ui, h, 1, 1)
    h.on_fit_part(ui)  # 横 6・縦 4 + 見出し 1 だと、ボタン ok に重なる
    assert "6x5 マスにできません" in alerts[-1]
    model.find(h.state.panel(), "ok")["x"] = 10
    h.on_fit_part(ui)
    box = model.find(h.state.panel(), "box")
    assert (box["w"], box["h"]) == (6, 5) and "6x5 マスにしました" in ui.get("status")
    h.on_fit_part(ui)
    assert "もう中身の大きさ" in ui.get("status")
    h.on_undo(ui)
    box = model.find(h.state.panel(), "box")
    assert (box["w"], box["h"]) == (4, 3)
    h.on_redo(ui)
    assert h.state.problems() == []


def test_part_menu_needs_a_panel(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)  # ボタン
    assert not any(ui.is_enabled(i) for i in ("open_part", "split_part", "embed_part", "new_part"))
    h.on_split_part(ui)
    assert alerts == ["パネルを 1 つ選んでください"]


def test_apply_inner_and_panel_size(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    ui.part("inner_box").call("on_btn_apply_inner")
    assert alerts[-1] == "パネルかタブを選んでください"
    click(ui, h, 0, 0)
    put(ui, "inner_cols", "2")
    ui.part("inner_box").call("on_inner_cols")
    assert "中の部品が入らなくなります" in alerts[-1]
    put(ui, "inner_cols", "8")
    ui.part("inner_box").call("on_btn_apply_inner")
    assert model.find(h.state.panel(), "box")["panel"]["cols"] == 8
    put(ui, "panel_cols", "30")
    put(ui, "panel_grow_cols", "3,29")
    put(ui, "panel_grow_rows", "x")
    ui.part("panel_box").call("on_btn_apply_panel")
    assert "整数をカンマ区切り" in alerts[-1]
    put(ui, "panel_grow_rows", "1")
    ui.part("panel_box").call("on_panel_grow_rows")
    p = h.state.panel()
    assert (p["cols"], p["grow_cols"], p["grow_rows"]) == (30, [3, 29], [1])
    put(ui, "panel_cols", "5")
    ui.part("panel_box").call("on_btn_apply_panel")
    assert "伸びる列は 0〜4" in alerts[-1]


@pytest.fixture
def clipboard(editor, monkeypatch):
    """本物のクリップボードの代わり（手元のクリップボードを書き換えないように）"""
    box = {"text": ""}
    ui = editor[0]
    monkeypatch.setattr(ui, "copy_text", lambda text: box.update(text=str(text)))
    monkeypatch.setattr(ui, "paste_text", lambda: box["text"])
    return box


def test_copy_cut_and_paste(editor, clipboard, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    h.on_paste(ui)
    assert "先に部品をコピー" in ui.get("status")
    h.on_copy(ui)
    assert ui.get("status") == "コピーする部品を選んでください"
    click(ui, h, 9, 0)
    h.on_copy(ui)
    assert "1 個をコピーしました" in ui.get("status")
    h.on_paste(ui)  # 元の位置は埋まっているので、右に置く。id は付け直す
    assert h.state.selection == ["ok2"] and rect_of(h, "ok2")[:2] == (11, 0)
    h.on_undo(ui)
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    click(ui, h, 0, 0)  # パネルを切り取ると、中の部品も一緒
    h.on_cut(ui)
    assert drawn_ids(ui) == ["ok", "tbl"] and "1 個を切り取りました" in ui.get("status")
    h.on_paste(ui)  # 切り取ったものは、同じ id のまま元の位置へ
    assert drawn_ids(ui) == ["ok", "tbl", "box"] and rect_of(h, "box")[:2] == (0, 0)
    clipboard["text"] = "ただの文字"
    h.on_paste(ui)
    assert "hougan の部品ではありません" in ui.get("status")


def test_paste_into_a_panel_and_no_room(editor, clipboard, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 8, 3)
    h.on_copy(ui)
    click(ui, h, 0, 0, double=True)  # 5×3 のパネルの中へ: 6×4 の表は入らない
    h.on_paste(ui)
    assert "貼り付ける空きがありません" in alerts[-1]
    assert drawn_ids(ui) == ["inner"]


def test_duplicate(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    h.on_duplicate(ui)
    assert ui.get("status") == "複製する部品を選んでください"
    click(ui, h, 9, 0)
    ui.part("props").call("on_btn_duplicate")
    assert ui.get("status") == "ok を ok2 として複製しました"
    click(ui, h, 0, 0, double=True)  # 5×3 のパネルの中: 3×1 のボタンは、あと 2 つ置ける
    click(ui, h, 0, 0)
    h.on_duplicate(ui)
    h.on_duplicate(ui)
    assert drawn_ids(ui) == ["inner", "inner2", "inner3"] and alerts == []
    h.on_duplicate(ui)
    assert "複製を置く空きがありません" in alerts[-1]


def test_align(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    h.on_align_left(ui)
    assert "2 個以上選んでから" in ui.get("status")  # 1 つではそろえられない
    click(ui, h, 9, 3, shift=True)
    h.on_align_left(ui)
    assert ui.get("status") == "もうそろっています"
    grid_of(ui).call("on_popup_align_right")  # 右クリックメニューからも同じ
    assert rect_of(h, "ok")[0] == 11  # 右端（14）にそろう
    assert "2 個を「右端をそろえる」でそろえました" in ui.get("status")
    h.on_undo(ui)
    assert rect_of(h, "ok")[0] == 8
    h.on_align_width(ui)  # 表は 4×3 マスより小さくできない
    assert ui.get("status") == "tbl は 4×3 マスより小さくできません"


def test_tab_order(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    cv = grid_of(ui).canvas("grid")
    assert cv.items("tab_number") == []
    h.on_tab_first(ui)
    assert "Tab キーで止まる部品" in ui.get("status")
    assert ui.get("show_tab") and cv.items("tab_number")  # 番号を出す
    click(ui, h, 9, 3)
    h.on_tab_first(ui)
    assert drawn_ids(ui) == ["tbl", "box", "ok"]
    assert ui.get("status") == "tbl は Tab で 1 番目です"
    h.on_tab_first(ui)
    assert ui.get("status") == "tbl は Tab で 1 番目です（これ以上動かせません）"
    h.on_tab_sort(ui)  # 位置の順（上の行から、左から右へ）
    assert drawn_ids(ui) == ["box", "ok", "tbl"]
    ui.set("show_tab", False)
    h.on_show_tab(ui)
    assert cv.items("tab_number") == []


def test_right_click_menu(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    shown = []
    monkeypatch.setattr(grid_of(ui), "popup", shown.append)
    cv = grid_of(ui).canvas("grid")
    s = editor_draw.cell_px(ui, h.state.doc)
    cv.mouse = (3 * s + 1, 2 * s + 1)
    grid_of(ui).call("on_grid_right")
    assert shown == ["grid_menu"]
    assert not grid_of(ui).get("grow_col") and not grid_of(ui).is_enabled("popup_align_left")
    label = (
        grid_of(ui).items["grow_col"][1].cget("label"),
        grid_of(ui).items["grow_row"][1].cget("label"),
    )
    assert label == ("列 3 を伸ばす", "行 2 を伸ばす")
    grid_of(ui).set("grow_col", True)
    grid_of(ui).call("on_grow_col")  # 列 3 を伸ばす
    assert h.state.panel()["grow_cols"] == [3]
    assert "列 3 を伸ばす設定にしました" in ui.get("status")
    grid_of(ui).call("on_grid_right")
    assert grid_of(ui).get("grow_col")
    cv.mouse = (100 * s, 1)  # パネルの外: メニューを出さない
    grid_of(ui).call("on_grid_right")
    assert shown == ["grid_menu", "grid_menu"]
    h.state.select_all()
    cv.mouse = (1, 1)
    grid_of(ui).call("on_grid_right")
    assert grid_of(ui).is_enabled("popup_align_left")  # 2 つ以上選んでいれば整列できる


@pytest.fixture
def modal(monkeypatch):
    """ダイアログ（ui.open_modal で開く画面）を、待たずに操作する。
    actions に関数 action(ダイアログの ui, ダイアログの handlers) を入れておくと、
    開いたときに呼ぶ"""
    actions = []

    def wait(owner, child):
        assert child.root.state() == "withdrawn"  # 画面に出していない
        actions.pop(0)(child, screen.load_handlers(child.layout_path))

    monkeypatch.setattr(ui_module, "wait_modal", wait)
    return actions


def test_settings(editor, alerts, monkeypatch):
    ui, h = editor
    answers = iter(["新しい画面", "閉じますか？", "", "40", "8", None])
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: next(answers))
    h.on_set_title(ui)
    assert h.state.doc["title"] == "新しい画面"
    h.on_set_confirm_close(ui)
    assert h.state.doc["confirm_close"] == "閉じますか？"
    h.on_set_confirm_close(ui)  # 空にすると確認しない
    assert "confirm_close" not in h.state.doc
    assert ui.get("status") == "閉じるときに確認しません"
    h.on_set_cell(ui)
    assert h.state.doc["cell"] == 40
    h.on_set_cell(ui)
    assert "16〜96" in alerts[-1] and h.state.doc["cell"] == 40
    for _ in range(4):
        h.on_undo(ui)
    assert h.state.doc["title"] == core.new_doc()["title"]


def test_menu_dialog(editor, alerts, modal):
    ui, h = editor

    def write(text):
        def action(dialog, dh):
            assert dialog.get("body") == ""  # 初めはメニューが無い
            assert "1 行に 1 つ書きます" in dialog.get("help")
            dialog.set("body", "表示\n  拡大 = 1bad")
            dh.on_ok(dialog)  # 誤り: 開いたまま知らせる
            assert alerts and not dialog._closed
            dialog.set("body", text)
            dh.on_ok(dialog)

        return action

    modal.append(write("ファイル\n  開く... = open [Ctrl+O]"))
    h.on_edit_menu(ui)
    assert h.state.doc["menu"][0]["items"][0] == {"id": "open", "label": "開く...", "key": "Ctrl+O"}
    assert "メニューバーを変えました（項目 1 個）" in ui.get("status")
    modal.append(lambda dialog, dh: dh.on_cancel(dialog))
    h.on_edit_popups(ui)
    assert "popups" not in h.state.doc


def test_check_dialog(editor, alerts, modal, tmp_path, monkeypatch):
    ui, h = editor
    ui.part("props").call("on_btn_edit_check")
    assert alerts[-1] == "入力チェックを付ける部品を 1 つ選んでください"
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    ui.part("props").call("on_btn_edit_check")
    assert "入力欄・複数行入力・選択肢・数値入力だけ" in alerts[-1]
    pick(ui, "entry")  # 入力欄を置く
    drag(ui, h, (0, 8), (3, 8))

    def fill(dialog, dh):
        assert dialog.root.title() == "入力チェック（entry1）"
        assert dialog.is_shown("min_len")
        dialog.set("required", True)
        dialog.set("kind", "整数")
        dialog.set("max", "10")
        dh.on_ok(dialog)

    modal.append(fill)
    ui.part("props").call("on_btn_edit_check")
    assert model.find(h.state.panel(), "entry1")["check"] == {
        "required": True, "kind": "int", "max": 10,
    }  # fmt: skip
    assert "入力チェックを付けました" in ui.get("status")

    def remove(dialog, dh):
        assert dialog.get("max") == "10"  # 今の決まりが入っている
        dh.on_remove(dialog)

    modal.append(remove)
    ui.part("props").call("on_btn_edit_check")
    assert "check" not in model.find(h.state.panel(), "entry1")


def test_check_dialog_hides_rules_the_widget_cannot_use(editor, modal, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    pick(ui, "combobox")  # 選択肢
    drag(ui, h, (0, 8), (3, 8))
    seen = []
    modal.append(lambda dialog, dh: seen.append(
        (dialog.is_shown("required"), dialog.is_shown("kind"), dialog.is_shown("lbl_max"))
    ) or dh.on_cancel(dialog))  # fmt: skip
    ui.part("props").call("on_btn_edit_check")
    assert seen == [(True, False, False)]


def test_write_handlers(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    h.on_write_handlers(ui)
    assert "動作を書く部品を 1 つ選んでください" in alerts[-1]
    click(ui, h, 9, 0)
    ui.part("props").call("on_btn_write_handlers")
    assert ui.get("status").startswith("t_handlers.py に on_ok を追加しました")
    h.on_write_all_handlers(ui)
    assert "on_tbl" in ui.get("status") and "on_ok" not in ui.get("status")
    src = (tmp_path / "t_handlers.py").read_text(encoding="utf-8")
    assert "def on_ok(ui):" in src and "def on_inner(ui):" in src


def test_escape_and_ctrl_shift_z(editor, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)
    grid_of(ui).call("clear_selection")  # Esc
    assert h.state.selection == [] and value(ui, "prop_id") == ""
    drag(ui, h, (9, 0), (9, 8))
    h.on_undo(ui)
    h.on_key_ctrl_shift_z(ui)  # やり直す
    assert rect_of(h, "ok")[1] == 8


def test_zoom_keys(editor):
    ui, h = editor
    cv = grid_of(ui).canvas("grid")
    start = cv.zoom
    h.on_key_ctrl_equal(ui)
    h.on_key_ctrl_numplus(ui)
    assert cv.zoom > start
    h.on_key_ctrl_numminus(ui)
    h.on_key_ctrl_numminus(ui)
    assert cv.zoom == pytest.approx(start)


def test_zoom(editor):
    ui, h = editor
    cv = grid_of(ui).canvas("grid")
    h.on_zoom_in(ui)
    assert cv.zoom > 1
    assert "表示の倍率" in ui.get("status")
    h.on_zoom_auto(ui)
    assert cv.zoom == 1
    cv.mouse, cv.ctrl, cv.shift, cv.wheel = (10, 10), True, False, -1
    grid_of(ui).call("on_grid_wheel")  # Ctrl+ホイールを手前へ: 縮小
    assert cv.zoom < 1


def test_palette_sets_the_tool(editor):
    ui, h = editor
    assert value(ui, "palette") == "▶ 選択・移動"
    pick(ui, "button")
    assert h.state.tool == "button"
    assert "ボタン: 最小" in ui.get("status")
    put(ui, "palette", ["入力"])  # 分類を選んでも、置く部品は決まらない
    ui.part("palette_box").call("on_palette")
    assert h.state.tool is None and "分類です" in ui.get("status")
    pick(ui, "")
    assert h.state.tool is None


def test_startup_draws_an_empty_grid(root):
    ui, h = build_editor(root)
    h.startup(ui)
    empty = core.new_doc()["panel"]
    lines = [
        i
        for i in grid_of(ui).canvas("grid").items()
        if grid_of(ui).canvas("grid").kind(i) == "line"
    ]
    assert len(lines) == (empty["cols"] - 1) + (empty["rows"] - 1)


def test_custom_use_is_set_in_the_editor(editor, alerts, tmp_path, monkeypatch):
    """自由枠の作り方（"use" と "options"）を決め、方眼に出し、知らせのひな形を書く"""
    ui, h = editor
    (tmp_path / "hg_editor_player.py").write_text(
        "def make(ui, frame, options):\n    return None\n\n\n"
        'make.events = {"ended": "最後まで再生したとき"}\n',
        encoding="utf-8",
    )
    monkeypatch.syspath_prepend(str(tmp_path))
    doc = core.new_doc()
    doc["panel"]["widgets"].append(
        {"id": "player", "type": "custom", "text": "", "x": 0, "y": 0, "w": 6, "h": 3}
    )
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    click(ui, h, 0, 0)
    answers = iter(["hg_editor_player:make", '{"controls": true}'])
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: next(answers))
    ui.part("props").call("on_btn_custom_use")
    wd = model.find(h.state.panel(), "player")
    assert (wd["use"], wd["options"]) == ("hg_editor_player:make", {"controls": True})
    assert "'player' を hg_editor_player:make で作ります" == ui.get("status")
    cv = grid_of(ui).canvas("grid")
    assert any("hg_editor_player:make" in cv.style(i).get("text", "") for i in cv.items())
    h.on_write_handlers(ui)  # 作る関数の知らせ（ended）のひな形を書く
    src = (tmp_path / "m_handlers.py").read_text(encoding="utf-8")
    assert "def on_player_ended(ui):" in src and "def build_player" not in src
    assert h.state.problems() == []
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: "")  # 空にすると外す
    ui.part("props").call("on_btn_custom_use")
    wd = model.find(h.state.panel(), "player")
    assert "use" not in wd and "options" not in wd
    assert "build_player(ui, frame) で作ります" in ui.get("status")
    h.on_undo(ui)
    assert model.find(h.state.panel(), "player")["use"] == "hg_editor_player:make"
    assert alerts == []


def test_custom_use_problems_in_the_editor(editor, alerts, tmp_path, monkeypatch):
    ui, h = editor
    open_sample(ui, h, tmp_path, monkeypatch)
    click(ui, h, 9, 0)  # ボタン
    ui.part("props").call("on_btn_custom_use")
    assert alerts == ["自由枠を 1 つ選んでください"]
    doc = core.new_doc()
    doc["panel"]["widgets"].append(
        {"id": "player", "type": "custom", "text": "", "x": 0, "y": 0, "w": 6, "h": 3}
    )
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    click(ui, h, 0, 0)
    answers = iter(["hg_no_such:make", "{not json"])
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: next(answers))
    ui.part("props").call("on_btn_custom_use")
    assert alerts[-1].startswith("渡す値を JSON として読めません")
    answers = iter(["no colon", ""])
    ui.part("props").call("on_btn_custom_use")
    assert '"モジュール:関数" の形' in alerts[-1]
    answers = iter(["hg_no_such:make", ""])  # 読めないモジュールでも決められる（後で書くかも）
    ui.part("props").call("on_btn_custom_use")
    assert "見つかりません" in ui.get("status")
    assert any("hg_no_such" in p for p in h.state.problems())


STAMP = WidgetType(
    "demo.stamp", "はんこ", "試しの分類", (2, 1),
    props=(
        Prop("font", "choice", "明朝", "書体", choices=("明朝", "ゴシック")),
        Prop("size", "int", 10, "文字の大きさ", tip="ポイント"),
        Prop("bold", "bool", False, "太字"),
        Prop("color", "color", "#000000", "色"),
        Prop("logo", "file", "", "ロゴ"),
    ),
)  # fmt: skip


@pytest.fixture
def stamp_type():
    widget_types.register(STAMP)
    yield
    widget_types.unregister("demo.stamp")


@pytest.fixture
def rule_type(monkeypatch):
    """方眼に自分で描く部品の種類 demo.rule（真ん中に横線）。描いた DrawInfo を calls に入れる"""
    calls = []

    def draw(d):
        calls.append(d)
        if d.prop("color") == "#ff0000":
            raise RuntimeError("描けない色")
        y = (d.y0 + d.y1) / 2
        d.cv.line(d.x0, y, d.x1, y, color=d.prop("color"), width=2, tag="rule")

    monkeypatch.setitem(widget_types._funcs, "demo_draw:rule", draw)  # 読んだことにする
    widget_types.register(
        WidgetType(
            "demo.rule", "横線", "試しの分類", (1, 1), draw="demo_draw:rule",
            props=(Prop("color", "color", "#000000", "色"),),
        )
    )  # fmt: skip
    yield calls
    widget_types.unregister("demo.rule")


def test_widget_type_draws_itself_on_the_grid(editor, rule_type, tmp_path, capsys):
    """宣言に draw があれば、地の塗りと種類の名前の代わりに、その関数が描く"""
    ui, h = editor
    doc = core.new_doc()
    doc["panel"]["widgets"] += [
        {"id": "r", "type": "demo.rule", "text": "", "x": 1, "y": 2, "w": 4, "h": 1},
        {"id": "b", "type": "button", "text": "b", "x": 6, "y": 2, "w": 2, "h": 1},
    ]
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    cv = grid_of(ui).canvas("grid")
    s = editor_draw.cell_px(ui, h.state.doc)
    d = rule_type[-1]
    assert d.doc is h.state.doc  # 画面全体のアプリの値（doc["app"]）も読める
    assert d.path == str(
        tmp_path / "m.json"
    )  # 相対パスの画像などを探すときの、レイアウトのファイル
    assert (d.wd["id"], d.x0, d.y0, d.x1, d.y1, d.cell, d.selected) == (
        "r",
        s,
        2 * s,
        5 * s,
        3 * s,
        s,
        False,
    )
    assert len(cv.items("rule")) == 1
    assert drawn_ids(ui) == ["r", "b"]  # 占めるマスの枠（選ぶ・数える目印）は hougan が描く
    outline = cv.items("r")[0]
    assert cv.style(outline)["fill"] == "" and cv.style(outline)["color"] == editor_draw.APP_OUTLINE
    texts = [cv.style(i).get("text") for i in cv.items() if cv.kind(i) == "text"]
    assert not any("横線" in t or "[r]" in t for t in texts)  # 種類の名前・id は出さない
    click(ui, h, 2, 2)
    assert rule_type[-1].selected
    texts = [cv.style(i).get("text") for i in cv.items() if cv.kind(i) == "text"]
    assert "[r]" in texts  # 選んだときだけ id を出す
    assert cv.items("handle")  # 大きさを変える■

    h.state.widget()["props"] = {"color": "#ff0000"}  # 描く関数がエラーになる
    editor_draw.draw(ui, cv, h.state)
    texts = [cv.style(i).get("text") or "" for i in cv.items() if cv.kind(i) == "text"]
    assert any(t.startswith("横線\n[r]") for t in texts)  # 色の付いた箱で描き直す
    assert "demo.rule の draw で描けません" in capsys.readouterr().err


def test_overlap_widgets_are_drawn_underneath(editor, tmp_path):
    """重なってよい部品（帳票の枠など）は、後から置いても下に描き、クリックでは中の部品を選ぶ"""
    ui, h = editor
    widget_types.register(WidgetType("demo.frame", "枠", "試しの分類", (2, 2), overlap=True))
    try:
        doc = core.new_doc()
        doc["panel"]["widgets"] += [
            {"id": "t", "type": "label", "text": "t", "x": 1, "y": 1, "w": 2, "h": 1},
            {"id": "f", "type": "demo.frame", "text": "", "x": 0, "y": 0, "w": 5, "h": 3},
        ]
        core.save(tmp_path / "m.json", doc)
        h.load_path(ui, str(tmp_path / "m.json"))
        assert drawn_ids(ui) == ["f", "t"]  # 枠が下
        click(ui, h, 1, 1)
        assert h.state.selection == ["t"]
        click(ui, h, 4, 2)
        assert h.state.selection == ["f"]
    finally:
        widget_types.unregister("demo.frame")


def test_widgets_above_are_drawn_on_top(editor, tmp_path):
    """overlap="above" の部品（帳票の画像など）は、先に置いても上に描き、クリックでも先に選ぶ"""
    ui, h = editor
    widget_types.register(WidgetType("demo.seal", "印", "試しの分類", (1, 1), overlap="above"))
    try:
        doc = core.new_doc()
        doc["panel"]["widgets"] += [
            {"id": "s", "type": "demo.seal", "text": "", "x": 1, "y": 1, "w": 1, "h": 1},
            {"id": "t", "type": "label", "text": "t", "x": 0, "y": 1, "w": 3, "h": 1},
        ]
        core.save(tmp_path / "m.json", doc)
        h.load_path(ui, str(tmp_path / "m.json"))
        assert drawn_ids(ui) == ["t", "s"]  # 印が上
        click(ui, h, 1, 1)
        assert h.state.selection == ["s"]
        click(ui, h, 2, 1)
        assert h.state.selection == ["t"]
    finally:
        widget_types.unregister("demo.seal")


def test_widget_props_dialog(editor, alerts, modal, stamp_type, tmp_path, monkeypatch):
    """アプリが足した部品の種類の設定の項目を、宣言から作った欄で書く"""
    ui, h = editor
    ui.part("props").call("on_btn_widget_props")
    assert alerts[-1] == "設定を書く部品を 1 つ選んでください"
    doc = core.new_doc()
    doc["panel"]["widgets"] += [
        {"id": "s", "type": "demo.stamp", "text": "", "x": 0, "y": 0, "w": 2, "h": 1},
        {"id": "b", "type": "button", "text": "b", "x": 4, "y": 0, "w": 2, "h": 1},
    ]
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    click(ui, h, 4, 0)
    ui.part("props").call("on_btn_widget_props")
    assert alerts[-1].startswith("この部品には、設定の項目がありません")
    click(ui, h, 0, 0)

    def wrong(dialog, dh):
        assert dialog.root.title() == "部品の設定（s）"
        fields = dialog.custom("fields")
        assert fields.read() == ({}, [])  # 書いていなければ既定の値
        fields.set("size", "大きい")
        dh.on_ok(dialog)  # 整数でないので閉じない
        assert alerts[-1] == "文字の大きさ は整数で書いてください: '大きい'"
        fields.set("size", "12")
        fields.set("font", "ゴシック")
        fields.set("bold", True)
        fields.set("color", "red")
        dh.on_ok(dialog)
        assert alerts[-1] == "color は \"#rrggbb\" の色で書いてください: 'red'"
        fields.set("color", "#ff0000")
        dh.on_ok(dialog)

    modal.append(wrong)
    ui.part("props").call("on_btn_widget_props")
    wd = model.find(h.state.panel(), "s")
    assert wd["props"] == {"font": "ゴシック", "size": 12, "bold": True, "color": "#ff0000"}
    assert ui.get("status") == "'s' の設定を変えました"

    def back_to_default(dialog, dh):
        fields = dialog.custom("fields")
        assert fields.read()[0] == wd["props"]  # 今の値が入っている
        for name, value in (
            ("font", "明朝"),
            ("size", "10"),
            ("bold", False),
            ("color", "#000000"),
        ):
            fields.set(name, value)
        dh.on_ok(dialog)

    modal.append(back_to_default)
    ui.part("props").call("on_btn_widget_props")
    assert "props" not in model.find(h.state.panel(), "s")  # 既定の値だけなら書かない
    h.on_undo(ui)
    assert model.find(h.state.panel(), "s")["props"]["size"] == 12
    assert len(alerts) == 4


def test_look_dialog(editor, alerts, modal, tmp_path):
    """選択中の部品の見え方（背景色・文字色・文字の大きさ・太字）を書き、方眼にも色を出す"""
    ui, h = editor
    doc = core.new_doc()
    doc["panel"]["widgets"] += [
        {"id": "t", "type": "label", "text": "t", "x": 0, "y": 0, "w": 2, "h": 1},
        {"id": "c", "type": "combobox", "text": "A", "x": 4, "y": 0, "w": 3, "h": 1},
    ]
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    ui.part("props").call("on_btn_look")
    assert alerts[-1] == "見え方を決める部品を 1 つ選んでください"
    click(ui, h, 4, 0)
    ui.part("props").call("on_btn_look")
    assert alerts[-1].startswith("選択肢には見え方を書けません")
    click(ui, h, 0, 0)

    def write(dialog, dh):
        assert dialog.root.title() == "見え方（t）"
        fields = dialog.custom("fields")
        assert fields.read() == ({}, [])  # 書いていなければ外側と同じ
        fields.set("bg", "red")
        dh.on_ok(dialog)  # 閉じない
        assert alerts[-1] == "背景色（bg）は \"#rrggbb\" の形で書いてください: 'red'"
        fields.set("bg", "#112233")
        fields.set("fg", "#ffffff")
        fields.set("font_size", "14")
        fields.set("bold", True)
        dh.on_ok(dialog)

    modal.append(write)
    ui.part("props").call("on_btn_look")
    wd = model.find(h.state.panel(), "t")
    assert {k: wd[k] for k in ("bg", "fg", "font_size", "bold")} == {
        "bg": "#112233", "fg": "#ffffff", "font_size": 14, "bold": True,
    }  # fmt: skip
    assert ui.get("status") == "'t' の見え方を変えました"
    cv = grid_of(ui).canvas("grid")
    box = cv.tk.find_withtag("t")[0]
    assert cv.tk.itemcget(box, "fill") == "#112233"  # 方眼にも部品の背景色で描く

    def clear(dialog, dh):
        fields = dialog.custom("fields")
        fields.set("bg", "")
        fields.set("bold", False)
        dh.on_ok(dialog)

    modal.append(clear)
    ui.part("props").call("on_btn_look")
    wd = model.find(h.state.panel(), "t")
    assert "bg" not in wd and "bold" not in wd and wd["font_size"] == 14  # 空にした項目は外す
    h.on_undo(ui)
    assert model.find(h.state.panel(), "t")["bg"] == "#112233"


def test_screen_look(editor, alerts, modal):
    """設定 > 画面の見え方...: 画面全体（中の部品の最初の見え方）を決める"""
    ui, h = editor

    def write(dialog, dh):
        assert dialog.root.title() == "画面の見え方（中の部品の最初の見え方）"
        fields = dialog.custom("fields")
        fields.set("bg", "#f0f0e0")
        fields.set("font_size", "11")
        dh.on_ok(dialog)

    modal.append(write)
    h.on_set_screen_look(ui)
    assert look.own(h.state.doc) == {"bg": "#f0f0e0", "font_size": 11}
    assert ui.get("status") == "画面の見え方を変えました"

    def nothing(dialog, dh):
        dh.on_ok(dialog)  # 変えずに OK

    modal.append(nothing)
    h.on_set_screen_look(ui)
    assert ui.get("status") == "画面の見え方を変えました"
    h.on_undo(ui)
    assert look.own(h.state.doc) == {}
    assert alerts == []


def test_prop_fields_picks_a_file_relative_to_the_layout(root, tmp_path, monkeypatch):
    from hougan.editor import prop_fields

    monkeypatch.setattr(
        prop_fields.filedialog, "askopenfilename", lambda **k: str(tmp_path / "img" / "logo.png")
    )
    monkeypatch.setattr(prop_fields.colorchooser, "askcolor", lambda *a, **k: (None, "#00ff00"))
    frame = tk.Frame(root)
    fields = prop_fields.PropFields(frame, STAMP.props, {"logo": "old.png"}, str(tmp_path))
    assert fields.read()[0] == {"logo": "old.png"}
    fields.pick(STAMP.props[4])
    fields.pick(STAMP.props[3])
    assert fields.read()[0] == {"logo": "img/logo.png", "color": "#00ff00"}


def test_part_from_a_package_is_not_edited(editor, alerts, tmp_path):
    """入れてあるパッケージの中のパーツは、プレビューは出すが、「中を編集」では書き換えない"""
    ui, h = editor
    doc = core.new_doc(cols=8, rows=22)
    doc["panel"]["widgets"].append(
        {"id": "palette_box", "type": "panel", "text": "", "x": 0, "y": 0, "w": 4, "h": 20,
         "file": "hougan:editor/ui/editor_palette.json"}
    )  # fmt: skip
    core.save(tmp_path / "m.json", doc)
    h.load_path(ui, str(tmp_path / "m.json"))
    assert h.state.problems() == []  # 標準のパーツは、受け取る関数を書かなくても使える
    click(ui, h, 0, 0)
    assert h.state.part_file().endswith("editor_palette.json")
    h.on_open_part(ui)
    assert "入れてあるパッケージの中のパーツなので、ここでは直せません" in alerts[-1]
