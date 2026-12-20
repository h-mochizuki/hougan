"""editor.json（hougan で作ったエディタ）の動作のうち、
メニューの「ファイル」（新規・開く・保存・問題を調べる・実行・終了）。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

import subprocess
import sys

from hougan.editor.ui.editor_common import refresh, say


def on_new(ui):
    state = ui.edit_state
    if confirm_discard(ui):
        state.new()
        refresh(ui)


def confirm_discard(ui):
    """変えたものを捨ててよいか聞く（保存するなら保存する）。続けてよければ True"""
    state = ui.edit_state
    if not state.dirty:
        return True
    answer = ui.ask_yes_no_cancel("変更を保存しますか？")
    if answer is None:
        return False
    return save(ui) if answer else True


def on_open(ui):
    if not confirm_discard(ui):
        return
    path = ui.ask_open_file(filetypes=[("レイアウト", "*.json"), ("すべて", "*")])
    if path:
        load_path(ui, path)


def load_path(ui, path):
    """レイアウト path を開く。開けなければ知らせる。問題があれば知らせる（開きはする）"""
    state = ui.edit_state
    try:
        problems = state.load(path)
    except Exception as e:  # noqa: BLE001
        ui.alert(f"開けませんでした: {e}")
        return
    refresh(ui)
    if problems:
        ui.alert("このファイルには問題があります:\n" + "\n".join(problems))


def on_save(ui):
    save(ui)


def save(ui):
    """保存する（まだファイル名が無ければ聞く）。保存したら True。
    問題があれば知らせる（保存はする。ダイアログは、まだ知らせていない問題があるときだけ）"""
    state = ui.edit_state
    if not state.path:
        return save_as(ui)
    problems, new = state.save()
    refresh(ui)
    if not problems:
        say(ui, f"保存しました: {state.path}")
    else:
        say(ui, f"保存しました（問題が {len(problems)} 件あります）: {state.path}")
        if new:
            more = f"\n（ほか {len(problems) - 8} 件）" if len(problems) > 8 else ""
            ui.alert("保存しました。ただし、次の問題があります:\n" + "\n".join(problems[:8]) + more)
    return True


def on_check_all(ui):
    """この画面と、埋め込んだファイル（パーツ）の中までの問題を、まとめて調べて知らせる"""
    state = ui.edit_state
    problems = state.problems()
    if not problems:
        say(ui, "問題はありません（埋め込んだファイルも調べました）")
        ui.alert("問題はありません（埋め込んだファイルも調べました）", "問題を調べる")
        return
    say(ui, f"問題が {len(problems)} 件あります")
    more = f"\n（ほか {len(problems) - 20} 件）" if len(problems) > 20 else ""
    if any(" の中に入るのは " in p for p in problems):  # 大きさの違いは、メニューで直せる
        more += (
            "\n\n大きさの違いは、そのパネルを選んで"
            "「パネル」→「パネルを中身の大きさに合わせる」で直せます"
        )
    ui.alert(f"次の問題があります（{len(problems)} 件）:\n" + "\n".join(problems[:20]) + more,
             "問題を調べる")  # fmt: skip


def save_as(ui):
    state = ui.edit_state
    path = ui.ask_save_file(filetypes=[("レイアウト", "*.json")], default_ext=".json")
    if not path:
        return False
    state.path = path
    return save(ui)


def on_save_as(ui):
    save_as(ui)


def on_run(ui):
    state = ui.edit_state
    if not save(ui):  # 問題があれば、保存のときに知らせる
        return
    subprocess.Popen([sys.executable, "-m", "hougan", "run", state.path])
    say(ui, "実行しました（別ウィンドウ）")


def on_quit(ui):
    ui.close()
