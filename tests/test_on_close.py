"""閉じたときの後片付け（ui.on_close）と、別スレッドの処理の終わりを待って閉じるテスト。
画面は withdraw したまま（ウィンドウを出さない）。"""

import threading
import time
import tkinter as tk

import pytest

from hougan import core, screen
from hougan import ui as ui_module
from hougan.ui import UI


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


def hidden_toplevel(root):
    win = tk.Toplevel(root)
    win.withdraw()  # 画面に出さない
    return win


def pump_until(cond, root, limit=5.0):
    """Tk のイベントを回しながら cond() が True になるのを待つ"""
    end = time.monotonic() + limit
    while not cond():
        if time.monotonic() > end:
            raise AssertionError("待ちきれませんでした")
        try:
            root.update()
        except tk.TclError:
            pass  # アプリごと消えた
        time.sleep(0.01)


def gone(win):
    try:
        return not win.winfo_exists()
    except tk.TclError:
        return True


# ---------------------------------------------------------------- 登録と解除
def test_on_close_called_once_in_reverse_order(root):
    ui = UI(root)
    log = []
    first = ui.on_close(lambda u: log.append("first"))
    assert callable(first)

    @ui.on_close
    def second(u):
        log.append(("second", u is ui))

    assert ui.close() is True
    assert log == [("second", True), "first"]
    ui.close()
    assert len(log) == 2  # 1 回だけ


def test_remove_on_close(root):
    ui = UI(root)
    log = []

    def release(u):
        log.append("release")

    ui.on_close(release)
    ui.on_close(release)
    assert ui.remove_on_close(release) is True
    assert ui.remove_on_close(release) is True
    assert ui.remove_on_close(release) is False  # もう登録が無い
    ui.close()
    assert log == []


def test_on_close_needs_function(root):
    with pytest.raises(TypeError, match="関数 fn"):
        UI(root).on_close("close_db")


def test_error_in_one_does_not_stop_others(root, monkeypatch):
    reported = []
    monkeypatch.setattr(
        ui_module.errors, "report_error", lambda win, where, e: reported.append((where, str(e)))
    )
    ui = UI(root)
    log = []

    def close_db(u):
        raise OSError("切れています")

    ui.on_close(lambda u: log.append("unlock"))
    ui.on_close(close_db)
    ui.close()
    assert reported == [("close_db", "切れています")]
    assert log == ["unlock"]


def test_after_shutdown_and_widgets_still_readable(root, tmp_path):
    doc = core.new_doc()
    doc["panel"]["widgets"] = [
        {"type": "entry", "id": "name", "x": 0, "y": 0, "w": 3, "h": 1, "text": "太郎"}
    ]
    layout = tmp_path / "w.json"
    core.save(str(layout), doc)
    win = hidden_toplevel(root)
    ui = screen.open_window(str(layout), master=win, frame=True)
    log = []
    ui.shutdown = lambda u: log.append("shutdown")
    ui.on_close(lambda u: log.append(("on_close", u.get("name"))))  # 部品はまだ読める
    ui.close()
    assert log == ["shutdown", ("on_close", "太郎")]


def test_not_called_when_close_is_cancelled(root):
    ui = UI(root)
    log = []
    ui.on_close(lambda u: log.append("on_close"))
    ui.shutdown = lambda u: False
    assert ui.close() is False
    assert log == []


def test_called_when_window_destroyed_directly(root, tmp_path):
    """埋め込んだ先のアプリが、ui.close を通さずに画面を消したときも呼ぶ"""
    layout = tmp_path / "e.json"
    core.save(str(layout), core.new_doc())
    ui = screen.open_window(str(layout), master=root, frame=True)
    log = []
    ui.on_close(lambda u: log.append("on_close"))
    ui.root.destroy()
    assert log == ["on_close"]
    assert ui.is_closing()


# ---------------------------------------------------------------- 別スレッドの処理
def test_waits_for_thread_before_cleanup(root):
    ui = UI(hidden_toplevel(root))
    log = []
    started = threading.Event()

    def work():
        started.set()
        while not ui.is_closing():  # 閉じる合図を待つ
            time.sleep(0.01)
        time.sleep(0.1)  # 区切りのよいところまで少しかかる
        log.append("thread end")

    ui.on_close(lambda u: log.append("on_close"))
    assert ui.run_in_thread(work) is not None
    started.wait(2)
    assert ui.close() is True
    assert ui.is_closing()
    assert not gone(ui.root)  # まだ消していない（隠して待っている）
    assert ui.root.state() == "withdrawn"
    assert log == []
    pump_until(lambda: gone(ui.root), root)
    assert log == ["thread end", "on_close"]


def test_closes_without_waiting_when_no_thread(root):
    ui = UI(hidden_toplevel(root))
    ui.run_in_thread(lambda: None)
    pump_until(lambda: not ui._threads, root)
    ui.close()
    assert gone(ui.root)  # すぐ消える


def test_gives_up_after_thread_wait(root, capsys):
    ui = UI(hidden_toplevel(root))
    ui.thread_wait = 0.2
    release = threading.Event()
    log = []
    ui.run_in_thread(lambda: release.wait(5))  # 合図を見ない処理
    ui.on_close(lambda u: log.append("on_close"))
    start = time.monotonic()
    ui.close()
    pump_until(lambda: gone(ui.root), root)
    assert 0.15 <= time.monotonic() - start < 2
    assert log == ["on_close"]
    assert "0.2 秒待っても別スレッドの処理が終わらない" in capsys.readouterr().err
    release.set()


def test_no_new_thread_while_closing(root):
    ui = UI(hidden_toplevel(root))
    release = threading.Event()
    ui.run_in_thread(lambda: release.wait(5))
    ui.close()
    assert ui.run_in_thread(lambda: None) is None
    release.set()
    pump_until(lambda: gone(ui.root), root)


def test_done_not_called_after_close(root):
    ui = UI(hidden_toplevel(root))
    log = []
    go = threading.Event()
    ui.run_in_thread(lambda: go.wait(5) and "結果", done=lambda u, r: log.append(r))
    ui.close()
    go.set()
    pump_until(lambda: gone(ui.root), root)
    root.update()
    assert log == []  # 画面はもう無いので、done は呼ばない


def test_main_window_waits_for_closing_child(root):
    """メイン画面を閉じるときは、閉じる途中の画面（別スレッドの処理を待っている）も待つ"""
    main = UI(root)
    child = UI(hidden_toplevel(root), parent=main)
    main.children.append(child)
    log = []
    go = threading.Event()

    def work():
        go.wait(5)
        log.append("thread end")

    child.run_in_thread(work)
    child.on_close(lambda u: log.append("child on_close"))
    main.on_close(lambda u: log.append("main on_close"))
    child.close()
    main.close()
    assert not gone(root)  # 子の処理が終わるまで、アプリを終わらせない
    root.after(100, go.set)
    pump_until(lambda: gone(root), root)
    assert log == ["thread end", "child on_close", "main on_close"]


def test_destroyed_directly_waits_for_thread(root, tmp_path):
    layout = tmp_path / "e.json"
    core.save(str(layout), core.new_doc())
    ui = screen.open_window(str(layout), master=root, frame=True)
    log = []

    def work():
        while not ui.is_closing():
            time.sleep(0.01)
        log.append("thread end")

    ui.run_in_thread(work)
    ui.on_close(lambda u: log.append("on_close"))
    ui.root.destroy()  # アプリ側が直接消す
    assert log == ["thread end", "on_close"]
