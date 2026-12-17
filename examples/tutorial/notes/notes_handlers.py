"""notes.json 用の動作。分類ごとにメモを書いておく、分類付きのノート。

チュートリアル 2（docs/tutorial-notes.md）で、この画面と動作を 1 から作る。
メモは、このファイルと同じフォルダの notes_data.json に保存し、次に開いたときに読み込む。
"""

import json
import os

# メモを保存するファイル（このファイルと同じフォルダに作る）
DATA_FILE = os.path.join(os.path.dirname(__file__), "notes_data.json")

# 分類の名前 → {メモの名前: 本文}。例: {"買い物": {"週末": "牛乳\nパン"}}
notes = {}


def startup(ui):
    notes.clear()
    notes.update(load())
    ui.bind_key("notes", "Delete", on_delete)  # ツリーで Delete キー: 消す
    ui.bind_key("notes", "F2", on_rename)  # F2 キー: 名前を変える
    show(ui)
    ui.tree("notes").open_all()


# --- ツリーに出す・本文を出す -------------------------------------------------------


def show(ui):
    """分類とメモをツリーに出す（開いている分類・選んでいるメモは、そのまま）"""
    ui.set_items("notes", [(group, list(names)) for group, names in notes.items()])
    show_body(ui)


def on_notes(ui):  # ツリーで選んだ
    show_body(ui)


def show_body(ui):
    """選んでいるメモの本文を、右の欄に出す。メモを選んでいなければ、空にして書けなくする"""
    path = ui.selected_path("notes")
    if path is not None and len(path) == 2:
        group, name = path
        ui.set("body", notes[group][name])
        ui.enable("body")
        ui.set("status", f"{group} / {name}")
    else:
        ui.set("body", "")
        ui.disable("body")
        ui.set("status", "メモを選ぶと、右に本文が出ます（右クリックで作る・名前を変える・消す）")


def on_body_change(ui):  # 本文を書き換えた（1 文字ごとに呼ばれる）
    path = ui.selected_path("notes")
    if path is None or len(path) != 2:
        return
    group, name = path
    notes[group][name] = ui.get("body")
    save()


def select(ui, path):
    """ツリーで path（["分類", "メモ"] など）を選び、本文を出す"""
    ui.set("notes", path)  # ui.set で選んだときは on_notes が呼ばれないので、
    show_body(ui)  # 本文は自分で出す


# --- 右クリックメニュー ----------------------------------------------------------


def on_notes_right(ui):  # 右クリック（押した項目を選んでから呼ばれる）
    ui.popup("note_menu")


def on_new_group(ui):
    name = ask_name(ui, "新しい分類の名前", notes)
    if name is None:
        return
    notes[name] = {}
    save()
    show(ui)
    select(ui, [name])


def on_new_note(ui):
    path = ui.selected_path("notes")
    if path is None:
        ui.alert("メモを作る分類を、右クリックで選んでください")
        return
    group = path[0]  # 分類を選んでいても、メモを選んでいても、その分類に作る
    name = ask_name(ui, f"「{group}」に作るメモの名前", notes[group])
    if name is None:
        return
    notes[group][name] = ""
    save()
    show(ui)
    select(ui, [group, name])
    ui.focus("body")  # すぐに本文を書けるように


def on_rename(ui):
    path = ui.selected_path("notes")
    if path is None:
        return
    if len(path) == 1:  # 分類
        old = path[0]
        name = ask_name(ui, "分類の新しい名前", notes, initial=old)
        if name is None:
            return
        renamed = {name if g == old else g: v for g, v in notes.items()}  # 並びはそのまま
        notes.clear()
        notes.update(renamed)
        new_path = [name]
    else:  # メモ
        group, old = path
        name = ask_name(ui, "メモの新しい名前", notes[group], initial=old)
        if name is None:
            return
        notes[group] = {name if n == old else n: v for n, v in notes[group].items()}
        new_path = [group, name]
    save()
    show(ui)
    select(ui, new_path)


def on_delete(ui):
    path = ui.selected_path("notes")
    if path is None:
        return
    if len(path) == 1:  # 分類は、中のメモごと
        group = path[0]
        if not ui.confirm(f"分類「{group}」を、中のメモ {len(notes[group])} 件ごと消しますか？"):
            return
        del notes[group]
    else:
        group, name = path
        if not ui.confirm(f"メモ「{name}」を消しますか？"):
            return
        del notes[group][name]
    save()
    show(ui)


def ask_name(ui, message, taken, initial=""):
    """名前を聞く。やめた・空・変えていない・もうある名前なら None（もうあれば知らせる）"""
    name = ui.ask_text(message, initial=initial)
    if name is None:
        return None
    name = name.strip()
    if not name or name == initial:
        return None
    if name in taken:
        ui.alert(f"「{name}」はもうあります")
        return None
    return name


# --- 保存と読み込み --------------------------------------------------------------


def save():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, ensure_ascii=False, indent=2)


def load():
    if not os.path.exists(DATA_FILE):  # まだ保存したことが無い: 見本のメモから始める
        return {"買い物": {"週末": "牛乳\nパン\nたまご"}, "仕事": {"会議": "10 時から 会議室 A"}}
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)
