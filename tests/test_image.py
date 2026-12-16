"""画像（image）の部品と ui.open_url のテスト。画面は withdraw したまま（ウィンドウを出さない）。
表示していない画面には、大きさが変わったときのイベントが届かないので、枠に合わせ直す処理（_fit）を
直接呼ぶ。画面が無い環境では、Tk を使うテストはスキップする。"""

import gc
import shutil
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, screen, widgets
from hougan import ui as ui_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
SUN = EXAMPLES / "widgets" / "image" / "images" / "sun.png"  # 96×96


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
        ((96, 96), (96, 96), (1, 1)),  # ちょうど入る: そのまま
        ((96, 96), (188, 156), (13, 8)),  # 156 / 96 = 1.625 倍
        ((96, 96), (252, 200), (2, 1)),
        ((96, 96), (472, 414), (17, 4)),  # 30/7 倍の方が大きいが、拡大した途中の画像が大きすぎる
        ((96, 96), (60, 60), (5, 8)),  # 60 / 96 = 0.625 倍
        ((100, 20), (40, 200), (2, 5)),  # 横が入るまで縮める
        ((2000, 1500), (300, 300), (1, 7)),  # 大きな画像は拡大せず、1/n 倍に縮める
        ((10, 10), (1000, 1000), (100, 1)),
        ((97, 97), (100, 100), (1, 1)),
    ],
)
def test_fit_scale(image, box, expected):
    a, b = widgets.fit_scale(*image, *box)
    assert (a, b) == expected
    # 縮小で端数が切り上がっても、枠からはみ出さない
    assert -(-image[0] * a // b) <= box[0] and -(-image[1] * a // b) <= box[1]
    assert a == 1 or image[0] * a * image[1] * a <= widgets.MAX_ZOOM_PIXELS


@pytest.mark.parametrize(("w", "h", "a", "b"), [(96, 48, 13, 8), (96, 48, 17, 4), (96, 48, 1, 3)])
def test_scaled_size_matches_fit_scale(root, w, h, a, b):
    img = tk.PhotoImage(master=root, width=w, height=h)
    out = widgets.scaled(img, a, b)
    assert (out.width(), out.height()) == (-(-w * a // b), -(-h * a // b))
    assert widgets.scaled(img, 1, 1) is img


def test_image_relative_to_layout_and_fit(root, layout):
    ui, view = build(root, "pics/sun.png", layout_path=layout)
    assert ui.get("pic") == "pics/sun.png"
    assert view.shown.width() == 156  # 188×156 の枠の高さに合わせる


# 8×8 マス（252px）は、21/8 倍だと途中の画像が大きすぎるので、13/5 倍（250px）
@pytest.mark.parametrize(("w", "h", "size"), [(2, 2, 60), (8, 8, 250)])
def test_image_shrinks_and_grows_with_box(root, layout, w, h, size):
    _, view = build(root, "pics/sun.png", w=w, h=h, layout_path=layout)
    assert view.shown.width() == size


def test_nested_fit_keeps_the_shown_image(root, layout):
    """本物の画面では、ラベルに画像を設定したその場で <Configure> が届き、_fit が入れ子で呼ばれる。
    そのときも、ラベルが出している画像を消さない（消すと、画像が見えなくなる）"""
    _, view = build(root, "pics/sun.png", layout_path=layout)
    real_configure = view.configure
    nested = []

    def configure(**kw):
        real_configure(**kw)
        if "image" in kw and not nested:  # 1 回だけ、その場で合わせ直しを呼ぶ
            nested.append(1)
            view._fit(types.SimpleNamespace(width=300, height=300))

    view.configure = configure
    view.place(width=300, height=300)
    root.update_idletasks()
    view._fit()
    gc.collect()
    name = str(view.cget("image"))
    assert name in [str(n) for n in root.tk.call("image", "names")]  # 消されていない
    assert view.shown.name == name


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


@pytest.fixture
def opened(monkeypatch):
    """ブラウザを本当には開かず、開こうとしたもの（webbrowser か、WSL のコマンド）を記録する"""
    got = []
    monkeypatch.setattr(
        ui_mod.webbrowser, "open", lambda url: got.append(("webbrowser", url)) or True
    )
    monkeypatch.setattr(
        ui_mod.subprocess, "Popen", lambda args, **kw: got.append(("command", *args))
    )
    return got


def test_open_url_uses_webbrowser_outside_wsl(root, monkeypatch, opened):
    monkeypatch.setattr(ui_mod, "is_wsl", lambda: False)
    assert UI(root).open_url("https://example.com/") is True
    assert opened == [("webbrowser", "https://example.com/")]


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        ({"wslview", "explorer.exe"}, ("command", "/bin/wslview", "https://example.com/?a=1&b=2")),
        ({"explorer.exe"}, ("command", "/bin/explorer.exe", "https://example.com/?a=1&b=2")),
        (set(), ("webbrowser", "https://example.com/?a=1&b=2")),  # どちらも無ければ標準のやり方
    ],
)
def test_open_url_on_wsl_uses_windows_browser(root, monkeypatch, opened, found, expected):
    monkeypatch.setattr(ui_mod, "is_wsl", lambda: True)
    monkeypatch.setattr(ui_mod.shutil, "which", lambda c: f"/bin/{c}" if c in found else None)
    assert UI(root).open_url("https://example.com/?a=1&b=2") is True
    assert opened == [expected]


def test_is_wsl(monkeypatch):
    monkeypatch.setattr(ui_mod.sys, "platform", "linux")
    monkeypatch.setattr(ui_mod.platform, "release", lambda: "6.6.87.2-microsoft-standard-WSL2")
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    assert ui_mod.is_wsl()
    monkeypatch.setattr(ui_mod.platform, "release", lambda: "6.8.0-generic")
    assert not ui_mod.is_wsl()
    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu")
    assert ui_mod.is_wsl()
    monkeypatch.setattr(ui_mod.sys, "platform", "win32")
    assert not ui_mod.is_wsl()


# --- サンプル -------------------------------------------------------------


def test_image_example(root, monkeypatch, opened):
    path = str(EXAMPLES / "widgets" / "image" / "image.json")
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
    handlers.on_docs(ui)
    assert [args[-1] for args in opened] == ["https://docs.python.org/ja/3/library/tkinter.html"]


def test_image_grows_with_real_window(root, layout):
    """本物のウィンドウを広げると、画像も大きくなる（大きさが変わったことは、表示している画面に
    しか知らされないので、画面に出す）"""
    ui = UI(root, layout_path=layout)
    panel = {
        "cols": 6,
        "rows": 5,
        "grow_cols": [0],
        "grow_rows": [0],
        "widgets": [
            {"id": "pic", "type": "image", "text": "pics/sun.png", "x": 0, "y": 0, "w": 6, "h": 5}
        ],
    }
    frame = tk.Frame(root, width=6 * 32, height=5 * 32)
    frame.place(x=0, y=0, relwidth=1, relheight=1)
    widgets.build_panel(frame, panel, 32, ui, None)
    root.geometry(f"{6 * 32}x{5 * 32}")
    root.deiconify()
    root.update()
    view = ui.items["pic"][1]
    assert view.shown.height() == 156  # 188×156 の枠
    root.geometry("400x300")
    root.update()
    assert view.shown.height() > 156  # 広げた分だけ大きくなる
