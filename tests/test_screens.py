"""別の画面を開く（ui.open / ui.open_modal）のテスト。画面が無い環境ではスキップする。"""

import textwrap
import time
import tkinter as tk

import pytest

from hougan import core, runner, screen


def write_screen(folder, name, handlers_src=None, widgets=()):
    """folder に name.json（と name_handlers.py）を作り、レイアウトのパスを返す"""
    doc = core.new_doc(title=name, cols=8, rows=4)
    doc["panel"]["widgets"].extend(widgets)
    path = folder / f"{name}.json"
    core.save(path, doc)
    if handlers_src is not None:
        (folder / f"{name}_handlers.py").write_text(textwrap.dedent(handlers_src), encoding="utf-8")
    return path


def entry(wid):
    return {"id": wid, "type": "entry", "text": "", "x": 0, "y": 0, "w": 3, "h": 1}


@pytest.fixture
def main_ui(tmp_path, make_root):
    make_root().destroy()
    path = write_screen(tmp_path, "main", widgets=[entry("name")])
    ui = screen.open_window(str(path))
    yield ui
    try:
        ui.root.destroy()
    except tk.TclError:
        pass  # テストの中で閉じた


@pytest.fixture
def need_display(make_root):
    make_root().destroy()


def test_run_passes_data_and_returns_result(need_display, tmp_path):
    path = write_screen(
        tmp_path,
        "main",
        """
        def startup(ui):
            ui.set("name", ui.data["name"] + "さん")
            ui.after(50, lambda u: u.close({"name": u.get("name")}))
        """,
        widgets=[entry("name")],
    )
    assert runner.run(str(path), data={"name": "太郎"}) == {"name": "太郎さん"}


def test_run_returns_none_when_closed_without_result(need_display, tmp_path):
    path = write_screen(
        tmp_path, "main", "def startup(ui):\n    ui.after(50, lambda u: u.close())\n"
    )
    assert runner.run(str(path)) is None


def test_run_closed_in_startup_returns_result(need_display, tmp_path):
    path = write_screen(tmp_path, "main", "def startup(ui):\n    ui.close(ui.data * 2)\n")
    assert runner.run(str(path), data=21) == 42


def test_open_modal_passes_data_and_returns_result(main_ui, tmp_path):
    write_screen(
        tmp_path,
        "settings",
        """
        def startup(ui):
            ui.set("name", ui.data["name"] + "さん")
            ui.after(50, lambda u: u.close({"name": u.get("name")}))
        """,
        widgets=[entry("name")],
    )
    # パスは開く側のレイアウトと同じフォルダからの相対パス
    result = main_ui.open_modal("settings.json", data={"name": "太郎"})
    assert result == {"name": "太郎さん"}
    assert main_ui.children == []


def test_open_modal_returns_none_when_closed_without_result(main_ui, tmp_path):
    write_screen(tmp_path, "confirm")
    main_ui.root.after(100, lambda: main_ui.children[0].close())  # × で閉じたのと同じ
    assert main_ui.open_modal("confirm.json") is None


def test_open_modal_closed_in_startup(main_ui, tmp_path):
    write_screen(tmp_path, "quick", "def startup(ui):\n    ui.close('すぐ閉じた')\n")
    assert main_ui.open_modal("quick.json") == "すぐ閉じた"


def test_open_is_not_modal_and_calls_done(main_ui, tmp_path):
    write_screen(tmp_path, "help", widgets=[entry("memo")])
    got = []

    child = main_ui.open("help.json", data=1, done=lambda ui, r: got.append((ui, r)))

    assert isinstance(child.root, tk.Toplevel)
    assert child.data == 1
    assert main_ui.children == [child]
    main_ui.set("name", "開いたままでも操作できる")
    assert main_ui.get("name") == "開いたままでも操作できる"

    assert child.close("結果") is True
    assert got == [(main_ui, "結果")]  # done は開いた側の ui で呼ばれる
    assert main_ui.children == []


def test_each_screen_has_its_own_handlers_and_timers(main_ui, tmp_path):
    write_screen(
        tmp_path,
        "counter",
        """
        count = 0

        def startup(ui):
            global count
            count += 1
            ui.every(1000, lambda u: None)
            ui.data.append(count)
        """,
    )
    seen = []
    a = main_ui.open("counter.json", data=seen)
    b = main_ui.open("counter.json", data=seen)
    assert seen == [1, 1]  # 画面ごとに handlers を読み込むので、グローバル変数も別
    assert len(a.timers) == len(b.timers) == 1

    a.close()
    assert a.timers == {}  # 閉じた画面のタイマーだけ止まる
    assert len(b.timers) == 1


def test_closing_parent_closes_children_without_done(main_ui, tmp_path):
    write_screen(tmp_path, "sub")
    got = []
    child = main_ui.open("sub.json", done=lambda ui, r: got.append(r))

    assert main_ui.close() is True
    assert child._closed
    assert got == []  # 開いた側が閉じる途中なので done は呼ばない


def test_child_shutdown_can_stop_parent_closing(main_ui, tmp_path):
    write_screen(tmp_path, "editing", "def shutdown(ui):\n    return False\n")
    child = main_ui.open("editing.json")

    assert main_ui.close() is False
    assert main_ui.root.winfo_exists()
    assert main_ui.children == [child]


def test_open_missing_layout_raises(main_ui):
    with pytest.raises(FileNotFoundError):
        main_ui.open("no_such_screen.json")
    assert main_ui.children == []


def test_open_modal_closed_while_appearing(main_ui, tmp_path, monkeypatch):
    """表示されるのを待っている間に閉じても、エラーにならず結果を返す（macOS は表示が遅い）"""
    src = "def startup(ui):\n    ui.after(10, lambda u: u.close('閉じた'))\n"
    write_screen(tmp_path, "fast", src)

    def slow_visibility(widget):  # 表示を待つ間にタイマーが動いて、画面が閉じる
        end = time.monotonic() + 0.2
        while time.monotonic() < end:
            widget.update()
            time.sleep(0.01)
        raise tk.TclError("window was deleted before its visibility changed")

    monkeypatch.setattr(tk.Misc, "wait_visibility", slow_visibility)
    assert main_ui.open_modal("fast.json") == "閉じた"
    assert main_ui.children == []
