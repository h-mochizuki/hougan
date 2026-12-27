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


def test_check_adds_app_problems(app, tmp_path, dialogs):
    """kit.start の check の問題は、「問題を調べる」と保存のときに hougan の問題の後ろに並ぶ"""
    doc = core.new_doc(cols=6, rows=2)
    doc["panel"]["widgets"].append(w("status", "display", 0, 0, 6, 1))
    core.save(tmp_path / "e.json", doc)
    (tmp_path / "e_handlers.py").write_text(
        "from hougan.editor import kit\n\n"
        "SEEN = []\n\n\n"
        "def check(doc, path):\n"
        "    SEEN.append(path)\n"
        "    return [f\"式を読めません: {doc['title']}\"]\n\n\n"
        "def startup(ui):\n"
        "    kit.start(ui, check=check)\n",
        encoding="utf-8",
    )
    ui = embed.frame(app, str(tmp_path / "e.json"))
    try:
        state = kit.state_of(ui)
        state.doc["title"] = "伝票"
        kit.check_all(ui)
        assert dialogs[-1][1][1].endswith("式を読めません: 伝票")  # 問題を調べる
        state.path = str(tmp_path / "out.json")
        kit.save(ui)  # 保存はして、まだ知らせていない問題を知らせる
        assert "保存しました。ただし" in dialogs[-1][1][1] and "式を読めません" in dialogs[-1][1][1]
        assert (tmp_path / "out.json").exists()
        kit.new(ui)
        assert state.check is not None  # 新しいレイアウトにしても、アプリの確かめ方は残る
        dialogs.clear()
    finally:
        ui.close()


def test_check_errors_become_problems():
    from hougan.editor.ui.editor_state import EditState

    state = EditState()
    state.check = lambda doc, path: 1 / 0
    assert state.problems() == [
        "アプリの確かめ方でエラーが起きました: ZeroDivisionError: division by zero"
    ]
    state.check = None
    assert state.problems() == []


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


SLIP_PROPS = (
    widget_types.Prop("font", "choice", "明朝", "書体", choices=("明朝", "ゴシック")),
    widget_types.Prop("size", "int", 10, "大きさ"),
    widget_types.Prop("bold", "bool", False, "太字"),
)


@pytest.fixture
def slip_editor(app, tmp_path):
    """基本の欄（basic）と、部品の設定をその場に並べる欄（widget_props）を置いた、アプリのエディタ"""
    widget_types.register(
        widget_types.WidgetType("demo.field", "差し込み欄", "差し込む", (2, 1), props=SLIP_PROPS)
    )
    doc = core.new_doc(cols=12, rows=12)
    doc["panel"]["widgets"] += [
        w("basic", "panel", 0, 0, 11, 6, file=kit.PARTS["basic"], text="選択中の部品"),
        w("settings", "panel", 0, 6, 11, 6, file=kit.PARTS["widget_props"], text="部品の設定"),
    ]
    core.save(tmp_path / "e.json", doc)
    (tmp_path / "e_handlers.py").write_text(
        "from hougan.editor import kit\n\n\ndef startup(ui):\n"
        '    kit.start(ui, catalog=["demo.field", "label"])\n',
        encoding="utf-8",
    )
    target = core.new_doc(cols=8, rows=4)
    target["panel"]["widgets"] += [
        w("f", "demo.field", 0, 0, 3, 1, text="氏名"),
        w("g", "demo.field", 0, 1, 3, 1, text="住所", props={"size": 8}),
        w("l", "label", 4, 0, 2, 1, text="見出し"),
    ]
    core.save(tmp_path / "slip.json", target)
    assert screen.layout_problems(str(tmp_path / "e.json")) == []
    ui = embed.frame(app, str(tmp_path / "e.json"))
    kit.load(ui, str(tmp_path / "slip.json"))
    yield ui
    kit.state_of(ui).dirty = False
    kit.refresh(ui)
    ui.close()
    widget_types.unregister("demo.field")


def select(ui, wid):
    kit.state_of(ui).selection = [wid]
    kit.refresh(ui)


def find(ui, wid):
    return next(x for x in core.all_widgets(kit.state_of(ui).doc["panel"]) if x["id"] == wid)


def test_basic_part_edits_only_the_basics(slip_editor):
    ui = slip_editor
    basic = kit.part(ui, "basic")
    assert kit.part(ui, "props") is None and "prop_tip" not in basic.items
    assert "btn_look" not in basic.items  # 見え方は、標準の右の欄（props）だけ
    select(ui, "f")
    assert basic.get("prop_id") == "f" and basic.get("prop_x") == "0"
    basic.set("prop_text", "お名前")
    basic.set("prop_w", "4")
    basic.call("on_btn_apply")
    assert (find(ui, "f")["text"], find(ui, "f")["w"]) == ("お名前", 4)
    basic.set("prop_id", "name")
    basic.call("on_prop_id")  # id も変えられる（handlers が無いので、書き換えは聞かない）
    assert kit.state_of(ui).selection == ["name"]
    kit.undo(ui)
    kit.undo(ui)
    assert find(ui, "f")["text"] == "氏名"


def test_widget_props_part_shows_and_applies(slip_editor, dialogs):
    ui = slip_editor
    panel = kit.part(ui, "widget_props").custom("fields")
    assert panel.fields is None  # 何も選んでいない
    select(ui, "l")
    assert panel.fields is None  # ラベルには設定の項目が無い
    select(ui, "g")
    assert panel.fields.read() == ({"size": 8}, [])  # 今の値が出る
    panel.fields.set("font", "ゴシック")
    panel.fields.changed()  # 選択肢を選んだ: すぐ決める
    assert find(ui, "g")["props"] == {"size": 8, "font": "ゴシック"}
    old = panel.fields
    old.set("size", "大きい")
    old.changed()  # 整数でない: 知らせて、欄を今の値に戻す
    name, args = dialogs.pop()
    assert args == ("確認", "大きさ は整数で書いてください: '大きい'")
    assert panel.fields.read()[0] == {"size": 8, "font": "ゴシック"}
    select(ui, "f")  # 別の部品を選ぶと、その部品の欄になる
    assert panel.fields is not old and panel.fields.read() == ({}, [])
    old.on_change()  # 前の部品の欄から遅れて届いた知らせは、今の部品に決めない
    assert "props" not in find(ui, "f")
    kit.undo(ui)
    assert find(ui, "g").get("props") == {"size": 8}
