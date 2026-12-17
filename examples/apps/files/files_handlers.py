"""files.json 用の動作。フォルダの中身をツリーで出し、右クリックでファイルを作る・名前を変える・
消す。

起動するたびに、一時フォルダに練習用のファイルを作り、それだけを扱う（本当に消すので、
ほかのファイルには触らない）。メニューの「練習用のフォルダを作り直す」で、元の形に戻せる。

- ファイルを選ぶと、右に中身を出す（on_files）
- 右クリック（on_files_right）: 押した項目を選んでから呼ばれるので、ui.popup でメニューを出す
- ツリーで Delete キーを押すと削除、F2 キーで名前を変える（startup で ui.bind_key で登録する。
  右クリックメニューと同じ関数を使い回す）
- 項目には、見せる文字（ファイル名）とは別に、値（フルパス）を持たせる。
  ui.tree("files").selected_value で、選んだ項目のフルパスを読む
- フォルダとファイルは、アイコン（icon）で見分けられるようにする
- フォルダの中身は、開いたときに読む。フォルダの項目は子を None（あとで読む）で入れておき、
  開かれたら on_files_open で、そのフォルダの中身を set_children で入れる
  （大きなフォルダでも、開くまで中を読まないので速い）
- 変えたあとは、変えたフォルダだけ読み直す（load_folder。同じパスの項目は、開いたまま・選んだまま）

使っている主なもの: ツリー（ui.set_items・ui.tree・set_children・on_files_open・
selected_value・open）、右クリックメニュー（popups・ui.popup）、部品ごとのキー（ui.bind_key）、ui.confirm・ui.ask_text
"""

import os
import shutil
import tempfile

# 練習用のファイル: フォルダからのパス → 中身
PRACTICE = {
    "メモ/買い物.txt": "牛乳\nパン\nたまご\n",
    "メモ/予定.txt": "月曜日: 図書館\n水曜日: 歯医者\n",
    "写真/説明.txt": "（ここに写真を入れる、という想定のフォルダです）\n",
    "写真/2026/旅行.txt": "海に行った。\n",
    "はじめに.txt": "右クリックで、ファイルを作る・名前を変える・消すができます。\n",
}

FOLDER, FILE = "icons/folder.png", "icons/file.png"  # アイコン（files.json からの相対パス）

state = {"root": None}  # 練習用のフォルダ


def startup(ui):
    ui.disable("preview")  # 中身を見るだけ（書き換えない）
    # ツリーにカーソルがあるときのキー（右クリックメニューと同じ関数を呼ぶ）
    ui.bind_key("files", "Delete", on_delete)
    ui.bind_key("files", "F2", on_rename)
    make_practice_folder()
    load_folder(ui, state["root"])
    load_folder(ui, os.path.join(state["root"], "メモ"))  # プログラムから開くときは、先に読んでおく
    ui.tree("files").open(["メモ"])
    show(ui)
    ui.set("info", f"練習用のフォルダ: {state['root']}")


def make_practice_folder():
    """一時フォルダに、練習用のファイルを作る（前に作ったものがあれば、消して作り直す）"""
    if state["root"]:
        shutil.rmtree(state["root"], ignore_errors=True)
    state["root"] = tempfile.mkdtemp(prefix="hougan_files_")
    for rel, text in PRACTICE.items():
        path = os.path.join(state["root"], *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def folder_items(folder):
    """フォルダの中身を、ツリーの項目のリストにする（フォルダが先、名前の順）。
    項目は辞書で書き、値（value）にフルパスを持たせる。
    中のフォルダは、子を None（あとで読む）にする"""
    names = sorted(
        os.listdir(folder), key=lambda n: (not os.path.isdir(os.path.join(folder, n)), n)
    )
    items = []
    for name in names:
        path = os.path.join(folder, name)
        if os.path.isdir(path):
            items.append({"text": name, "value": path, "icon": FOLDER, "children": None})
        else:
            items.append({"text": name, "value": path, "icon": FILE})
    return items


def load_folder(ui, folder):
    """フォルダを読み直して、ツリーのその項目の子に入れる（一番上のフォルダなら全体）。
    開いている所・選んでいる所はそのまま"""
    if folder == state["root"]:
        ui.set_items("files", folder_items(folder))
    else:
        ui.tree("files").set_children(tree_path(folder), folder_items(folder))


def on_files_open(ui):  # フォルダを開いた: その中身を読んで入れる（開くたびに読み直す）
    t = ui.tree("files")
    t.set_children(t.opened_path, folder_items(t.opened_value))


def show(ui):
    """選んでいるファイルの中身を右に出す"""
    path = ui.tree("files").selected_value
    if path and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            ui.set("preview", f.read())
    else:
        ui.set("preview", "")


# --- ツリー ----------------------------------------------------------------------


def on_files(ui):  # 項目を選んだ
    show(ui)
    path = ui.tree("files").selected_value
    if path:
        ui.set("info", " / ".join(ui.selected_path("files")))


def on_files_right(ui):  # 右クリック（押した項目を選んでから呼ばれる）
    show(ui)
    ui.popup("file_menu")


# --- 右クリックメニュー -------------------------------------------------------------


def target_folder(ui):
    """新しいファイルを作るフォルダ（フォルダを選んでいればそこ、ファイルならその親、
    何も選んでいなければ一番上）"""
    path = ui.tree("files").selected_value
    if not path:
        return state["root"]
    return path if os.path.isdir(path) else os.path.dirname(path)


def on_new_file(ui):
    folder = target_folder(ui)
    name = ui.ask_text("新しいファイルの名前", initial="新しいメモ.txt")
    if not name:
        return
    if not ok_name(ui, name):
        return
    path = os.path.join(folder, name)
    if os.path.exists(path):
        ui.alert(f"{name} はもうあります")
        return
    with open(path, "w", encoding="utf-8") as f:
        f.write("")
    load_folder(ui, folder)
    select_path(ui, path)
    ui.set("info", f"{name} を作りました")


def on_rename(ui):
    path = ui.tree("files").selected_value
    if not path:
        ui.set("info", "名前を変える項目を、右クリックで選んでください")
        return
    old = os.path.basename(path)
    name = ui.ask_text(f"{old} の新しい名前", initial=old)
    if not name or name == old or not ok_name(ui, name):
        return
    new = os.path.join(os.path.dirname(path), name)
    if os.path.exists(new):
        ui.alert(f"{name} はもうあります")
        return
    os.rename(path, new)
    load_folder(ui, os.path.dirname(path))
    select_path(ui, new)
    ui.set("info", f"{old} を {name} にしました")


def on_delete(ui):
    t = ui.tree("files")
    path = t.selected_value
    if not path:
        ui.set("info", "消す項目を、右クリックで選んでください")
        return
    name = os.path.basename(path)
    if os.path.isdir(path):
        if not ui.confirm(f"フォルダ {name} を、中のファイルごと削除しますか？"):
            return
        shutil.rmtree(path)
    else:
        if not ui.confirm(f"{name} を削除しますか？"):
            return
        os.remove(path)
    t.remove()  # 選んでいる項目だけ消す（load_folder で親のフォルダを読み直してもよい）
    show(ui)
    ui.set("info", f"{name} を削除しました")


def ok_name(ui, name):
    """ファイル名に使える名前か（フォルダの区切りを含まない）"""
    if "/" in name or "\\" in name or name in (".", ".."):
        ui.alert("名前に / や \\ は使えません")
        return False
    return True


def tree_path(path):
    """フルパスを、ツリーのパス（練習用のフォルダからの名前のリスト）にする"""
    return os.path.relpath(path, state["root"]).split(os.sep)


def select_path(ui, path):
    """フルパスの項目を選ぶ"""
    ui.set("files", tree_path(path))
    show(ui)


# --- メニューバー ------------------------------------------------------------------


def on_reset(ui):
    if ui.confirm("練習用のフォルダを、最初の形に作り直しますか？"):
        startup(ui)


def on_quit(ui):
    ui.close()


def shutdown(ui):
    """閉じるとき: 練習用のフォルダを片付ける"""
    if state["root"]:
        shutil.rmtree(state["root"], ignore_errors=True)
        state["root"] = None
