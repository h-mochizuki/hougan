"""入門向けのサンプル（examples/tutorial/todo・tutorial/notes・apps/calc・apps/stopwatch）のテスト。
画面は withdraw した root の上に組み立て（ウィンドウを出さない）、handlers の関数を直接呼ぶ。"""

import json
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import core, menu, screen, widgets
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def root(make_root):
    r = make_root()
    r.withdraw()
    yield r
    try:
        r.destroy()
    except tk.TclError:
        pass


def open_example(root, folder):
    """examples/<分類>/<名前>/<名前>.json を組み立てて (ui, handlers) を返す。
    startup はまだ呼ばない。folder は "apps/calc" のように、examples からのフォルダ"""
    name = folder.rsplit("/", 1)[-1]
    path = str(EXAMPLES / folder / f"{name}.json")
    doc, handlers = core.load(path), screen.load_handlers(path)
    ui = UI(root, layout_path=path)
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, handlers)
    return ui, handlers


# ---------------------------------------------------------------- ToDo 帳
@pytest.fixture
def todo(root, tmp_path, monkeypatch):
    ui, h = open_example(root, "tutorial/todo")
    monkeypatch.setattr(h, "DATA_FILE", str(tmp_path / "todo_data.json"))
    alerts = []
    monkeypatch.setattr(ui, "alert", lambda message, title="": alerts.append(message))
    monkeypatch.setattr(ui, "confirm", lambda message, title="": True)
    h.startup(ui)
    return ui, h, alerts


def add(ui, h, text):
    ui.set("task", text)
    h.on_add(ui)


def test_todo_add_done_remove(todo):
    ui, h, alerts = todo
    assert ui.items_of("tasks") == [] and ui.get("count") == "残り 0 件（全部で 0 件）"
    assert not ui.is_enabled("done") and not ui.is_enabled("clear_done")
    add(ui, h, "牛乳を買う")
    ui.set("task", "手紙を出す")
    h.on_task(ui)  # Enter でも追加
    assert ui.items_of("tasks") == ["☐ 牛乳を買う", "☐ 手紙を出す"]
    assert ui.get("task") == "" and ui.get("count") == "残り 2 件（全部で 2 件）"

    add(ui, h, "  ")
    add(ui, h, "牛乳を買う")
    assert alerts == ["やることを書いてください", "「牛乳を買う」はもうあります"]
    assert len(ui.items_of("tasks")) == 2

    ui.set("tasks", "☐ 牛乳を買う")
    h.on_tasks(ui)
    assert ui.is_enabled("done") and ui.is_enabled("remove")
    h.on_tasks_double(ui)  # 完了にする（選んだまま）
    assert ui.items_of("tasks")[0] == "☑ 牛乳を買う" and ui.get("tasks") == "☑ 牛乳を買う"
    assert ui.get("count") == "残り 1 件（全部で 2 件）" and ui.is_enabled("clear_done")
    h.on_done(ui)  # 戻す
    assert ui.items_of("tasks")[0] == "☐ 牛乳を買う"
    h.on_done(ui)

    h.on_clear_done(ui)
    assert ui.items_of("tasks") == ["☐ 手紙を出す"] and not ui.is_enabled("clear_done")
    ui.set("tasks", "☐ 手紙を出す")
    h.on_remove(ui)
    assert ui.items_of("tasks") == [] and not ui.is_enabled("remove")


def test_todo_saves_and_loads(todo, root, tmp_path, monkeypatch):
    ui, h, _ = todo
    add(ui, h, "牛乳を買う")
    ui.set("tasks", "☐ 牛乳を買う")
    h.on_done(ui)
    saved = json.loads((tmp_path / "todo_data.json").read_text(encoding="utf-8"))
    assert saved == [{"text": "牛乳を買う", "done": True}]

    h.tasks.clear()  # 開き直したことにして、ファイルから読み込む
    h.startup(ui)
    assert ui.items_of("tasks") == ["☑ 牛乳を買う"]


# ---------------------------------------------------------------- ノート
@pytest.fixture
def notes(root, tmp_path, monkeypatch):
    """(ui, handlers, 知らせた文, 出した右クリックメニュー, 保存のファイル)。
    名前を聞かれたら answers の先頭から答える（空なら「やめた」）"""
    ui, h = open_example(root, "tutorial/notes")
    data = tmp_path / "notes_data.json"
    monkeypatch.setattr(h, "DATA_FILE", str(data))
    alerts, popups, answers = [], [], []
    monkeypatch.setattr(ui, "alert", lambda message, title="": alerts.append(message))
    monkeypatch.setattr(ui, "confirm", lambda message, title="": True)
    monkeypatch.setattr(ui, "popup", popups.append)
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: answers.pop(0) if answers else None)
    h.startup(ui)
    return types.SimpleNamespace(
        ui=ui, h=h, alerts=alerts, popups=popups, answers=answers, data=data
    )


def saved(n):
    return json.loads(n.data.read_text(encoding="utf-8"))


def test_notes_start_with_examples(notes):
    ui = notes.ui
    assert ui.items_of("notes") == [("買い物", ["週末"]), ("仕事", ["会議"])]
    assert ui.tree("notes").is_open(["買い物"]) and ui.tree("notes").is_open(["仕事"])
    assert not ui.is_enabled("body") and ui.get("status").startswith("メモを選ぶと")


def test_notes_select_and_edit(notes, root):
    ui, h = notes.ui, notes.h
    ui.set("notes", ["買い物", "週末"])
    h.on_notes(ui)
    assert ui.get("body") == "牛乳\nパン\nたまご" and ui.is_enabled("body")
    assert ui.get("status") == "買い物 / 週末"
    root.update()  # 本文を入れたときの <<Modified>> が来ても、何も変わらない
    assert h.notes["買い物"]["週末"] == "牛乳\nパン\nたまご"

    ui.set("body", "牛乳\nパン")
    h.on_body_change(ui)  # 書き換えると、すぐに保存する
    assert saved(notes)["買い物"]["週末"] == "牛乳\nパン"

    ui.set("notes", ["仕事"])  # 分類を選ぶと、本文は空で書けない
    h.on_notes(ui)
    assert ui.get("body") == "" and not ui.is_enabled("body")
    h.on_body_change(ui)  # 分類を選んでいるときは何もしない
    root.update()
    assert h.notes["仕事"] == {"会議": "10 時から 会議室 A"}


def test_notes_right_click_new_rename_delete(notes):
    ui, h = notes.ui, notes.h
    h.on_notes_right(ui)
    assert notes.popups == ["note_menu"]

    notes.answers[:] = ["本"]
    h.on_new_group(ui)
    assert ui.selected_path("notes") == ["本"] and list(h.notes) == ["買い物", "仕事", "本"]
    notes.answers[:] = ["読みたい本"]
    h.on_new_note(ui)  # 選んでいる分類に作り、選ぶ
    assert ui.selected_path("notes") == ["本", "読みたい本"] and ui.is_enabled("body")
    assert saved(notes)["本"] == {"読みたい本": ""}

    notes.answers[:] = ["読みたい本"]
    h.on_new_note(ui)  # メモを選んでいても、その分類に。同じ名前は知らせる
    assert notes.alerts == ["「読みたい本」はもうあります"]
    h.on_new_note(ui)  # やめた（None）
    assert list(h.notes["本"]) == ["読みたい本"]

    ui.set("notes", ["買い物"])
    notes.answers[:] = ["かいもの"]
    h.on_rename(ui)  # 分類の名前を変えても、並びはそのまま
    assert list(h.notes) == ["かいもの", "仕事", "本"] and ui.selected_path("notes") == ["かいもの"]
    ui.set("notes", ["本", "読みたい本"])
    notes.answers[:] = ["読んだ本"]
    h.on_rename(ui)
    assert ui.selected_path("notes") == ["本", "読んだ本"] and saved(notes)["本"] == {
        "読んだ本": ""
    }

    h.on_delete(ui)
    assert h.notes["本"] == {} and ui.selected_path("notes") is None
    ui.set("notes", ["仕事"])
    h.on_delete(ui)  # 分類は、中のメモごと
    assert list(saved(notes)) == ["かいもの", "本"]


def test_notes_new_note_needs_a_group(notes):
    ui, h = notes.ui, notes.h
    h.on_new_note(ui)
    assert notes.alerts == ["メモを作る分類を、右クリックで選んでください"]


def test_notes_keys_and_reopen(notes, root):
    ui, h = notes.ui, notes.h
    ui.set("notes", ["仕事", "会議"])
    notes.answers[:] = ["定例会議"]
    ui._widget_keys[("notes", menu.parse_key("F2"))]()  # F2 キー: 名前を変える
    assert ui.selected_path("notes") == ["仕事", "定例会議"]
    ui.set("notes", ["買い物", "週末"])
    ui._widget_keys[("notes", menu.parse_key("Delete"))]()  # Delete キー: 消す
    assert h.notes == {"買い物": {}, "仕事": {"定例会議": "10 時から 会議室 A"}}

    h.startup(ui)  # 開き直すと、保存したものを読む
    assert ui.items_of("notes") == ["買い物", ("仕事", ["定例会議"])]


# ---------------------------------------------------------------- 電卓
CALC_KEYS = {
    **{str(n): f"on_n{n}" for n in range(10)},
    ".": "on_dot", "+": "on_add", "-": "on_sub", "*": "on_mul", "/": "on_div",
    "=": "on_equals", "C": "on_clear", "<": "on_back",
}  # fmt: skip


@pytest.fixture
def calc(root):
    ui, h = open_example(root, "apps/calc")
    h.startup(ui)

    def press(keys):
        for k in keys.split():
            for ch in k if k != "C" else [k]:
                getattr(h, CALC_KEYS[ch])(ui)
        return ui.get("screen")

    return press


@pytest.mark.parametrize(
    ("keys", "shown"),
    [
        ("1 2 + 3 4 =", "46"),
        ("0 . 1 + 0 . 2 =", "0.3"),  # Decimal なので 0.30000000000000004 にならない
        ("1 0 / 4 =", "2.5"),
        ("1 / 3 =", "0.333333333333"),
        ("2 + 3 * 4 =", "20"),  # 押した順に計算する（2 + 3 = 5、5 × 4 = 20）
        ("5 - 8 =", "-3"),
        ("0 0 7", "7"),  # 先頭の 0 は置き換える
        ("1 . . 5", "1.5"),  # 小数点は 1 つだけ
        ("1 2 3 <", "12"),
        ("1 2 C", "0"),
        ("9 / 0 =", "0 では割れません"),
        ("9 / 0 = 2 + 3 =", "5"),  # エラーのあとも続けて使える
        ("2 * 3 = + 1 =", "7"),  # 答えに続けて計算する
    ],
)
def test_calc(calc, keys, shown):
    assert calc(keys) == shown


@pytest.mark.parametrize(
    ("copied", "shown", "plus_one"),
    [
        ("1,234.50", "1234.5", "1235.5"),  # 桁区切りの , は無視する
        ("  42\n", "42", "43"),
        ("abc", "12", "13"),  # 数でなければ、表示はそのまま
        ("NaN", "12", "13"),
        ("", "12", "13"),  # クリップボードが空
    ],
)
def test_calc_copy_and_paste(root, monkeypatch, copied, shown, plus_one):
    ui, h = open_example(root, "apps/calc")
    clipboard = []  # 本物のクリップボードは使わない
    monkeypatch.setattr(ui, "copy_text", clipboard.append)
    monkeypatch.setattr(ui, "paste_text", lambda: copied)
    h.startup(ui)
    h.on_n1(ui)
    h.on_n2(ui)
    h.on_key_ctrl_c(ui)
    assert clipboard == ["12"]
    h.on_key_ctrl_v(ui)
    assert ui.get("screen") == shown
    h.on_add(ui)  # 貼り付けた数で計算を続けられる
    h.on_n1(ui)
    h.on_equals(ui)
    assert ui.get("screen") == plus_one


# ---------------------------------------------------------------- ストップウォッチ
def test_stopwatch(root, monkeypatch):
    ui, h = open_example(root, "apps/stopwatch")
    now = [100.0]
    monkeypatch.setattr(h, "clock", lambda: now[0])
    h.startup(ui)
    assert ui.get("time") == "0:00.0"
    assert ui.is_enabled("start") and not ui.is_enabled("stop") and not ui.is_enabled("reset")

    h.on_start(ui)
    assert not ui.is_enabled("start") and ui.is_enabled("stop") and ui.is_enabled("lap")
    assert any(fn is h.tick for fn, _ in ui.timers.values())  # 0.1 秒ごとに tick を呼ぶ
    now[0] += 12.34
    h.tick(ui)
    assert ui.get("time") == "0:12.3"
    h.on_lap(ui)
    now[0] += 63.0
    h.on_stop(ui)
    assert ui.timers == {}  # 止めたらタイマーも止まる
    assert ui.get("time") == "1:15.3" and ui.items_of("laps") == ["1.  0:12.3"]
    assert ui.is_enabled("start") and ui.is_enabled("reset") and not ui.is_enabled("lap")

    now[0] += 50.0  # 止まっている間は進まない
    h.on_start(ui)
    now[0] += 1.0
    h.on_stop(ui)
    assert ui.get("time") == "1:16.3"

    h.on_reset(ui)
    assert ui.get("time") == "0:00.0" and ui.items_of("laps") == []
    assert not ui.is_enabled("reset")
