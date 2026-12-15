"""memo.json 用の動作。メニューバーとショートカットキーのサンプル。
メニューの項目を選ぶと（項目に付けたキーを押しても）、on_<項目のid>(ui) が呼ばれる。
メニューに無いキーは、on_key_<キー>(ui) の名前で書く（下の on_key_escape）。"""

import datetime
import os

HELP = """\
メニューバーとショートカットキーのサンプルです。

Ctrl+N 新規 / Ctrl+O 開く / Ctrl+S 保存 / Ctrl+Shift+S 名前を付けて保存
F5 今日の日付を書き足す / F1 この説明 / Esc 本文にカーソルを戻す"""

TEXTS = {
    "greeting": "いつもお世話になっております。\n",
    "thanks": "ありがとうございました。\n",
}

path = None  # 開いている（保存した）ファイル。まだ無ければ None
FILETYPES = [("テキスト", "*.txt"), ("すべて", "*")]


def startup(ui):
    update(ui)
    ui.focus("body")


def update(ui, note=""):
    """下の欄に、ファイル名・文字数・お知らせを出す"""
    parts = [os.path.basename(path) if path else "（新しいメモ）"]
    if ui.get("show_count"):
        parts.append(f"{len(ui.get('body'))} 文字")
    if note:
        parts.append(note)
    ui.set("status", " / ".join(parts))


def on_body_change(ui):
    update(ui)


def add_text(ui, text):
    ui.set("body", ui.get("body") + text)  # ui.set では on_body_change は呼ばれない
    update(ui)


# --- ファイル -------------------------------------------------------------
def on_new(ui):
    global path
    if ui.get("body") and not ui.confirm("今のメモを消して、新しく書きますか？"):
        return
    path = None
    ui.set("body", "")
    update(ui)


def on_open(ui):
    global path
    chosen = ui.ask_open_file("メモを開く", FILETYPES)
    if chosen is None:
        return
    try:
        with open(chosen, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        ui.alert(f"開けませんでした: {e}")
        return
    path = chosen
    ui.set("body", text)
    update(ui, "開きました")


def on_save(ui):
    if path is None:
        on_save_as(ui)
        return
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(ui.get("body"))
    except OSError as e:
        ui.alert(f"保存できませんでした: {e}")
        return
    update(ui, "保存しました")


def on_save_as(ui):
    global path
    chosen = ui.ask_save_file("名前を付けて保存", FILETYPES, default_ext=".txt")
    if chosen is None:
        return
    path = chosen
    on_save(ui)


def on_quit(ui):
    ui.close()


# --- 編集 -----------------------------------------------------------------
def on_insert_date(ui):
    add_text(ui, datetime.date.today().isoformat() + "\n")


def on_greeting(ui):
    add_text(ui, TEXTS["greeting"])


def on_thanks(ui):
    add_text(ui, TEXTS["thanks"])


def on_clear(ui):
    if ui.confirm("本文をすべて消しますか？"):
        ui.set("body", "")
        update(ui)


# --- 表示・ヘルプ ---------------------------------------------------------
def on_show_count(ui):
    update(ui)  # チェックが切り替わったあとに呼ばれる


def on_help(ui):
    ui.alert(HELP, "使い方")


# --- メニューに無いショートカットキー ---------------------------------------
def on_key_escape(ui):
    ui.focus("body")
