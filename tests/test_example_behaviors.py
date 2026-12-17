"""サンプルの動きのテスト（入力の見本・画像・画面を開く・メモ帳・ファイルの一覧）。
画面は withdraw した root の上に組み立て（ウィンドウを出さない）、handlers の関数を直接呼ぶ。
ダイアログ・別の画面・ブラウザは差し替える。

ほかのサンプルの動きは、test_intro_examples.py（ToDo 帳・電卓・ストップウォッチ）、
test_canvas.py（お絵描き・図形）、test_layout_example.py、test_custom.py、
test_example_handlers.py（あいさつ・表）にある。
"""

import datetime
import json
import time
import tkinter as tk
import types
from pathlib import Path

import pytest

from hougan import menu
from hougan import ui as ui_module

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def dialogs(monkeypatch):
    """ui.alert / ui.confirm の差し替え。alerts に知らせた文が入り、confirm は answer を返す"""
    state = type("Dialogs", (), {"alerts": [], "asked": [], "answer": True})()

    def install(ui):
        monkeypatch.setattr(ui, "alert", lambda message, title="": state.alerts.append(message))

        def confirm(message, title=""):
            state.asked.append(message)
            return state.answer

        monkeypatch.setattr(ui, "confirm", confirm)
        return state

    return install


def wait_until(root, condition, seconds=5):
    """condition() が真になるまで、画面の処理を回しながら待つ（スレッドの結果を受け取るため）"""
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "待っても終わりませんでした"
        root.update()
        time.sleep(0.01)


# ---------------------------------------------------------------- 入力の見本（widgets/inputs）
def test_inputs_order_follows_the_choices(open_example):
    ui, h = open_example("widgets/inputs")
    assert ui.get("order") == "サイズ 小 を 1 個（音量 0）"
    ui.set("size", "大")
    h.on_size(ui)
    ui.set("count", 4)
    h.on_count(ui)
    ui.set("vol", 30)
    h.on_vol(ui)
    assert ui.get("order") == "サイズ 大 を 4 個（音量 30）"


def test_inputs_filter_select_and_memo(open_example):
    ui, h = open_example("widgets/inputs")
    everything = ui.items_of("fruits")
    ui.items["query"][1].insert("end", "ご")  # 打ち込むと on_query_change が呼ばれる
    hits = [f for f in everything if "ご" in f]
    assert ui.items_of("fruits") == hits and ui.get("result") == f"{len(hits)} 件"
    ui.items["query"][1].delete(0, "end")  # 消すと全部に戻る
    assert ui.items_of("fruits") == everything

    ui.set("fruits", everything[0])
    h.on_fruits(ui)
    assert ui.get("result") == f"選択: {everything[0]}"
    h.on_fruits_double(ui)  # ダブルクリックでメモに書き足す
    h.on_fruits_double(ui)
    assert ui.get("memo") == f"{everything[0]}\n" * 2
    h.on_memo_change(ui)
    assert ui.get("result") == f"メモ: {len(ui.get('memo'))} 文字"


# ---------------------------------------------------------------- 画像（widgets/image）
def test_image_switches_pictures(open_example):
    ui, h = open_example("widgets/image")
    assert ui.get("pic") == "images/sun.png"
    assert ui.get("info") == "いまの画像: 太陽（images/sun.png）"
    h.on_moon(ui)
    assert ui.get("pic") == "images/moon.png" and "月" in ui.get("info")
    h.on_pic(ui)  # 画像をクリックすると、もう一方に切り替わる
    assert ui.get("pic") == "images/sun.png"
    h.on_pic(ui)
    assert ui.get("pic") == "images/moon.png"
    h.on_sun(ui)
    assert ui.get("pic") == "images/sun.png"


@pytest.mark.parametrize("opened", [True, False])
def test_image_opens_docs(open_example, dialogs, monkeypatch, opened):
    ui, h = open_example("widgets/image")
    shown = dialogs(ui)
    urls = []
    monkeypatch.setattr(ui, "open_url", lambda url: urls.append(url) or opened)
    h.on_docs(ui)
    assert urls == ["https://docs.python.org/ja/3/library/tkinter.html"]
    assert shown.alerts == ([] if opened else ["ブラウザを開けませんでした"])


# ---------------------------------------------------------------- 画面を開く（screens/windows）
def test_windows_startup_loads_with_a_timer(open_example):
    ui, h = open_example("screens/windows")
    assert ui.items_of("items")[-1] == "もも"
    assert ui.get("result") == "読み込み中…"
    assert any(fn is h.loading for fn, _ in ui.timers.values())
    for _ in range(20):  # 100 ミリ秒ごとに 5 ずつ進む
        h.loading(ui)
    assert ui.get("bar") == 100 and ui.timers == {}  # 100% で止まる
    assert ui.get("result") == "名前を入れて「あいさつ」を押してください"


def test_windows_list_add_and_select(open_example):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    before = ui.items_of("items")
    ui.set("newitem", "  なし  ")
    h.on_add(ui)
    assert ui.items_of("items") == before + ["なし"] and ui.get("newitem") == ""
    ui.set("newitem", "   ")
    h.on_add(ui)  # 空なら足さない
    assert ui.items_of("items") == before + ["なし"]
    ui.set("items", "なし")
    h.on_items(ui)
    assert ui.get("memo").startswith("選択: なし")


def test_windows_heavy_work_runs_in_a_thread(open_example, root, monkeypatch):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    monkeypatch.setattr(h.time, "sleep", lambda s: None)  # 3 秒かかる処理を、すぐ終わらせる
    ui.set("name", "花子")
    h.on_sb1(ui)
    assert not ui.is_enabled("sb1")  # 終わるまで押せない
    assert ui.get("result").startswith("処理中")
    wait_until(root, lambda: ui.is_enabled("sb1"))
    assert ui.get("result") == "花子さんの処理が終わりました"
    assert ui.get("bar") == 100  # 進み具合は ui.post で画面側に届く


@pytest.mark.parametrize(
    ("answer", "name", "result"),
    [
        ({"name": "次郎"}, "次郎", "名前を「次郎」にしました"),
        (None, "花子", "名前の設定をキャンセルしました"),
    ],
)
def test_windows_modal_settings(open_example, monkeypatch, answer, name, result):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    ui.set("name", "花子")
    opened = []
    monkeypatch.setattr(
        ui, "open_modal", lambda layout, data=None: opened.append((layout, data)) or answer
    )
    h.on_sb2(ui)
    assert opened == [("settings.json", {"name": "花子"})]  # 今の名前を渡して開く
    assert ui.get("name") == name and ui.get("result") == result


def test_windows_opens_about_without_waiting(open_example, monkeypatch):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    opened = []
    monkeypatch.setattr(
        ui, "open", lambda layout, data=None, done=None: opened.append((layout, done))
    )
    h.on_sb3(ui)
    [(layout, done)] = opened
    assert layout == "about.json"
    done(ui, None)  # 閉じたら呼ばれる
    assert ui.get("result") == "「この画面について」を閉じました"


def test_windows_save_and_load_values(open_example, dialogs, monkeypatch, tmp_path):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    shown = dialogs(ui)
    saved = tmp_path / "values.json"
    ui.set("name", "花子")
    ui.set("loud", True)
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(saved))
    h.on_sb4(ui)
    assert json.loads(saved.read_text(encoding="utf-8"))["name"] == "花子"
    assert shown.alerts == [f"入力内容を保存しました:\n{saved}"]

    ui.set("name", "")
    ui.set("loud", False)
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(saved))
    h.on_sb5(ui)
    assert ui.get("name") == "花子" and ui.get("loud") is True
    assert ui.get("result") == "入力内容を読み込みました"


def test_windows_save_and_load_cancelled(open_example, monkeypatch):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: None)
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: None)
    before = ui.values()
    h.on_sb4(ui)
    h.on_sb5(ui)
    assert ui.values() == before


@pytest.mark.parametrize("answer", [True, False])
def test_windows_shutdown_asks(open_example, dialogs, answer):
    ui, h = open_example("screens/windows")
    ui.cancel_all()
    shown = dialogs(ui)
    shown.answer = answer
    assert h.shutdown(ui) is answer  # False なら閉じない
    assert shown.asked == ["閉じてもよいですか？"]


# ---------------------------------------------------------------- メモ帳（apps/memo）
# メニューと保存・閉じるときの確認は test_menu.py・test_confirm_close.py にある
@pytest.fixture
def memo(open_example, dialogs):
    ui, h = open_example("apps/memo", menubar=True)
    return ui, h, dialogs(ui)


def test_memo_open_file(memo, monkeypatch, tmp_path):
    ui, h, shown = memo
    note = tmp_path / "note.txt"
    note.write_text("こんにちは\n", encoding="utf-8")
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(note))
    h.on_open(ui)
    assert ui.get("body") == "こんにちは\n"
    assert ui.get("status") == "note.txt / 6 文字 / 開きました"
    assert not ui.is_confirm_close_on()  # 開いた直後は、保存していない変更は無い

    bad = tmp_path / "bad.txt"
    bad.write_bytes(b"\xff\xfe\xfa")  # UTF-8 として読めない
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(bad))
    h.on_open(ui)
    assert shown.alerts[0].startswith("開けませんでした")
    assert ui.get("body") == "こんにちは\n"  # 読めなければ、今のメモはそのまま

    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: None)
    h.on_open(ui)  # キャンセル
    assert ui.get("body") == "こんにちは\n"


def test_memo_texts_and_change_mark(memo):
    ui, h, _ = memo
    h.on_greeting(ui)
    h.on_thanks(ui)
    assert ui.get("body") == h.TEXTS["greeting"] + h.TEXTS["thanks"]
    assert ui.is_confirm_close_on()  # 書き足したら、閉じるときに聞く
    assert ui.get("status") == f"（新しいメモ） / {len(ui.get('body'))} 文字"


@pytest.mark.parametrize("answer", [True, False])
def test_memo_new_and_clear_ask_first(memo, answer):
    ui, h, shown = memo
    shown.answer = answer
    h.on_greeting(ui)
    text = ui.get("body")
    h.on_new(ui)
    assert ui.get("body") == ("" if answer else text)
    assert ui.is_confirm_close_on() is (not answer)  # 新しくしたら、変更は無い
    h.on_greeting(ui)
    h.on_clear(ui)
    assert (ui.get("body") == "") is answer
    assert shown.asked == ["今のメモを消して、新しく書きますか？", "本文をすべて消しますか？"]


def test_memo_new_does_not_ask_when_empty(memo):
    ui, h, shown = memo
    h.on_new(ui)
    assert shown.asked == []


def test_memo_help(memo):
    ui, h, shown = memo
    h.on_help(ui)
    assert shown.alerts == [h.HELP]


def press(ui, key):
    """メニューのキー（例: "Ctrl+S"）を押したときの関数を呼ぶ（隠した画面にはキーが届かないため）"""
    return ui._key_handlers[menu.parse_key(key)]()


def test_memo_menu_and_keys(memo, tmp_path, monkeypatch):
    """メニューのキーで日付を書き足し、文字数の表示を切り替え、名前を付けて保存する"""
    ui, h, _ = memo
    assert ui.get("status") == "（新しいメモ） / 0 文字"

    press(ui, "F5")  # 今日の日付を書き足す
    assert ui.get("body") == datetime.date.today().isoformat() + "\n"
    assert ui.get("status") == "（新しいメモ） / 11 文字"

    ui.items["show_count"][1].invoke()  # 表示メニューの「文字数を表示」を外す
    assert ui.get("status") == "（新しいメモ）"

    saved = tmp_path / "memo.txt"
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(saved))
    press(ui, "Ctrl+S")  # まだファイルが無いので、名前を付けて保存
    assert saved.read_text(encoding="utf-8") == ui.get("body")
    assert ui.get("status") == "memo.txt / 保存しました"


def test_memo_close_asks_only_when_changed(memo, tmp_path, monkeypatch):
    """書き足したときだけ、閉じる前に保存するかを聞く"""
    ui, h, _ = memo
    answers = []
    monkeypatch.setattr(ui_module.messagebox, "askyesnocancel", lambda *a, **k: answers.pop(0))
    assert not ui.is_confirm_close_on()  # まだ何も書いていない

    press(ui, "F5")  # 日付を書き足す
    assert ui.is_confirm_close_on()

    saved = tmp_path / "memo.txt"
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(saved))
    answers[:] = [None, True]  # キャンセル、そのあと「保存して閉じる」
    assert ui.close() is False
    assert ui.close() is True
    assert saved.read_text(encoding="utf-8").strip() != ""


# ---------------------------------------------------------------- ファイルの一覧（apps/files）
@pytest.fixture
def files(open_example, monkeypatch):
    """(ui, handlers, 出した右クリックメニュー, 練習用のフォルダ)。閉じるときに片付ける"""
    shown = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y, entry="": shown.append(self))
    ui, h = open_example("apps/files", popups=True)
    yield ui, h, shown, Path(h.state["root"])
    h.shutdown(ui)


def user_opens(t, path):
    """使う人が項目を開いたのと同じ道筋で開く（Tk の ▷・ダブルクリック・→ キーが呼ぶ処理）"""
    t.tree.tk.call("ttk::treeview::OpenItem", t.tree, t._find(path))


def test_files_shows_practice_folder(files):
    ui, h, _, folder = files
    assert folder.is_dir() and (folder / "メモ" / "買い物.txt").exists()
    items = ui.items_of("files")
    assert [it["text"] for it in items] == ["メモ", "写真", "はじめに.txt"]  # フォルダが先
    assert items[0]["value"] == str(folder / "メモ")
    assert ui.tree("files").is_open(["メモ"])  # 「メモ」だけ読んで開いてある
    assert items[1] == {
        "text": "写真", "value": str(folder / "写真"), "icon": "icons/folder.png", "children": None,
    }  # fmt: skip
    assert ui.get("info").startswith("練習用のフォルダ")
    assert not ui.is_enabled("preview")

    ui.set("files", ["メモ", "買い物.txt"])
    h.on_files(ui)  # 選ぶと中身を出す
    assert ui.get("preview").startswith("牛乳")
    assert ui.get("info") == "メモ / 買い物.txt"


def test_files_right_click_menu_and_delete(files, monkeypatch):
    ui, h, shown, folder = files
    t = ui.tree("files")
    monkeypatch.setattr(t.tree, "identify_row", lambda y: t._find(["メモ", "予定.txt"]))
    t.on_right(types.SimpleNamespace(x=5, y=5))  # 右クリック: 項目を選んでからメニュー
    assert len(shown) == 1 and ui.get("preview").startswith("月曜日")

    asked = []
    monkeypatch.setattr(ui, "confirm", lambda message, title="": asked.append(message) or True)
    h.on_delete(ui)
    assert asked == ["予定.txt を削除しますか？"]
    assert not (folder / "メモ" / "予定.txt").exists()
    assert ui.items_of("files")[0]["children"] == [
        {
            "text": "買い物.txt",
            "value": str(folder / "メモ" / "買い物.txt"),
            "icon": "icons/file.png",
        }
    ]
    assert ui.get("info") == "予定.txt を削除しました" and ui.get("preview") == ""

    ui.set("files", ["写真"])  # フォルダは中身ごと
    h.on_delete(ui)
    assert "中のファイルごと" in asked[-1] and not (folder / "写真").exists()


def test_files_new_and_rename_keep_open_folders(files, monkeypatch):
    ui, h, _, folder = files
    t = ui.tree("files")
    user_opens(t, ["写真"])  # 開いたときに、そのフォルダの中身を読む（on_files_open）
    assert ui.items_of("files")[1]["children"][0]["children"] is None  # 「2026」はまだ
    user_opens(t, ["写真", "2026"])
    assert ui.items_of("files")[1]["children"][0]["children"] == [
        {
            "text": "旅行.txt",
            "value": str(folder / "写真" / "2026" / "旅行.txt"),
            "icon": "icons/file.png",
        }
    ]
    ui.set("files", ["メモ", "買い物.txt"])
    answers = iter(["夕飯.txt", "夕食.txt"])
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: next(answers))
    h.on_new_file(ui)  # ファイルを選んでいれば、そのフォルダに作る
    assert (folder / "メモ" / "夕飯.txt").exists()
    assert ui.selected_path("files") == ["メモ", "夕飯.txt"]
    assert t.is_open(["写真", "2026"])  # 読み直しても、開いていたフォルダは開いたまま
    h.on_rename(ui)
    assert (folder / "メモ" / "夕食.txt").exists() and not (folder / "メモ" / "夕飯.txt").exists()
    assert ui.selected_path("files") == ["メモ", "夕食.txt"]

    alerts = []
    monkeypatch.setattr(ui, "alert", lambda message, title="": alerts.append(message))
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: "../外.txt")
    h.on_new_file(ui)
    assert "使えません" in alerts[-1] and not (folder.parent / "外.txt").exists()
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: "買い物.txt")
    h.on_new_file(ui)
    assert alerts[-1] == "買い物.txt はもうあります"


def test_files_keys(files, monkeypatch):
    """ツリーで Delete キーを押すと削除、F2 キーで名前を変える"""
    ui, h, _, folder = files
    ui.set("files", ["はじめに.txt"])
    monkeypatch.setattr(ui, "ask_text", lambda *a, **k: "読んでね.txt")
    ui._widget_keys[("files", menu.parse_key("F2"))]()
    assert (folder / "読んでね.txt").exists() and ui.selected_path("files") == ["読んでね.txt"]
    monkeypatch.setattr(ui, "confirm", lambda message, title="": True)
    ui._widget_keys[("files", menu.parse_key("Delete"))]()
    assert not (folder / "読んでね.txt").exists()
    assert "読んでね.txt" not in [it["text"] for it in ui.items_of("files")]


def test_files_reset_and_cleanup(files, monkeypatch):
    ui, h, _, folder = files
    (folder / "はじめに.txt").unlink()
    monkeypatch.setattr(ui, "confirm", lambda message, title="": True)
    h.on_reset(ui)
    new = Path(h.state["root"])
    assert new != folder and not folder.exists() and (new / "はじめに.txt").exists()
    # 同じ名前のフォルダでも、値（フルパス）が変わったので、前の中身は残らない
    memo = ui.items_of("files")[0]
    assert memo["value"] == str(new / "メモ")
    assert all(c["value"].startswith(str(new)) for c in memo["children"])
    h.shutdown(ui)
    assert not new.exists() and h.state["root"] is None
