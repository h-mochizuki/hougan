"""実行側（gridgui.ui / screen / widgets）のテスト。画面が無い環境ではスキップする。"""

import threading
import time
import tkinter as tk
import types
from pathlib import Path

import pytest

from gridgui import core, screen, widgets
from gridgui import errors as error_mod
from gridgui import ui as ui_mod
from gridgui.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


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
    return UI(root)


@pytest.fixture
def reported(monkeypatch):
    """report_error をダイアログの代わりに記録だけするものに差し替える"""
    got = []
    monkeypatch.setattr(
        error_mod, "report_error", lambda root, where, exc: got.append((where, exc))
    )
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


def test_timer_error_is_reported_once_and_stops(root, ui, reported):
    calls = []

    def bad(u):
        calls.append(1)
        raise ZeroDivisionError

    ui.every(10, bad)
    pump(root, 100)
    assert len(calls) == 1
    assert ui.timers == {}
    assert [(w, type(e)) for w, e in reported] == [("タイマー（bad）", ZeroDivisionError)]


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


def test_close_still_closes_when_shutdown_fails(root, ui, reported):
    def shutdown(u):
        raise RuntimeError("壊れた")

    ui.shutdown = shutdown
    assert ui.close() is True
    assert [w for w, _ in reported] == ["shutdown"]


# --- handlers の読み込み --------------------------------------------------


def test_load_handlers_finds_layout_named_file():
    mod = screen.load_handlers(str(EXAMPLES / "sample.json"), None)
    assert hasattr(mod, "on_greet")


def test_load_handlers_returns_none_when_missing(tmp_path):
    assert screen.load_handlers(str(tmp_path / "x.json"), None) is None


def test_load_handlers_explicit_file(tmp_path):
    path = tmp_path / "my.py"
    path.write_text("def on_ok(ui):\n    pass\n", encoding="utf-8")
    mod = screen.load_handlers(str(tmp_path / "x.json"), str(path))
    assert hasattr(mod, "on_ok")


# --- 重い処理（別スレッド） -----------------------------------------------


def wait_until(root, cond, timeout_ms=2000):
    end = time.monotonic() + timeout_ms / 1000
    while not cond() and time.monotonic() < end:
        root.update()
        time.sleep(0.005)
    return cond()


def test_run_in_thread_calls_done_on_main_thread(root, ui):
    got = []

    def work():
        return threading.current_thread() is threading.main_thread(), 42

    def done(u, result):
        got.append((result, threading.current_thread() is threading.main_thread()))

    ui.run_in_thread(work, done)
    assert wait_until(root, lambda: got)
    assert got == [((False, 42), True)]  # work は別スレッド、done は画面側


def test_post_from_thread_runs_on_main_thread(root, ui):
    seen = []

    def work():
        for i in range(3):
            ui.post(lambda u, v: seen.append((v, threading.current_thread().name)), i)

    ui.run_in_thread(work)
    assert wait_until(root, lambda: len(seen) == 3)
    assert seen == [(0, "MainThread"), (1, "MainThread"), (2, "MainThread")]


def test_run_in_thread_reports_error_in_work(root, ui, reported):
    def heavy():
        raise OSError("読めない")

    done = []
    ui.run_in_thread(heavy, lambda u, r: done.append(r))
    assert wait_until(root, lambda: reported)
    assert [(w, type(e)) for w, e in reported] == [("スレッド（heavy）", OSError)]
    assert done == []  # 失敗したら done は呼ばない


def test_error_in_done_is_reported(root, ui, reported):
    def show(u, result):
        raise ValueError(result)

    ui.run_in_thread(lambda: "x", show)
    assert wait_until(root, lambda: reported)
    assert [w for w, _ in reported] == ["show"]


# --- 部品の値 -------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [(40, 40), (33.6, 34), ("70", 70), (150, 100), (-5, 0)],
)
def test_progress_value_is_int_within_0_to_100(root, ui, value, expected):
    wd = {"id": "bar", "type": "progress", "text": "", "x": 0, "y": 0, "w": 3, "h": 1}
    widgets.make_widget(root, wd, 32, ui, None)
    ui.set("bar", value)
    assert ui.get("bar") == expected
    assert type(ui.get("bar")) is int


# --- handlers の書き間違い -----------------------------------------------


def handlers_module(**funcs):
    return types.SimpleNamespace(**funcs)


def test_check_handlers_reports_unknown_id_with_suggestion():
    doc = core.load(EXAMPLES / "sample.json")
    mod = handlers_module(
        on_greet=lambda ui: None,  # 正しい
        on_gret=lambda ui: None,  # 打ち間違い
        on_zzz=lambda ui: None,  # 似た id も無い
        startup=lambda ui: None,  # on_ 以外は対象外
        on_text="関数ではない",  # 関数以外は対象外
    )
    assert screen.check_handlers(mod, doc) == [
        "on_gret: id 'gret' の部品がレイアウトにありません（もしかして 'greet'？）",
        "on_zzz: id 'zzz' の部品がレイアウトにありません",
    ]


def test_check_handlers_sample_has_no_problem():
    doc = core.load(EXAMPLES / "sample.json")
    assert (
        screen.check_handlers(screen.load_handlers(str(EXAMPLES / "sample.json"), None), doc) == []
    )
    assert screen.check_handlers(None, doc) == []


def test_unknown_id_error_message(root, ui):
    widgets.make_widget(
        root,
        {"id": "greet", "type": "button", "text": "", "x": 0, "y": 0, "w": 2, "h": 1},
        32,
        ui,
        None,
    )
    with pytest.raises(KeyError) as e:
        ui.get("gret")
    assert str(e.value) == "id 'gret' の部品はレイアウトにありません（もしかして 'greet'？）"


def test_load_handlers_uses_shared_handlers_py(tmp_path):
    (tmp_path / "handlers.py").write_text("def on_x(ui):\n    pass\n", encoding="utf-8")
    mod = screen.load_handlers(str(tmp_path / "screen.json"), None)
    assert hasattr(mod, "on_x")


@pytest.mark.parametrize("t", ["panel", "tabs"])
def test_get_set_on_container_gives_clear_error(root, ui, t):
    wd = {"id": "side", "type": t, "text": "", "x": 0, "y": 0, "w": 4, "h": 4}
    core.fix_children(wd)
    widgets.make_widget(root, wd, 32, ui, None)
    name = core.WIDGET_TYPES[t][0]

    with pytest.raises(TypeError) as e:
        ui.get("side")
    assert str(e.value) == (
        f"'side' は{name}なので値を持ちません（ui.get は使えません）。"
        "中の部品の id を指定してください"
    )
    with pytest.raises(TypeError, match=r"ui\.set は使えません"):
        ui.set("side", "x")


# --- フォームの値をまとめて読み書きする -----------------------------------


@pytest.fixture
def form(root, ui):
    def w(wid, t, text="", x=0):
        widgets.make_widget(
            root, {"id": wid, "type": t, "text": text, "x": x, "y": 0, "w": 4, "h": 3}, 32, ui, None
        )

    w("title", "label", "見出し")
    w("name", "entry")
    w("memo", "text")
    w("agree", "checkbox", "同意")
    w("color", "combobox", "赤,青")
    w("fruit", "listbox", "りんご,みかん")
    w("result", "display")
    w("bar", "progress")
    return ui


def test_values_returns_input_widgets_only(form):
    form.set("name", "太郎")
    form.set("agree", True)
    form.set("fruit", "みかん")
    form.set("result", "表示欄は入らない")

    assert form.values() == {
        "name": "太郎",
        "memo": "",
        "agree": True,
        "color": "赤",
        "fruit": "みかん",
    }


def test_values_with_ids(form):
    form.set("result", "OK")
    assert form.values("result", "bar") == {"result": "OK", "bar": 0}


def test_set_values_roundtrip(form):
    data = {"name": "花子", "memo": "1行目\n2行目", "agree": True, "color": "青", "fruit": "りんご"}
    form.set_values(data)
    assert form.values() == data


def test_set_values_unknown_id(form):
    with pytest.raises(KeyError, match="もしかして 'name'"):
        form.set_values({"nmae": "x"})


# --- ダイアログ -----------------------------------------------------------


def test_dialogs_use_screen_as_parent_and_normalize_cancel(root, ui, monkeypatch):
    calls = []

    def fake(result):
        def f(*args, **kwargs):
            calls.append((args, kwargs))
            return result

        return f

    monkeypatch.setattr(ui_mod.messagebox, "showinfo", fake("ok"))
    monkeypatch.setattr(ui_mod.messagebox, "askyesno", fake(True))
    monkeypatch.setattr(ui_mod.simpledialog, "askstring", fake(None))
    monkeypatch.setattr(ui_mod.filedialog, "askopenfilename", fake(""))  # キャンセル
    monkeypatch.setattr(ui_mod.filedialog, "asksaveasfilename", fake("/tmp/a.json"))

    assert ui.alert("保存しました") is None
    assert ui.confirm("閉じますか？") is True
    assert ui.ask_text("名前は？", initial="太郎") is None
    assert ui.ask_open_file(filetypes=[("JSON", "*.json")]) is None
    assert ui.ask_save_file(default_ext=".json") == "/tmp/a.json"

    assert all(kw["parent"] is root for _, kw in calls)  # どれも画面を親にする
    assert calls[0][0] == ("お知らせ", "保存しました")
    assert calls[2][1]["initialvalue"] == "太郎"
    assert calls[3][1]["filetypes"] == [("JSON", "*.json")]
    assert calls[4][1]["defaultextension"] == ".json"
