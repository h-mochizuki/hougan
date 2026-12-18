"""実行側（hougan.ui / screen / widgets）のテスト。画面が無い環境ではスキップする。"""

import threading
import time
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, screen, widgets
from hougan import errors as error_mod
from hougan import ui as ui_mod
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    # 最初の update は、ほかのテストで Tk を何度も作ったあとだと 200ms ほどかかることがある。
    # タイマーの回数を数えるテストがその分遅れないよう、ここで済ませておく
    r.update()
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
    mod = screen.load_handlers(str(EXAMPLES / "screens" / "windows" / "windows.json"), None)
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
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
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


def test_check_handlers_without_handlers_has_no_problem():
    """handlers が無い画面は、書き間違いも無い。
    サンプルの handlers の書き間違いは、test_examples_have_no_problem で確かめる"""
    doc = core.load(str(EXAMPLES / "screens" / "windows" / "windows.json"))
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


def test_set_label(form):
    form.set_label("agree", "規約に同意する")
    assert form.items["agree"][1].cget("text") == "規約に同意する"
    assert form.get("agree") is False  # チェックはそのまま
    form.set_label("title", "新しい見出し")
    assert form.get("title") == "新しい見出し"
    with pytest.raises(TypeError, match="使えるのは、メニューの項目・ボタン・ラベル・チェック"):
        form.set_label("name", "x")


def test_set_values_unknown_id(form):
    with pytest.raises(KeyError, match="もしかして 'name'"):
        form.set_values({"nmae": "x"})


# --- ダイアログ -----------------------------------------------------------


def test_ask_int_asks_again_until_valid(ui, monkeypatch):
    asked, told = [], []

    def answer(answers):
        it = iter(answers)
        asked.clear()
        monkeypatch.setattr(ui, "ask_text", lambda m, t, init: asked.append(init) or next(it))

    monkeypatch.setattr(ui, "alert", lambda message, title: told.append(message))
    answer(["abc", "200", " 40 "])
    assert ui.ask_int("大きさ:", initial=32, min=16, max=96) == 40
    assert asked == ["32", "abc", "200"]  # 前に入力した文字で聞き直す
    assert told == ["16〜96 の整数を入力してください"] * 2
    answer(["x", None])
    assert ui.ask_int("数:") is None  # キャンセル
    assert told[-1] == "整数を入力してください"
    answer(["0", "-3"])
    assert ui.ask_int("数:", max=0) == 0
    answer(["0", "1"])
    assert ui.ask_int("数:", min=1) == 1
    assert told[-1] == "1 以上の整数を入力してください"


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


# --- ラジオ・数値入力・スライダー、追加のイベント -------------------------


def put(root, ui, handlers, wid, t, text="", w=4, h=1):
    wd = {"id": wid, "type": t, "text": text, "x": 0, "y": 0, "w": w, "h": h}
    widgets.make_widget(root, wd, 32, ui, handlers)
    return ui.items[wid][1]


def recorder():
    calls = []
    return calls, lambda name: lambda ui: calls.append(name)


def test_radio_get_set_items_and_event(root, ui):
    calls, rec = recorder()
    w = put(root, ui, handlers_module(on_size=rec("on_size")), "size", "radio", "小,中,大", w=6)
    assert ui.get("size") == "小"  # 最初の項目が選ばれている
    assert ui.items_of("size") == ["小", "中", "大"]

    ui.set("size", "大")
    assert ui.get("size") == "大" and calls == []  # ui.set では呼ばない
    w.winfo_children()[1].invoke()  # 「中」をクリック
    assert ui.get("size") == "中" and calls == ["on_size"]

    ui.set_items("size", ["S", "M"])
    assert ui.items_of("size") == ["S", "M"] and ui.get("size") == "S"
    assert [b.cget("text") for b in w.winfo_children()] == ["S", "M"]


@pytest.mark.parametrize("h, side", [(1, "left"), (3, "top")])
def test_radio_is_vertical_when_tall_enough(root, ui, h, side):
    w = put(root, ui, None, "size", "radio", "小,中,大", h=h)
    assert {b.pack_info()["side"] for b in w.winfo_children()} == {side}


def test_spinbox_value_range_and_event(root, ui):
    calls, rec = recorder()
    w = put(root, ui, handlers_module(on_count=rec("on_count")), "count", "spinbox", "1,5")
    assert ui.get("count") == 1
    ui.set("count", 99)
    assert ui.get("count") == 5  # 範囲に収める
    ui.set("count", 3.6)
    assert ui.get("count") == 4
    assert calls == []

    w.invoke("buttonup")  # ▲ を押す
    assert ui.get("count") == 5 and calls == ["on_count"]

    ui.items["count"][2].set("")
    assert ui.get("count") is None  # 数になっていない


@pytest.mark.parametrize(
    "text, ok", [("", True), ("-", True), ("-12", True), ("3", True), ("a", False), ("1-", False)]
)
def test_spinbox_accepts_only_integers(text, ok):
    assert widgets.build._is_int_input(text) is ok


@pytest.mark.window
def test_scale_value_and_event_only_on_user_move(root, ui):
    calls, rec = recorder()
    w = put(root, ui, handlers_module(on_vol=rec("on_vol")), "vol", "scale", "0,10")
    root.deiconify()  # スライダーの command は、表示されているときだけ呼ばれる
    pump(root, 100)
    assert ui.get("vol") == 0
    ui.set("vol", 20)
    pump(root, 50)  # スライダーの command は後から呼ばれる
    assert ui.get("vol") == 10 and calls == []

    w.set(3)  # ユーザーが動かしたのと同じ
    pump(root, 50)
    assert ui.get("vol") == 3 and calls == ["on_vol"]


@pytest.mark.parametrize("bad", ["", "abc", "1"])
def test_number_range_falls_back_to_default(bad):
    assert core.number_range(bad) == (0, 100)
    assert core.number_range("10,-5") == (-5, 10)


def test_entry_change_event_on_typing_but_not_on_set(root, ui):
    calls, rec = recorder()
    mod = handlers_module(on_name=rec("on_name"), on_name_change=rec("change"))
    w = put(root, ui, mod, "name", "entry")
    ui.set("name", "太郎")
    assert calls == []
    w.insert("end", "さん")  # 入力したのと同じ
    assert calls == ["change"]  # 変わるたびに 1 回
    assert ui.get("name") == "太郎さん"


def test_change_handler_can_rewrite_same_widget_without_loop(root, ui):
    count = []

    def on_name_change(ui):
        count.append(1)
        ui.set("name", ui.get("name").upper())

    w = put(root, ui, handlers_module(on_name_change=on_name_change), "name", "entry")
    w.insert("end", "abc")
    assert ui.get("name") == "ABC" and len(count) == 1


def test_text_change_event(root, ui):
    calls, rec = recorder()
    put(root, ui, handlers_module(on_memo_change=rec("change")), "memo", "text", w=4, h=3)
    tx = ui.items["memo"][1]
    ui.set("memo", "初期値")
    root.update()
    assert calls == []
    tx.insert("end", "あ")
    root.update()
    assert calls == ["change"]
    tx.insert("end", "い")
    root.update()
    assert calls == ["change", "change"]


@pytest.mark.window
def test_listbox_double_click_event(root, ui):
    calls, rec = recorder()
    mod = handlers_module(on_fruit=rec("select"), on_fruit_double=rec("double"))
    w = put(root, ui, mod, "fruit", "listbox", "りんご,みかん", h=3)
    root.deiconify()
    pump(root, 100)
    for _ in range(2):  # すばやく 2 回クリック
        w.listbox.event_generate("<ButtonPress-1>", x=10, y=5)
        w.listbox.event_generate("<ButtonRelease-1>", x=10, y=5)
    pump(root, 50)
    assert calls == ["select", "double"]  # 1 回目で選択、2 回目でダブルクリック
    assert ui.get("fruit") == "りんご"


def test_check_handlers_extra_events():
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
    mod = handlers_module(
        on_name_change=lambda ui: None,  # 入力欄の _change: 正しい
        on_items_double=lambda ui: None,  # リストの _double: 正しい
        on_greet_change=lambda ui: None,  # ボタンに _change は無い
        on_nmae_change=lambda ui: None,  # id の打ち間違い
    )
    assert screen.check_handlers(mod, doc) == [
        "on_greet_change: 'greet' はボタンなので呼ばれません（_change は 入力欄・複数行入力 だけ）",
        "on_nmae_change: id 'nmae' の部品がレイアウトにありません（もしかして 'name'？）",
    ]


@pytest.mark.window
def test_tab_key_follows_layout_order(root, ui):
    """Tab キーで移る順番は、レイアウトの widgets の順（置いた位置ではない）"""
    panel = {
        "cols": 8,
        "rows": 4,
        "widgets": [
            {"id": "b", "type": "entry", "text": "", "x": 0, "y": 2, "w": 3, "h": 1},
            {"id": "skip", "type": "label", "text": "", "x": 0, "y": 0, "w": 2, "h": 1},
            {"id": "a", "type": "entry", "text": "", "x": 0, "y": 0 + 1, "w": 3, "h": 1},
            {"id": "c", "type": "button", "text": "", "x": 4, "y": 0, "w": 2, "h": 1},
        ],
    }
    widgets.build_panel(root, panel, 32, ui, None)
    root.geometry("300x150")
    root.deiconify()  # 表示していない部品には、Tab キーで移れない
    root.update()
    b, a, c = (ui.items[wid][1] for wid in ("b", "a", "c"))
    assert b.tk_focusNext() is a
    assert a.tk_focusNext() is c


def test_check_handlers_widget_without_event():
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
    mod = handlers_module(on_result=lambda ui: None)  # 表示欄は操作しても呼ばれない
    assert screen.check_handlers(mod, doc) == [
        "on_result: 'result' は表示欄なので、操作しても呼ばれません"
    ]


def test_check_handlers_file_reads_without_running(tmp_path):
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
    path = tmp_path / "x_handlers.py"
    path.write_text(
        "raise RuntimeError('実行してはいけない')\n"
        "def on_greet(ui): pass\n"
        "async def on_gret(ui): pass\n"
        "def helper(): pass\n"
        "class C:\n"
        "    def on_zzz(self): pass  # クラスの中は対象外\n"
        "def on_name_change(ui): pass\n",
        encoding="utf-8",
    )
    assert screen.check_handlers_file(str(path), doc) == [
        "on_gret: id 'gret' の部品がレイアウトにありません（もしかして 'greet'？）"
    ]


def test_check_handlers_file_missing_or_broken(tmp_path):
    doc = core.load(EXAMPLES / "screens" / "windows" / "windows.json")
    assert screen.check_handlers_file(str(tmp_path / "none.py"), doc) == []
    path = tmp_path / "x_handlers.py"
    path.write_text("def on_greet(ui)\n    pass\n", encoding="utf-8")
    [problem] = screen.check_handlers_file(str(path), doc)
    assert problem.startswith("x_handlers.py に文法エラーがあります（1 行目")


@pytest.mark.parametrize(
    "layout", sorted(p.relative_to(EXAMPLES).as_posix() for p in EXAMPLES.glob("*/*/*.json"))
)
def test_examples_have_no_problem(layout):
    """examples の画面はどれも、レイアウトの問題も handlers の書き間違いも無い"""
    path = str(EXAMPLES / layout)
    doc = core.load(path)
    assert core.validate(doc, path) == []  # 埋め込むパネルのファイルも読んで調べる
    assert screen.check_handlers(screen.load_handlers(path), doc) == []
    assert screen.check_handlers_file(core.handlers_path(path), doc) == []


def test_widgets_example_opens(root):
    ui = screen.open_window(str(EXAMPLES / "widgets" / "inputs" / "inputs.json"))
    try:
        assert ui.get("order") == "サイズ 小 を 1 個（音量 0）"
        ui.set("query", "ぶ")
        ui.items["query"][1].insert("end", "ど")  # 入力すると絞り込む
        assert ui.items_of("fruits") == ["ぶどう"]
    finally:
        ui.close()


# --- 表 -------------------------------------------------------------------


def test_table_rows_get_set_and_index(root, ui):
    put(root, ui, None, "tbl", "table", "コード,名前", w=8, h=4)
    assert ui.items_of("tbl") == [] and ui.get("tbl") == []
    ui.set_items("tbl", [("001", "りんご"), ["002", 3], "みかん"])
    assert ui.items_of("tbl") == [["001", "りんご"], ["002", "3"], ["みかん"]]  # 文字のまま

    ui.set("tbl", 1)
    assert ui.get("tbl") == ["002", "3"] and ui.selected_index("tbl") == 1
    ui.set("tbl", ["001", "りんご"])  # 同じ値の行を選ぶ
    assert ui.selected_index("tbl") == 0
    for nothing in (None, 9, ["x"]):
        ui.set("tbl", nothing)
        assert ui.get("tbl") == [] and ui.selected_index("tbl") is None

    ui.set("tbl", 0)
    ui.set_items("tbl", [["a", "b"]])  # 入れ替えると選択は外れる
    assert ui.selected_index("tbl") is None
    assert ui.values("tbl") == {"tbl": []}


def test_table_event_only_on_user_selection(root, ui):
    calls, rec = recorder()
    w = put(root, ui, handlers_module(on_tbl=rec("select")), "tbl", "table", "名前", w=8, h=4)
    ui.set_items("tbl", ["a", "b", "c"])
    ui.set("tbl", 2)
    pump(root, 50)
    ui.set("tbl", 2)  # 同じ行を選び直しても
    ui.set_items("tbl", ["x", "y"])  # 選ばれていた行を消しても
    pump(root, 50)
    assert calls == []  # ui.set / ui.set_items では呼ばない

    w.tree.selection_set(w.iids[1])  # 利用者が選んだとき
    pump(root, 50)
    assert calls == ["select"] and ui.get("tbl") == ["y"]


@pytest.mark.window
def test_table_double_click_event(root, ui):
    calls, rec = recorder()
    mod = handlers_module(on_tbl=rec("select"), on_tbl_double=rec("double"))
    w = put(root, ui, mod, "tbl", "table", "名前", w=8, h=4)
    ui.set_items("tbl", ["りんご", "みかん"])
    root.deiconify()
    pump(root, 100)
    x, y, _, _ = w.tree.bbox(w.iids[0])
    for _ in range(2):  # すばやく 2 回クリック
        w.tree.event_generate("<ButtonPress-1>", x=x + 5, y=y + 5)
        w.tree.event_generate("<ButtonRelease-1>", x=x + 5, y=y + 5)
        root.update()  # 1 回目の選択（後から届く）を、2 回目のクリックの前に処理する
    assert calls == ["select", "double"]
    assert ui.get("tbl") == ["りんご"]


@pytest.mark.window
def test_table_columns_fill_width(root, ui):
    w = put(root, ui, None, "tbl", "table", "a,b,c", w=12, h=4)
    root.deiconify()
    pump(root, 100)
    total = sum(w.tree.column(c, "width") for c in w.tree["columns"])
    assert abs(total - w.tree.winfo_width()) <= 3  # 列が表の幅いっぱいに広がる


def test_selected_index_only_for_list_and_table(root, ui):
    put(root, ui, None, "fruit", "listbox", "りんご,みかん", h=3)
    put(root, ui, None, "name", "entry")
    ui.set("fruit", "みかん")
    assert ui.selected_index("fruit") == 1
    with pytest.raises(TypeError):
        ui.selected_index("name")


def test_select_index_for_list_and_table(root, ui):
    calls, rec = recorder()
    h = types.SimpleNamespace(on_nums=rec("nums"), on_tbl=rec("tbl"))
    put(root, ui, h, "nums", "listbox", "3,2,1", h=3)  # 数の項目でも、番号で選ぶ
    put(root, ui, h, "tbl", "table", "a,b", h=3)
    put(root, ui, None, "name", "entry")
    ui.set_items("tbl", [["x", "1"], ["y", "2"]])
    ui.select_index("nums", 2)
    assert ui.get("nums") == "1" and ui.selected_index("nums") == 2
    ui.select_index("tbl", 1)
    assert ui.get("tbl") == ["y", "2"]
    ui.select_index("nums", None)
    assert ui.selected_index("nums") is None
    root.update()
    assert calls == []  # ui.set と同じく、on_<id> は呼ばない
    for bad in (3, -1, True, "1"):
        with pytest.raises(IndexError, match="'nums' に"):
            ui.select_index("nums", bad)
    with pytest.raises(TypeError, match="select_index はリストと表だけ"):
        ui.select_index("name", 0)


# --- クリップボード ---------------------------------------------------------------
@pytest.mark.window
def test_copy_and_paste_text(root):
    """本物のクリップボードを使う（手元で流すと、クリップボードの中身が変わる）"""
    ui = UI(root)
    ui.copy_text("こんにちは 123")
    assert ui.paste_text() == "こんにちは 123"
    ui.copy_text(45.5)  # 文字でなくても、文字にしてコピーする
    assert ui.paste_text() == "45.5"


def test_paste_text_without_text(root, monkeypatch):
    ui = UI(root)

    def no_text(**kw):
        raise tk.TclError('CLIPBOARD selection doesn\'t exist or form "STRING" not defined')

    monkeypatch.setattr(root, "clipboard_get", no_text)
    assert ui.paste_text() == ""


# --- パネルの見出し ---------------------------------------------------------------
def test_panel_text_becomes_a_heading(root):
    inner = {"cols": 3, "rows": 2, "widgets": []}
    panel = {
        "cols": 8,
        "rows": 4,
        "widgets": [
            {"id": "plain", "type": "panel", "text": "", "x": 0, "y": 0, "w": 4, "h": 3,
             "panel": dict(inner)},
            {"id": "titled", "type": "panel", "text": " 設定 ", "x": 4, "y": 0, "w": 4, "h": 3,
             "panel": dict(inner, widgets=[
                 {"id": "name", "type": "entry", "text": "", "x": 0, "y": 0, "w": 3, "h": 1}
             ])},
        ],
    }  # fmt: skip
    ui = UI(root)
    widgets.build_panel(root, panel, 32, ui, None)
    assert ui.outer["plain"].winfo_class() == "Frame"
    titled = ui.outer["titled"]
    assert titled.winfo_class() == "Labelframe" and titled.cget("text") == "設定"
    ui.set("name", "太郎")  # 中の部品は、見出しの無いパネルと同じに使える
    assert ui.get("name") == "太郎"
    ui.hide("titled")
    assert not ui.is_shown("titled")


# --- パネル・タブのスクロールバー -----------------------------------------------------
def scroll_area_of(ui, wid):
    t, w, _ = ui.items[wid]
    if t == "tabs":
        return w.nametowidget(w.tabs()[0])
    return next(c for c in w.winfo_children() if isinstance(c, widgets.ScrollArea))


def container(t, fill=None, title="", inner=None):
    """4×4 マスのパネルかタブ。fill=(横, 縦) なら、中にその大きさのリストを置く"""
    wd = core.make_widget({"panel": core.new_panel(10, 8)}, t, 0, 0, 4, 4)
    sub = wd["panel"] if t == "panel" else wd["tabs"][0]["panel"]
    if t == "panel":
        wd["text"] = title
    if inner:
        sub["cols"], sub["rows"] = inner
    if fill:
        sub["widgets"].append(
            {"id": "lb", "type": "listbox", "text": "", "x": 0, "y": 0, "w": fill[0], "h": fill[1]}
        )
    return wd


@pytest.mark.parametrize(
    ("t", "fill", "title", "inner", "bars"),
    [
        ("panel", None, "", None, (False, False)),  # 置いたばかりの空のパネル
        ("panel", (4, 4), "", None, (False, False)),  # 中を部品で埋めても、はみ出さない
        ("panel", (4, 3), "見出し", None, (False, False)),  # 見出し付きは、下に 1 マス空ける
        ("panel", (4, 4), "見出し", None, (True, True)),  # 見出しの分だけ入りきらない
        ("panel", (3, 6), "", (4, 6), (True, False)),  # 中を大きくして、本当に下にはみ出した
        ("panel", None, "", (6, 6), (False, False)),  # 中は大きいが、部品は無い
        ("tabs", None, "", None, (False, False)),
        ("tabs", (4, 3), "", None, (False, False)),
    ],
)
def test_container_scrollbars_only_when_widgets_overflow(root, t, fill, title, inner, bars):
    wd = container(t, fill, title, inner)
    ui = UI(root)
    widgets.build_panel(root, {"cols": 10, "rows": 8, "widgets": [wd]}, 32, ui, None)
    root.update_idletasks()
    root.update()
    sa = scroll_area_of(ui, wd["id"])
    assert (sa._need_v, sa._need_h) == bars
    if fill and bars == (False, False):  # 部品は端まで見えている（隠れているのは周りの余白だけ）
        pad = widgets.PAD
        assert sa.canvas.coords(sa.win) == [-pad, -pad]
        info = ui.outer["lb"].place_info()
        assert int(info["x"]) + int(info["width"]) - pad <= sa.canvas.winfo_width()
        assert int(info["y"]) + int(info["height"]) - pad <= sa.canvas.winfo_height()


def test_panel_is_placed_on_the_grid_lines_even_after_show(root):
    wd = container("panel")
    ui = UI(root)
    widgets.build_panel(root, {"cols": 10, "rows": 8, "widgets": [wd]}, 32, ui, None)
    full = {"x": "0", "y": "0", "width": "128", "height": "128"}
    info = ui.outer["panel1"].place_info()
    assert {k: info[k] for k in full} == full  # 周りの余白を空けない
    ui.hide("panel1")
    ui.show("panel1")
    info = ui.outer["panel1"].place_info()
    assert {k: info[k] for k in full} == full
