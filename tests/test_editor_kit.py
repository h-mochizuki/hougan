"""hougan.editor.kit で、アプリが自分のエディタの画面を組む（拡張ポイント 2）のテスト"""

import textwrap
import tkinter as tk

import pytest

from hougan import core, embed, errors, screen, widget_types
from hougan import ui as ui_module
from hougan.editor import kit


class NoDialogs:
    def __init__(self, shown):
        self.shown = shown

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.shown.append((name, args))


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    """警告・エラーのダイアログを画面に出さず、記録する（終わりに、出ていないことを確かめる）"""
    shown = []
    monkeypatch.setattr(screen, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(ui_module, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "report_error", lambda win, where, e: shown.append((where, e)))
    yield shown
    assert shown == [], f"ダイアログが出ました: {shown}"


@pytest.fixture
def app(make_root):
    root = make_root()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


HANDLERS = """
    from hougan.editor import kit


    def startup(ui):
        kit.start(ui, catalog=["label", "button"])
"""


def w(wid, t, x, y, ww, h, **more):
    return {"id": wid, "type": t, "text": "", "x": x, "y": y, "w": ww, "h": h, **more}


@pytest.fixture
def made(app, tmp_path):
    """部品の一覧と右の欄（選択中の部品）だけを、好きな id で置いた、アプリのエディタの画面"""
    doc = core.new_doc(title="帳票のエディタ", cols=16, rows=22)
    doc["panel"]["widgets"] += [
        w("left", "panel", 0, 0, 5, 20, file=kit.PARTS["palette"]),
        w("side", "panel", 5, 0, 11, 11, file=kit.PARTS["props"], text="設定"),
        w("status", "display", 0, 21, 16, 1),
    ]
    path = tmp_path / "report_editor.json"
    core.save(path, doc)
    (tmp_path / "report_editor_handlers.py").write_text(textwrap.dedent(HANDLERS), encoding="utf-8")
    target = core.new_doc(cols=8, rows=4)
    target["panel"]["widgets"].append(w("b", "button", 0, 0, 2, 1, text="押す"))
    core.save(tmp_path / "slip.json", target)
    assert screen.layout_problems(str(path)) == []  # 受け取る関数（on_left_select など）は要らない
    ui = embed.frame(app, str(path))
    yield ui, tmp_path
    ui.close()


def test_app_editor_uses_the_catalog(made):
    ui, _ = made
    palette = kit.part(ui, "palette")
    shown = [
        (i["text"], [c["text"] for c in i.get("children", [])]) for i in palette.items_of("palette")
    ]
    assert shown == [("▶ 選択・移動", []), ("文字", ["ラベル"]), ("操作", ["ボタン"])]
    assert kit.part(ui, "columns") is None  # 置いていないパーツは無い
    palette.tree("palette").select(["操作", "ボタン"])
    palette.call("on_palette")  # パーツが kit の状態に直接伝える
    assert kit.state_of(ui).tool == "button" and "ボタン: 最小" in ui.get("status")
    assert kit.state_of(palette) is ui.edit_state  # パーツからも同じ状態に届く


def test_app_editor_edits_with_its_own_parts(made):
    ui, tmp_path = made
    kit.load(ui, str(tmp_path / "slip.json"))
    state = kit.state_of(ui)
    state.selection = ["b"]
    kit.refresh(ui)
    props = kit.part(ui, "props")
    assert props.get("prop_id") == "b" and props.get("prop_text") == "押す"
    props.set("prop_text", "送る")
    props.call("on_prop_text")  # Enter: 選んだ部品に決める
    assert next(core.all_widgets(state.doc["panel"]))["text"] == "送る"
    assert state.dirty  # 変えた印
    kit.undo(ui)
    assert next(core.all_widgets(state.doc["panel"]))["text"] == "押す"
    assert state.catalog == ("label", "button")  # 開き直しても、部品の組は残る
    state.dirty = False  # 閉じるときに「保存しますか？」と聞かないように
    kit.refresh(ui)


def test_kit_parts_are_hougan_files():
    for kind, file in kit.PARTS.items():
        assert core.package_file(file)[0] == "hougan", kind
        assert core.load(core.part_path(None, {"file": file}))["panel"]["widgets"]


def test_catalog_with_an_app_type(app, tmp_path):
    widget_types.register(widget_types.WidgetType("demo.box", "箱", "差し込む", (2, 2)))
    try:
        doc = core.new_doc(cols=6, rows=21)
        doc["panel"]["widgets"].append(w("left", "panel", 0, 0, 5, 20, file=kit.PARTS["palette"]))
        core.save(tmp_path / "e.json", doc)
        (tmp_path / "e_handlers.py").write_text(
            "from hougan.editor import kit\n\n\ndef startup(ui):\n"
            '    kit.start(ui, catalog=["demo.box"])\n',
            encoding="utf-8",
        )
        ui = embed.frame(app, str(tmp_path / "e.json"))
        try:
            items = kit.part(ui, "palette").items_of("palette")
            assert [i["text"] for i in items] == ["▶ 選択・移動", "差し込む"]
        finally:
            ui.close()
    finally:
        widget_types.unregister("demo.box")


def test_app_editor_places_a_widget_on_its_grid(app, tmp_path):
    """アプリの画面に方眼のパーツを好きな id で置けば、部品の一覧で選んで方眼に置ける"""
    doc = core.new_doc(cols=30, rows=22)
    doc["panel"]["widgets"] += [
        w("left", "panel", 0, 0, 5, 20, file=kit.PARTS["palette"]),
        w("sheet", "panel", 5, 0, 25, 20, file=kit.PARTS["grid"]),
    ]
    core.save(tmp_path / "e.json", doc)
    (tmp_path / "e_handlers.py").write_text(textwrap.dedent(HANDLERS), encoding="utf-8")
    assert screen.layout_problems(str(tmp_path / "e.json")) == []
    ui = embed.frame(app, str(tmp_path / "e.json"))
    try:
        palette, grid = kit.part(ui, "palette"), kit.part(ui, "grid")
        palette.tree("palette").select(["文字", "ラベル"])
        palette.call("on_palette")
        cv = grid.canvas("grid")
        s = core.scaled_cell(kit.state_of(ui).doc["cell"], grid.scale)
        cv.mouse = (s // 2, s // 2)
        cv.shift = cv.ctrl = False
        grid.call("on_grid")
        grid.call("on_grid_release")
        state = kit.state_of(ui)
        assert [wd["type"] for wd in core.all_widgets(state.doc["panel"])] == ["label"]
        assert state.tool is None and palette.get("palette") == "▶ 選択・移動"
        state.dirty = False
        kit.refresh(ui)
    finally:
        ui.close()


def test_new_doc_fills_app_values_only_for_new_layouts(app, tmp_path):
    """kit.start の new_doc は、新しいレイアウトのたびに呼ばれ、開いたファイルには呼ばれない"""
    doc = core.new_doc(cols=6, rows=2)
    doc["panel"]["widgets"].append(w("status", "display", 0, 0, 6, 1))
    core.save(tmp_path / "e.json", doc)
    (tmp_path / "e_handlers.py").write_text(
        "from hougan.editor import kit\n\n\n"
        "def paper(doc):\n"
        '    doc["app"] = {"report": {"paper": "A4"}}\n\n\n'
        "def startup(ui):\n"
        "    kit.start(ui, new_doc=paper)\n",
        encoding="utf-8",
    )
    core.save(tmp_path / "old.json", core.new_doc())
    ui = embed.frame(app, str(tmp_path / "e.json"))
    try:
        state = kit.state_of(ui)
        assert state.doc["app"] == {"report": {"paper": "A4"}} and not state.dirty
        kit.load(ui, str(tmp_path / "old.json"))
        assert "app" not in state.doc  # 開いたファイルはそのまま
        kit.new(ui)
        assert state.doc["app"] == {"report": {"paper": "A4"}}
    finally:
        ui.close()


def test_go_up(made):
    ui, tmp_path = made
    doc = core.new_doc(cols=8, rows=6)
    doc["panel"]["widgets"].append(
        w("box", "panel", 0, 0, 6, 4, panel={"cols": 6, "rows": 4, "widgets": []})
    )
    core.save(tmp_path / "p.json", doc)
    kit.load(ui, str(tmp_path / "p.json"))
    state = kit.state_of(ui)
    state.enter("box")
    assert state.stack
    kit.go_up(ui)
    assert not state.stack
