"""runner.py（実行側）のテスト。画面（X11 / WSLg）が無い環境ではスキップする。"""

import time
import tkinter as tk
from pathlib import Path

import pytest

import runner

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def root():
    try:
        r = tk.Tk()
    except tk.TclError:
        pytest.skip("画面が無いのでスキップ")
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass  # テストの中で閉じた


@pytest.fixture
def ui(root):
    return runner.UI(root)


@pytest.fixture
def errors(monkeypatch):
    """report_error をダイアログの代わりに記録だけするものに差し替える"""
    got = []
    monkeypatch.setattr(runner, "report_error", lambda root, where, exc: got.append((where, exc)))
    return got


def pump(root, ms):
    """ms ミリ秒のあいだ Tk のイベントを処理する（タイマーを進める）"""
    end = time.monotonic() + ms / 1000
    while time.monotonic() < end:
        root.update()
        time.sleep(0.005)


# --- タイマー -------------------------------------------------------------


def test_every_repeats_until_cancelled_by_function(root, ui):
    calls = []

    def tick(u):
        calls.append(1)
        if len(calls) == 3:
            u.cancel(tick)

    ui.every(10, tick)
    pump(root, 200)
    assert len(calls) == 3
    assert ui.timers == {}


def test_after_runs_once(root, ui):
    calls = []
    ui.after(10, lambda u: calls.append(1))
    pump(root, 100)
    assert calls == [1]
    assert ui.timers == {}


def test_cancel_by_number(root, ui):
    calls = []
    tid = ui.every(10, lambda u: calls.append(1))
    ui.cancel(tid)
    pump(root, 60)
    assert calls == []


def test_cancel_all(root, ui):
    ui.every(10, lambda u: None)
    ui.after(10, lambda u: None)
    ui.cancel_all()
    assert ui.timers == {}


def test_timer_error_is_reported_once_and_stops(root, ui, errors):
    calls = []

    def bad(u):
        calls.append(1)
        raise ZeroDivisionError

    ui.every(10, bad)
    pump(root, 100)
    assert len(calls) == 1
    assert ui.timers == {}
    assert [(w, type(e)) for w, e in errors] == [("タイマー（bad）", ZeroDivisionError)]


# --- close / shutdown -----------------------------------------------------


def test_close_without_shutdown_destroys(root, ui):
    ui.every(1000, lambda u: None)
    assert ui.close() is True
    assert ui.timers == {}
    with pytest.raises(tk.TclError):
        root.winfo_exists()


def test_close_cancelled_by_shutdown(root, ui):
    ui.shutdown = lambda u: False
    assert ui.close() is False
    assert root.winfo_exists()


def test_close_still_closes_when_shutdown_fails(root, ui, errors):
    def shutdown(u):
        raise RuntimeError("壊れた")

    ui.shutdown = shutdown
    assert ui.close() is True
    assert [w for w, _ in errors] == ["shutdown"]


# --- handlers の読み込み --------------------------------------------------


def test_load_handlers_finds_layout_named_file():
    mod = runner.load_handlers(str(ROOT / "sample.json"), None)
    assert hasattr(mod, "on_greet")


def test_load_handlers_returns_none_when_missing(tmp_path):
    assert runner.load_handlers(str(tmp_path / "x.json"), None) is None


def test_load_handlers_explicit_file(tmp_path):
    path = tmp_path / "my.py"
    path.write_text("def on_ok(ui):\n    pass\n", encoding="utf-8")
    mod = runner.load_handlers(str(tmp_path / "x.json"), str(path))
    assert hasattr(mod, "on_ok")
