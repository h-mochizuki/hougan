"""todo.json 用の動作。やることを書いて、完了にしたり消したりする ToDo 帳。

チュートリアル（docs/tutorial.md）で、この画面と動作を 1 から作る。
やることは、このファイルと同じフォルダの todo_data.json に保存し、次に開いたときに読み込む。
"""

import json
import os

# やることを保存するファイル（このファイルと同じフォルダに作る）
DATA_FILE = os.path.join(os.path.dirname(__file__), "todo_data.json")

# やることのリスト。1 つを {"text": "牛乳を買う", "done": False} の形で持つ
tasks = []


def startup(ui):
    tasks.clear()
    tasks.extend(load())
    show(ui)


# --- 追加する -------------------------------------------------------------------


def on_add(ui):
    text = ui.get("task").strip()
    if not text:
        ui.alert("やることを書いてください")
        ui.focus("task")
        return
    if any(t["text"] == text for t in tasks):
        ui.alert(f"「{text}」はもうあります")
        ui.focus("task")
        return
    tasks.append({"text": text, "done": False})
    ui.set("task", "")
    ui.focus("task")
    save()
    show(ui)


def on_task(ui):  # 入力欄で Enter を押したときも追加する
    on_add(ui)


# --- 完了にする・消す --------------------------------------------------------------


def on_tasks(ui):  # リストで選んだ（選ぶと「完了 / 戻す」「消す」を押せるようになる）
    update_buttons(ui)


def on_done(ui):
    i = ui.selected_index("tasks")  # 選んでいる行の番号（0 から）。選んでいなければ None
    if i is None:
        return
    tasks[i]["done"] = not tasks[i]["done"]
    save()
    show(ui, select=i)


def on_tasks_double(ui):  # ダブルクリックでも、完了にする・戻す
    on_done(ui)


def on_remove(ui):
    i = ui.selected_index("tasks")
    if i is None:
        return
    del tasks[i]
    save()
    show(ui)


def on_clear_done(ui):
    done = [t for t in tasks if t["done"]]
    if not ui.confirm(f"完了した {len(done)} 件を消しますか？"):  # 「はい」なら True
        return
    tasks[:] = [t for t in tasks if not t["done"]]
    save()
    show(ui)


# --- 画面に出す ------------------------------------------------------------------


def show(ui, select=None):
    """やることをリストに出し、残りの件数とボタンを今の様子に合わせる。
    select に番号を渡すと、その行を選んだ状態にする"""
    ui.set_items("tasks", [label(t) for t in tasks])
    if select is not None:
        ui.set("tasks", label(tasks[select]))  # 同じやることは無いので、1 つだけ選ばれる
    left = sum(1 for t in tasks if not t["done"])
    ui.set("count", f"残り {left} 件（全部で {len(tasks)} 件）")
    update_buttons(ui)


def label(task):
    """リストに出す文字（完了なら ☑、まだなら ☐ を前に付ける）"""
    return ("☑ " if task["done"] else "☐ ") + task["text"]


def update_buttons(ui):
    """選んでいるときだけ「完了 / 戻す」「消す」を、
    完了したものがあるときだけ「完了を消す」を押せるようにする"""
    selected = ui.selected_index("tasks") is not None
    ui.enable(["done", "remove"], selected)
    ui.enable("clear_done", any(t["done"] for t in tasks))


# --- 保存と読み込み ----------------------------------------------------------------


def save():
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, ensure_ascii=False, indent=2)


def load():
    if not os.path.exists(DATA_FILE):
        return []  # まだ保存したことが無い
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)
