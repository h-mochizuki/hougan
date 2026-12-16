"""右クリックメニュー（レイアウトの popups と ui.popup）のテスト。
画面は withdraw したまま（ウィンドウを出さない）。
メニューを本当に出すと画面に出るので、tk.Menu.tk_popup は差し替えて、呼ばれたことだけ確かめる。"""

import shutil
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, menu, screen
from hougan import errors as error_mod
from hougan.editor import app as editor
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"

POPUPS = {
    "shape_menu": [
        {"id": "paint", "label": "塗る"},
        "-",
        {"id": "grid", "label": "方眼に合わせる", "check": True},
        {"label": "並べ方", "items": [{"id": "front", "label": "手前へ"}]},
        {"id": "remove", "label": "消す", "key": "Ctrl+D"},
    ],
}
TEXT = """\
shape_menu
  塗る = paint
  -
  [x] 方眼に合わせる = grid
  並べ方
    手前へ = front
  消す = remove [Ctrl+D]"""


def doc_with(popups=None, widgets=None, **more):
    doc = core.new_doc()
    doc["panel"]["widgets"] = widgets or [
        {"id": "board", "type": "canvas", "text": "", "x": 0, "y": 0, "w": 4, "h": 4}
    ]
    doc["popups"] = POPUPS if popups is None else popups
    doc.update(more)
    return doc


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


@pytest.fixture
def shown(monkeypatch):
    """tk_popup を差し替え、出したメニューと位置を記録する（画面には出さない）"""
    calls = []
    monkeypatch.setattr(
        tk.Menu, "tk_popup", lambda self, x, y, entry="": calls.append((self, x, y))
    )
    return calls


def open_embedded(tmp_path, root, doc, handlers_src=None):
    """既存のアプリに埋め込む形で開く（withdraw した root の中に作るので、画面には出ない）"""
    layout = tmp_path / "s.json"
    core.save(str(layout), doc)
    if handlers_src is not None:
        (tmp_path / "s_handlers.py").write_text(handlers_src, encoding="utf-8")
    return screen.open_window(str(layout), master=root, frame=True)


def build_window(root, doc, handlers):
    """ウィンドウの画面と同じように、メニューバー（と右クリックメニュー・キー）を root に作る"""
    ui = UI(root)
    menu.build_menubar(root, doc, ui, handlers)
    return ui


def recorder():
    h = types.SimpleNamespace(log=[])
    h.on_paint = lambda ui: h.log.append("paint")
    h.on_grid = lambda ui: h.log.append(("grid", ui.get("grid")))
    h.on_front = lambda ui: h.log.append("front")
    h.on_remove = lambda ui: h.log.append("remove")
    return h


HANDLERS = """\
log = []

def on_board_right(ui):
    ui.popup("shape_menu")

def on_paint(ui):
    log.append("paint")

def on_grid(ui):
    log.append(("grid", ui.get("grid")))

def on_front(ui):
    log.append("front")

def on_remove(ui):
    log.append("remove")
"""


# ---------------------------------------------------------------- レイアウト
def test_menu_items_include_popups():
    doc = doc_with(menu=[{"label": "ファイル", "items": [{"id": "open", "label": "開く"}]}])
    assert [e["id"] for e in menu.menu_items(doc)] == ["open", "paint", "grid", "front", "remove"]
    assert menu.popup_menus(core.new_doc()) == {}


def test_validate_popups():
    assert core.validate(doc_with()) == []
    assert menu.validate_menu(doc_with({"board": [{"id": "a", "label": "A"}]}), ["board"]) == [
        "id 'board' が重複しています（右クリックメニュー）"
    ]
    assert menu.validate_menu(doc_with({"1x": [{"id": "a", "label": "A"}]}), []) == [
        "右クリックメニューの id '1x' が使えません（英字・数字・_ で書く）"
    ]
    assert menu.validate_menu(doc_with({"m": []}), []) == [
        "右クリックメニュー「m」に項目がありません"
    ]
    assert menu.validate_menu(doc_with({"m": "x"}), []) == [
        "右クリックメニュー「m」の項目がリストになっていません"
    ]
    assert menu.validate_menu(doc_with({"m": [{"label": "A"}]}), []) == [
        "項目「A」の id がありません（英字・数字・_ で書く）"
    ]
    assert menu.validate_menu(doc_with(["x"]), []) == [
        "popups は {メニューの id: 項目のリスト} の形で書いてください"
    ]


def test_validate_ids_and_keys_shared_with_menubar():
    bar = [{"label": "編集", "items": [{"id": "paint", "label": "塗る", "key": "Ctrl+D"}]}]
    problems = menu.validate_menu(doc_with(menu=bar), [])
    assert "id 'paint' が重複しています（メニューの項目「塗る」）" in problems
    assert "キー Ctrl+D が「塗る」と「消す」の両方に付いています" in problems


def test_text_round_trip():
    assert menu.popups_to_text(POPUPS) == TEXT
    assert menu.text_to_popups(TEXT) == POPUPS
    assert menu.text_to_popups("") == {}


def test_text_errors():
    with pytest.raises(ValueError, match="id になりません"):
        menu.text_to_popups("shape-menu\n  塗る = paint")
    with pytest.raises(ValueError, match="2 つあります"):
        menu.text_to_popups("m\n  A = a\nm\n  B = b")
    with pytest.raises(ValueError, match="2 行目"):
        menu.text_to_popups("m\n  塗る")


def test_handler_names_and_stubs():
    doc = doc_with()
    names = ["on_paint", "on_grid", "on_front", "on_remove"]
    assert screen.check_handler_names(names, doc) == []  # 項目の on_<id> は呼ばれる
    [problem] = screen.check_handler_names(["on_shape_menu"], doc)  # メニューそのものは呼ばれない
    assert problem.startswith("on_shape_menu:")
    assert [i["id"] for i in core.menu_handler_items(doc)] == ["paint", "grid", "front", "remove"]


# ---------------------------------------------------------------- 画面
def test_right_click_shows_popup_at_mouse(root, tmp_path, shown):
    ui = open_embedded(tmp_path, root, doc_with(), HANDLERS)
    ui.canvas("board")._on_mouse("right", 5, 5)  # on_board_right が ui.popup を呼ぶ
    assert len(shown) == 1
    popup, x, y = shown[0]
    assert popup is ui._popups["shape_menu"]
    assert (x, y) == ui.root.winfo_pointerxy()  # マウスの位置に出す


def test_popup_items_call_handlers(root, shown):
    h = recorder()
    ui = build_window(root, doc_with(), h)
    ui.items["paint"][1].invoke()
    ui.items["front"][1].invoke()  # サブメニューの中の項目
    ui.items["grid"][1].invoke()  # チェック付き: チェックが外れてから呼ばれる
    assert h.log == ["paint", "front", ("grid", False)]


def test_popup_items_work_like_menu_items(root, shown):
    h = recorder()
    ui = build_window(root, doc_with(), h)
    assert ui.get("grid") is True and ui.get("paint") == "塗る"
    ui.set("grid", False)
    assert ui.get("grid") is False and h.log == []  # ui.set では呼ばれない
    ui.disable("remove")
    assert not ui.is_enabled("remove")
    ui._key_handlers[menu.parse_key("Ctrl+D")]()  # 使えなくした項目は、キーでも選ばれない
    assert h.log == []
    ui.enable("remove")
    ui._key_handlers[menu.parse_key("Ctrl+D")]()
    assert h.log == ["remove"]
    assert ui.items["remove"][1].cget("accelerator") != ""  # キーをメニューに表示する


def test_on_key_handler_with_popup_key_is_not_bound(root):
    h = recorder()
    h.on_key_ctrl_d = lambda ui: h.log.append("key")
    ui = build_window(root, doc_with(), h)
    ui._key_handlers[menu.parse_key("Ctrl+D")]()
    assert h.log == ["remove"]  # 右クリックメニューの項目のキーが優先
    assert menu.check_key_handlers(["on_key_ctrl_d"], doc_with(), set()) == [
        "on_key_ctrl_d: Ctrl+D はメニューの「消す」に付いているので呼ばれません"
    ]


def test_embedded_screen_has_popups_without_keys(root, tmp_path, shown):
    ui = open_embedded(tmp_path, root, doc_with(), HANDLERS)
    assert "shape_menu" in ui._popups and "remove" in ui.items
    assert ui._key_handlers == {}  # 埋め込んだ画面では、キーは結び付けない
    assert ui.items["remove"][1].cget("accelerator") == ""  # 効かないキーは表示しない


def test_popup_errors(root, tmp_path, shown):
    ui = open_embedded(tmp_path, root, doc_with(), HANDLERS)
    with pytest.raises(error_mod.UnknownIdError) as e:
        ui.popup("shape_menus")
    assert "右クリックメニューはレイアウトにありません" in str(e.value)
    assert "shape_menu" in str(e.value)  # もしかして
    with pytest.raises(TypeError, match="右クリックメニューだけ"):
        ui.popup("board")
    assert shown == []


# ---------------------------------------------------------------- エディタ
@pytest.fixture
def ed(tmp_path, monkeypatch, make_root):
    r = make_root()
    r.withdraw()
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda *a, **k: None)
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "screens" / "windows" / "windows.json", layout)
    e = editor.Editor(r, str(layout))
    yield e
    r.destroy()


def test_editor_apply_popups_text(ed):
    assert ed.apply_popups_text(TEXT) is None
    assert ed.doc["popups"] == POPUPS
    assert "右クリックメニューを変えました（1 個）" in ed.msg.get()
    ed.undo()
    assert "popups" not in ed.doc
    ed.redo()
    assert ed.apply_popups_text("") is None  # 空にすると popups ごと消す
    assert "popups" not in ed.doc


def test_editor_apply_popups_text_errors(ed):
    assert "2 行目" in ed.apply_popups_text("m\n  塗る")
    some_id = next(core.all_widgets(ed.doc["panel"]))["id"]
    assert "重複" in ed.apply_popups_text(f"{some_id}\n  塗る = paint_it")
    assert "重複" in ed.apply_popups_text(f"m\n  塗る = {some_id}")
    assert "popups" not in ed.doc  # 誤りがあれば変えない
