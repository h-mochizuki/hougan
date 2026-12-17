"""examples/apps/layout（hougan で作った小さなレイアウトエディタ）のテスト。
画面は withdraw した root の上に組み立て（ウィンドウを出さない）、マウスの処理を直接呼ぶ。"""

import json
import tkinter as tk
from pathlib import Path

import pytest

from hougan import core, menu, screen, widgets
from hougan.ui import UI

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
LAYOUT = EXAMPLES / "apps" / "layout" / "layout.json"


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
def app(root, monkeypatch):
    """(ui, handlers, 出した右クリックメニューの記録, ダイアログの記録)"""
    shown, dialogs = [], []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y, entry="": shown.append(self))
    doc, handlers = core.load(str(LAYOUT)), screen.load_handlers(str(LAYOUT))
    ui = UI(root, layout_path=str(LAYOUT))
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, handlers)
    menu.build_popups(root, doc, ui, handlers)  # 右クリックメニュー（項目のキーも結び付く）
    monkeypatch.setattr(ui, "alert", lambda message, title="": dialogs.append(message))
    handlers.startup(ui)
    return ui, handlers, shown, dialogs


def at(h, col, row):
    """マス (col, row) の真ん中の位置 (px)"""
    return h.OX + (col + 0.5) * h.CELL, h.OY + (row + 0.5) * h.CELL


def press(ui, h, col, row, state=0):
    cv = ui.canvas("board")
    cv._on_mouse("", *at(h, col, row), state)
    cv._on_mouse("release", *at(h, col, row), state)


def place(ui, h, kind, col, row):
    ui.set("tool", kind)
    press(ui, h, col, row)


def test_place_select_and_move(app):
    ui, h, _, _ = app
    assert ui.get("info").startswith("左で部品を選んで")
    assert not ui.is_enabled("apply")  # 何も選んでいなければ使えない
    place(ui, h, "ボタン", 1, 1)
    assert h.state["widgets"] == [
        {"id": "button1", "type": "button", "text": "ボタン", "x": 1, "y": 1, "w": 3, "h": 1}
    ]
    assert ui.get("tool") == "選ぶ" and h.state["selected"] == "button1"
    assert ui.get("wid") == "button1" and ui.is_enabled("apply")
    assert ui.is_confirm_close_on()  # 変えたので、閉じるときに聞く

    place(ui, h, "入力欄", 0, 1)  # 空いたマスでも、幅（5 マス）がボタンに重なるので置けない
    assert len(h.state["widgets"]) == 1 and "置けません" in ui.get("info")
    place(ui, h, "入力欄", 1, 3)

    cv = ui.canvas("board")
    cv._on_mouse("", *at(h, 1, 1))  # button1 をつかんで、右へ 2 マス
    cv._on_mouse("drag", *at(h, 3, 1))
    cv._on_mouse("release", *at(h, 3, 1))
    assert h.find("button1")["x"] == 3
    cv._on_mouse("", *at(h, 3, 1))  # 入力欄に重なる所（下へ 2 マス）には動かない
    cv._on_mouse("drag", *at(h, 3, 3))
    cv._on_mouse("release", *at(h, 3, 3))
    assert (h.find("button1")["x"], h.find("button1")["y"]) == (3, 1)

    press(ui, h, 15, 10)  # 何も無い所: 選ぶのをやめる
    assert h.state["selected"] is None and not ui.is_enabled("wid")


def test_wheel_resizes(app):
    ui, h, _, _ = app
    place(ui, h, "ボタン", 0, 0)
    cv = ui.canvas("board")
    cv._on_wheel(*at(h, 0, 0), 1)
    assert h.find("button1")["w"] == 4
    cv._on_wheel(*at(h, 0, 0), 1, state=0x1)  # Shift: 高さ
    assert h.find("button1")["h"] == 2
    for _ in range(3):
        cv._on_wheel(*at(h, 0, 0), -1)
    assert h.find("button1")["w"] == 2  # ボタンの最小の幅より小さくしない
    assert "小さくできません" in ui.get("info")


def test_popup_menu_and_editing(app, monkeypatch):
    ui, h, shown, dialogs = app
    place(ui, h, "ラベル", 0, 0)
    place(ui, h, "ボタン", 5, 5)
    ui.canvas("board")._on_mouse("right", *at(h, 0, 0))
    assert shown == [ui._popups["widget_menu"]] and h.state["selected"] == "label1"
    ui.canvas("board")._on_mouse("right", *at(h, 10, 10))  # 何も無い所では出さない
    assert len(shown) == 1

    ui.items["duplicate"][1].invoke()  # 複製: すぐ下に置く
    assert h.find("label2")["y"] == 1 and h.state["selected"] == "label2"

    monkeypatch.setattr(ui, "ask_text", lambda message, title="", initial="": "名前")
    ui.canvas("board")._on_mouse("double", *at(h, 0, 0))
    assert h.find("label1")["text"] == "名前"

    ui.set("wid", "name_label")
    ui.set("text", "お名前")
    h.on_apply(ui)
    assert h.find("name_label")["text"] == "お名前" and h.find("label1") is None
    ui.set("wid", "1abc")
    h.on_apply(ui)
    ui.set("wid", "button1")
    h.on_apply(ui)
    assert len(dialogs) == 2 and "もう使っています" in dialogs[1]

    ui.items["delete_widget"][1].invoke()
    assert h.find("name_label") is None and h.state["selected"] is None


def test_save_open_and_try(app, tmp_path, monkeypatch):
    ui, h, _, dialogs = app
    place(ui, h, "ラベル", 0, 0)
    place(ui, h, "入力欄", 3, 0)
    place(ui, h, "チェック", 0, 2)
    saved = tmp_path / "my_screen.json"
    monkeypatch.setattr(ui, "ask_save_file", lambda *a, **k: str(saved))
    h.on_save_file(ui)
    assert not ui.is_confirm_close_on()  # 保存したので、もう聞かない
    doc = core.load(str(saved))  # hougan のレイアウトとして読め、問題も無い
    assert core.validate(doc) == [] and doc["title"] == "my_screen"
    assert [wd["id"] for wd in doc["panel"]["widgets"]] == ["label1", "entry1", "checkbox1"]

    opened = []
    monkeypatch.setattr(ui, "open", lambda path, data=None, done=None: opened.append(path))
    h.on_try_run(ui)  # 試しに開く: 一時ファイルに書いて ui.open で開く
    assert core.validate(core.load(opened[0])) == []

    # 扱えない部品（キャンバス）も入ったレイアウトを開く
    doc["panel"]["widgets"].append(
        {"id": "cv", "type": "canvas", "text": "", "x": 10, "y": 5, "w": 3, "h": 3}
    )
    other = tmp_path / "other.json"
    other.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    h.on_new_file(ui)
    assert h.state["widgets"] == []
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(other))
    h.on_open_file(ui)
    assert [wd["id"] for wd in h.state["widgets"]] == ["label1", "entry1", "checkbox1"]
    assert "1 個は読みませんでした" in ui.get("info")
    h.on_undo(ui)  # 開く前には戻れない
    assert ui.get("info") == "これ以上戻せません" and len(h.state["widgets"]) == 3

    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    monkeypatch.setattr(ui, "ask_open_file", lambda *a, **k: str(broken))
    h.on_open_file(ui)
    assert "レイアウトとして読めません" in dialogs[-1]
    assert len(h.state["widgets"]) == 3  # 読めなければ、今の画面はそのまま


def test_new_file_asks_to_save_when_changed(app, monkeypatch):
    ui, h, _, _ = app
    place(ui, h, "ボタン", 0, 0)
    monkeypatch.setattr(ui, "ask_yes_no_cancel", lambda message, title="": None)  # キャンセル
    h.on_new_file(ui)
    assert len(h.state["widgets"]) == 1
    monkeypatch.setattr(ui, "ask_yes_no_cancel", lambda message, title="": False)  # 保存しない
    h.on_new_file(ui)
    assert h.state["widgets"] == [] and not ui.is_confirm_close_on()


def test_keys_delete_and_move(app):
    ui, h, _, _ = app
    place(ui, h, "ボタン", 0, 0)
    place(ui, h, "ラベル", 5, 0)
    press(ui, h, 0, 0)
    h.on_key_right(ui)
    h.on_key_down(ui)
    assert (h.find("button1")["x"], h.find("button1")["y"]) == (1, 1)
    h.on_key_up(ui)
    h.on_key_right(ui)  # x 1 → 2（3 マス幅なので 2〜4。ラベルは 5〜7）
    h.on_key_right(ui)  # x 3 だと 3〜5 でラベルに重なるので、動かない
    assert h.find("button1")["x"] == 2
    h.on_key_left(ui)
    h.on_key_left(ui)
    h.on_key_left(ui)  # 方眼からはみ出すので動かない
    assert h.find("button1")["x"] == 0
    h.on_key_delete(ui)
    assert h.find("button1") is None and h.state["selected"] is None
    h.on_key_delete(ui)  # 何も選んでいなければ何もしない
    assert [wd["id"] for wd in h.state["widgets"]] == ["label1"]


def test_wheel_scrolls_and_ctrl_wheel_zooms(app):
    ui, h, _, _ = app
    cv = ui.canvas("board")
    assert cv.scroll_area == (h.OX * 2 + h.COLS * h.CELL, h.OY * 2 + h.ROWS * h.CELL)
    cv._on_wheel(*at(h, 5, 5), -1)  # 何も無い所: 下へスクロール
    assert cv.view[:2] == (0, h.CELL)
    cv._on_wheel(*at(h, 5, 5), -1, state=0x1)  # Shift: 右へ
    assert cv.view[:2] == (h.CELL, h.CELL)
    cv.scroll_to(0, 0)
    ctrl = 0x8 if cv.tk.tk.call("tk", "windowingsystem") == "aqua" else 0x4  # macOS は ⌘
    cv._on_wheel(*at(h, 5, 5), 1, state=ctrl)  # Ctrl: マウスの所を中心に拡大
    assert cv.zoom == 1.25 and ui.get("info") == "表示の倍率: 125%"
    # 拡大・スクロール中も、マウスの位置は描いたときの座標で届く（マス (8, 6) をクリック）
    x0, y0 = cv.view[:2]
    x, y = at(h, 8, 6)
    ui.set("tool", "ボタン")
    cv._on_mouse("", (x - x0) * cv.zoom, (y - y0) * cv.zoom)
    wd = h.find("button1")
    assert (wd["x"], wd["y"]) == (8, 6)


def test_zoom_menu(app):
    ui, h, _, _ = app
    cv = ui.canvas("board")
    h.on_zoom_out(ui)
    h.on_zoom_out(ui)
    h.on_zoom_out(ui)  # いちばん小さい段階で止まる
    assert cv.zoom == 0.5 and ui.get("info") == "表示の倍率: 50%"
    h.on_zoom_in(ui)
    assert cv.zoom == 0.75
    h.on_zoom_reset(ui)
    assert cv.zoom == 1


def test_saved_window_fits_the_widgets(app):
    ui, h, _, _ = app
    assert h.layout_doc("t")["panel"]["cols"] == 1  # 部品が無ければ 1 マス
    place(ui, h, "ボタン", 2, 3)  # ボタンは 3×1 マス
    panel = h.layout_doc("t")["panel"]
    assert (panel["cols"], panel["rows"]) == (6, 5)  # 右と下に 1 マスの余白


def test_undo_and_redo(app):
    ui, h, _, _ = app
    h.on_undo(ui)
    assert ui.get("info") == "これ以上戻せません"
    place(ui, h, "ボタン", 0, 0)
    place(ui, h, "ラベル", 0, 2)
    h.select(ui, "button1")
    h.nudge(ui, 1, 0)
    assert [(wd["id"], wd["x"]) for wd in h.state["widgets"]] == [("button1", 1), ("label1", 0)]

    h.on_undo(ui)  # 動かす前に戻る
    assert [(wd["id"], wd["x"]) for wd in h.state["widgets"]] == [("button1", 0), ("label1", 0)]
    assert ui.get("info") == "元に戻しました" and ui.get("wid") == "button1"  # 選んだまま
    h.on_undo(ui)  # ラベルを置く前に戻る
    assert [wd["id"] for wd in h.state["widgets"]] == ["button1"]
    h.on_redo(ui)
    assert [wd["id"] for wd in h.state["widgets"]] == ["button1", "label1"]
    h.on_undo(ui)
    h.on_undo(ui)
    assert h.state["widgets"] == [] and ui.get("wid") == ""  # 選んでいた部品が無くなった
    h.on_undo(ui)
    assert ui.get("info") == "これ以上戻せません"

    place(ui, h, "入力欄", 0, 4)  # 新しく変えたら、やり直しはできなくなる
    h.on_redo(ui)
    assert ui.get("info") == "やり直すものがありません"
    assert [wd["id"] for wd in h.state["widgets"]] == ["entry1"]


def test_undo_after_drag_is_one_step(app):
    ui, h, _, _ = app
    place(ui, h, "ボタン", 0, 0)
    cv = ui.canvas("board")
    cv._on_mouse("", *at(h, 0, 0))
    for col in (1, 2, 3):
        cv._on_mouse("drag", *at(h, col, 0))
    cv._on_mouse("release", *at(h, 3, 0))
    assert h.find("button1")["x"] == 3
    h.on_undo(ui)  # ドラッグ 1 回で 1 つ戻る
    assert h.find("button1")["x"] == 0


def test_copy_and_paste_widget(app, monkeypatch):
    ui, h, _, _ = app
    clipboard = [""]  # 本物のクリップボードは使わない
    monkeypatch.setattr(ui, "copy_text", lambda text: clipboard.__setitem__(0, text))
    monkeypatch.setattr(ui, "paste_text", lambda: clipboard[0])

    h.on_copy_widget(ui)
    assert ui.get("info") == "コピーする部品を選んでください"
    h.on_paste_widget(ui)
    assert "貼り付けられる部品がありません" in ui.get("info")

    place(ui, h, "ボタン", 0, 0)
    h.select(ui, "button1")
    ui.set("text", "保存")
    h.on_apply(ui)
    h.on_copy_widget(ui)
    assert '"text": "保存"' in clipboard[0]
    h.on_paste_widget(ui)  # 元の位置はふさがっているので、その右に。id は新しく
    wd = h.find("button2")
    assert (wd["x"], wd["y"], wd["text"]) == (3, 0, "保存")
    assert ui.get("info") == "'button2' を貼り付けました" and h.state["selected"] == "button2"

    h.on_undo(ui)  # 貼り付けも元に戻せる
    assert h.find("button2") is None

    # 別のエディタでコピーしたもの（使っていない id）は、id も位置もそのまま
    clipboard[0] = (
        '{"id": "ok", "type": "checkbox", "text": "同意", "x": 5, "y": 6, "w": 4, "h": 1}'
    )
    h.on_paste_widget(ui)
    assert h.find("ok") == {
        "id": "ok", "type": "checkbox", "text": "同意", "x": 5, "y": 6, "w": 4, "h": 1,
    }  # fmt: skip


@pytest.mark.parametrize(
    "text",
    [
        "ただの文字",
        "[1, 2]",
        '{"type": "canvas", "x": 0, "y": 0, "w": 3, "h": 3}',  # このエディタで扱えない部品
        '{"type": "button", "x": 0, "y": 0, "w": "3", "h": 1}',
        '{"type": "button", "x": 0, "y": 0, "w": 1, "h": 1}',  # 最小の大きさより小さい
    ],
)
def test_paste_ignores_what_is_not_a_widget(app, monkeypatch, text):
    ui, h, _, _ = app
    monkeypatch.setattr(ui, "paste_text", lambda: text)
    h.on_paste_widget(ui)
    assert h.state["widgets"] == [] and "貼り付けられる部品がありません" in ui.get("info")


def test_left_side_is_grouped_in_titled_panels(app):
    ui, h, _, _ = app
    for wid, title in (("tools", "置く部品"), ("props", "選択中の部品")):
        assert ui.outer[wid].winfo_class() == "Labelframe"
        assert ui.outer[wid].cget("text") == title
