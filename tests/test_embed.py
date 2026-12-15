"""既存の tkinter アプリに画面を出す（hougan.embed）のテスト。画面が無い環境ではスキップする。"""

import gc
import textwrap
import tkinter as tk
import weakref

import pytest

from hougan import core, embed


def write_screen(folder, name, handlers_src=None):
    """folder に name.json（と name_handlers.py）を作り、レイアウトのパスを返す"""
    doc = core.new_doc(title=name, cols=8, rows=4, cell=10)
    doc["panel"]["widgets"].append(
        {"id": "name", "type": "entry", "text": "", "x": 0, "y": 0, "w": 3, "h": 1}
    )
    path = folder / f"{name}.json"
    core.save(path, doc)
    if handlers_src is not None:
        (folder / f"{name}_handlers.py").write_text(textwrap.dedent(handlers_src), encoding="utf-8")
    return str(path)


@pytest.fixture
def app(make_root):
    """既存の tkinter アプリの代わり"""
    root = make_root()
    yield root
    try:
        root.destroy()
    except tk.TclError:
        pass


def test_frame_is_embedded_in_master(app, tmp_path):
    original = app.report_callback_exception
    path = write_screen(tmp_path, "search", "def startup(ui):\n    ui.set('name', ui.data)\n")
    got = []
    ui = embed.frame(app, path, data="太郎", done=got.append)
    ui.root.pack()
    app.update()
    assert isinstance(ui.root, tk.Frame)
    assert ui.root.master is app
    assert (ui.root.winfo_width(), ui.root.winfo_height()) == (80, 40)
    assert ui.get("name") == "太郎"
    assert app.report_callback_exception == original  # アプリのエラーの知らせ方は変えない

    assert ui.close({"ok": True})
    assert got == [{"ok": True}]
    assert not ui.root.winfo_exists()
    assert app.winfo_exists()  # アプリ側はそのまま


def test_window_opens_toplevel_and_calls_done(app, tmp_path):
    path = write_screen(tmp_path, "log")
    got = []
    ui = embed.window(app, path, done=got.append)
    assert isinstance(ui.root, tk.Toplevel)
    assert ui.root.title() == "log"
    ui.close()  # × で閉じたのと同じ
    assert got == [None]


def test_modal_waits_and_returns_result(app, tmp_path):
    path = write_screen(
        tmp_path,
        "edit",
        """
        def startup(ui):
            ui.set("name", ui.data["name"] + "さん")
            ui.after(50, lambda u: u.close(u.get("name")))
        """,
    )
    assert embed.modal(app, path, data={"name": "花子"}) == "花子さん"


def test_embedded_frame_can_open_modal(app, tmp_path):
    path = write_screen(tmp_path, "main")
    write_screen(tmp_path, "sub", "def startup(ui):\n    ui.after(50, lambda u: u.close(42))\n")
    ui = embed.frame(app, path)
    ui.root.pack()
    assert ui.open_modal("sub.json") == 42  # 相対パスは埋め込んだ画面のレイアウトのフォルダから


def test_destroying_master_stops_timers(app, tmp_path):
    path = write_screen(tmp_path, "clock", "def startup(ui):\n    ui.every(10, lambda u: None)\n")
    holder = tk.Frame(app)
    ui = embed.frame(holder, path)
    assert ui.timers
    holder.destroy()  # ui.close を通らずに消された
    assert ui.timers == {}
    assert ui._closed
    app.update()  # 止めたタイマーやポーリングが消えた部品に触ってエラーにならない


# --- 閉じた画面の後片付け -------------------------------------------------


def python_commands(app):
    """Tcl に登録されている Python のコールバックの名前"""
    return {c for c in app.tk.call("info", "commands") if c[:1].isdigit()}


@pytest.mark.parametrize("how", ["close", "destroy"])
def test_closed_screen_is_released(app, tmp_path, how):
    """閉じた画面は、アプリが動いている間でもメモリから消える（入力欄の監視が残らない）"""
    path = write_screen(tmp_path, "form", "def on_name_change(ui):\n    pass\n")
    app.withdraw()
    before = python_commands(app)
    ui = embed.frame(app, path)
    ui.root.pack()
    app.update()
    ref = weakref.ref(ui)
    if how == "close":
        ui.close()  # handlers から閉じた
    else:
        ui.root.destroy()  # アプリ側が埋め込んだ画面を壊した
    app.update()
    del ui
    gc.collect()
    assert ref() is None
    assert python_commands(app) - before == set()


def test_scroll_area_wheel_binding_is_removed_when_destroyed(app):
    from hougan import widgets

    area = widgets.ScrollArea(app, 100, 100)
    area._wheel_on(None)  # マウスがパネルの上にある
    assert app.bind_all("<MouseWheel>")
    area.destroy()  # そのまま画面が閉じた
    assert not app.bind_all("<MouseWheel>")
