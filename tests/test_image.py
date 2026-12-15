"""画像（image）の部品と ui.open_url のテスト。画面は withdraw したまま（ウィンドウを出さない）。
表示していない画面には、大きさが変わったときのイベントが届かないので、枠に合わせ直す処理（_fit）を
直接呼ぶ。画面が無い環境では、Tk を使うテストはスキップする。"""

import shutil
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, screen, widgets
from hougan import ui as ui_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SUN = EXAMPLES / "images" / "sun.png"  # 96×96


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
def layout(tmp_path):
    """画像（pics/sun.png）を置いたフォルダの、レイアウトのファイルのパス"""
    (tmp_path / "pics").mkdir()
    shutil.copy(SUN, tmp_path / "pics" / "sun.png")
    return str(tmp_path / "screen.json")


def build(root, text, w=6, h=5, handlers=None, layout_path=None):
    ui = UI(root, layout_path=layout_path)
    panel = {
        "cols": 10,
        "rows": 10,
        "widgets": [{"id": "pic", "type": "image", "text": text, "x": 0, "y": 0, "w": w, "h": h}],
    }
    widgets.build_panel(root, panel, 32, ui, handlers)
    root.update_idletasks()
    view = ui.items["pic"][1]
    view._fit()
    return ui, view


@pytest.mark.parametrize(
    ("image", "box", "expected"),
    [
        ((96, 96), (188, 156), ("zoom", 1)),  # 枠に入る: そのまま
        ((96, 96), (252, 200), ("zoom", 2)),  # 2 倍でも入る
        ((96, 96), (60, 60), ("subsample", 2)),  # 1/2 にすれば入る
        ((100, 20), (40, 200), ("subsample", 3)),  # 横が入るまで縮める
    ],
)
def test_fit_factor(image, box, expected):
    assert widgets.fit_factor(*image, *box) == expected


def test_image_relative_to_layout_and_fit(root, layout):
    ui, view = build(root, "pics/sun.png", layout_path=layout)
    assert ui.get("pic") == "pics/sun.png"
    assert view.shown.width() == 96  # 188×156 の枠に、そのまま入る


@pytest.mark.parametrize(("w", "h", "size"), [(2, 2, 48), (8, 8, 192)])
def test_image_shrinks_and_grows_with_box(root, layout, w, h, size):
    _, view = build(root, "pics/sun.png", w=w, h=h, layout_path=layout)
    assert view.shown.width() == size


def test_set_changes_image_and_empty_clears(root, layout):
    ui, view = build(root, "", layout_path=layout)
    assert ui.get("pic") == "" and view.original is None
    ui.set("pic", "pics/sun.png")
    assert ui.get("pic") == "pics/sun.png"
    assert view.original.width() == 96
    ui.set("pic", "")
    assert view.original is None and str(view.cget("image")) == ""


def test_set_unreadable_image_is_error(root, layout, tmp_path):
    ui, view = build(root, "pics/sun.png", layout_path=layout)
    (tmp_path / "not.png").write_text("PNG ではない", encoding="utf-8")
    with pytest.raises(ValueError, match="画像を読めません: not.png"):
        ui.set("pic", "not.png")
    with pytest.raises(ValueError, match="画像を読めません: none.png"):
        ui.set("pic", "none.png")
    assert ui.get("pic") == "pics/sun.png"  # 読めなければ変えない


def test_unreadable_image_in_layout_shows_message(root, layout):
    ui, view = build(root, "none.png", layout_path=layout)
    assert view.cget("text") == "画像を読めません\nnone.png"
    assert ui.get("pic") == "none.png"


def test_click_calls_handler_unless_disabled(root, layout):
    calls = []
    handlers = types.SimpleNamespace(on_pic=lambda ui: calls.append(1))
    ui, view = build(root, "pics/sun.png", handlers=handlers, layout_path=layout)
    view._click()
    assert calls == [1]
    ui.disable("pic")
    view._click()
    assert calls == [1]


def test_closing_window_with_image_has_no_error(make_root, layout):
    r = make_root()
    r.withdraw()
    seen = []
    r.report_callback_exception = lambda typ, exc, tb: seen.append(exc)
    build(r, "pics/sun.png", layout_path=layout)
    r.destroy()
    assert seen == []


def test_handler_stub_for_image():
    wd = {"id": "pic", "type": "image", "text": "", "x": 0, "y": 0, "w": 1, "h": 1}
    stub = core.handler_stub(wd)
    assert stub.startswith("def on_pic(ui):") and "クリックされたとき" in stub
    compile(stub, "stub", "exec")


# --- ui.open_url ------------------------------------------------------------


def test_open_url(root, monkeypatch):
    opened = []
    monkeypatch.setattr(ui_mod.webbrowser, "open", lambda url: opened.append(url) or True)
    assert UI(root).open_url("https://example.com/") is True
    assert opened == ["https://example.com/"]


# --- サンプル -------------------------------------------------------------


def test_image_example(root, monkeypatch):
    path = str(EXAMPLES / "image.json")
    doc = core.load(path)
    handlers = screen.load_handlers(path)
    assert screen.check_handlers(handlers, doc) == []
    ui = UI(root, layout_path=path)
    widgets.build_panel(root, doc["panel"], 32, ui, handlers)
    handlers.startup(ui)
    assert ui.get("info") == "いまの画像: 太陽（images/sun.png）"
    handlers.on_moon(ui)
    assert ui.get("pic") == "images/moon.png"
    ui.items["pic"][1]._click()  # クリックで切り替わる
    assert ui.get("pic") == "images/sun.png"
    opened = []
    monkeypatch.setattr(ui_mod.webbrowser, "open", lambda url: opened.append(url) or True)
    handlers.on_docs(ui)
    assert opened == ["https://docs.python.org/ja/3/library/tkinter.html"]
