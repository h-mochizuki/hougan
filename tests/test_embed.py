"""既存の tkinter アプリに画面を出す（hougan.embed）のテスト。画面が無い環境ではスキップする。"""

import textwrap
import tkinter as tk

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
def app():
    """既存の tkinter アプリの代わり"""
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("画面が無いのでスキップ")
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
