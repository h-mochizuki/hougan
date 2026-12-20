"""editor.json（hougan で作ったエディタ）の動作のうち、
メニューの「パネル」（パネルに別のファイルを埋め込む・分ける・取り込むなど）。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

import os

from hougan import core
from hougan.editor.ui.editor_common import refresh, say
from hougan.editor.ui.editor_menu_file import save

LAYOUT_TYPES = [("レイアウト", "*.json"), ("すべて", "*")]


def on_open_part(ui):
    """埋め込んだファイルを、このエディタの上にもう 1 つ開く（閉じるまで、こちらは操作できない）"""
    state = ui.edit_state
    path = state.part_file()
    if path is None:
        ui.alert("ファイルを埋め込んだパネルを 1 つ選んでください", "確認")
        return
    if not os.path.exists(path):
        ui.alert(f"{os.path.basename(path)} が見つかりません", "確認")
        return
    if core.package_file(state.widget()["file"]):  # 入れてあるパッケージのファイルは書き換えない
        ui.alert(
            f"{state.widget()['file']} は、入れてあるパッケージの中のパーツなので、"
            "ここでは直せません（直すときは、そのパッケージの元のファイルを開いてください）",
            "確認",
        )
        return
    say(ui, f"{os.path.basename(path)} を編集しています（閉じると、こちらに戻ります）")
    ui.open_modal("editor.json", data={"path": path})
    refresh(ui)
    say(ui, f"{os.path.basename(path)} の編集を終えました")


def on_split_part(ui):
    """選んでいるパネルの中身を、別のファイルに書き出して埋め込みにする"""
    state = ui.edit_state
    wd, problem = state.part_panel()
    if problem:
        ui.alert(problem, "確認")
        return
    if not state.path and not save(ui):  # ファイルの場所は、この画面からの相対パスで書く
        return
    path = ui.ask_save_file("中身を分けるファイル", LAYOUT_TYPES, ".json")
    if not path:
        return
    problem, message = state.split_part(path)
    finish_part(ui, problem, message)
    if not problem:
        offer_move_handlers(ui, path)


def offer_move_handlers(ui, part_path):
    """分けたパネルの中の部品の動作（on_<id>）が handlers にあれば、パーツの handlers に
    移すか聞く"""
    state = ui.edit_state
    plan = state.move_plan(part_path)
    if plan is None:
        return
    if isinstance(plan, str):
        ui.alert(plan, "確認")
        return
    funcs = "\n".join("・" + f for f in plan["funcs"][:10])
    if len(plan["funcs"]) > 10:
        funcs += f"\n（ほか {len(plan['funcs']) - 10} 個）"
    notes = ""
    if plan["missing"]:
        notes += (
            f"\n\n移す関数が {plan['from_name']} の {', '.join(plan['missing'])} を使っています。"
            "これは移さないので、移したあとで直してください"
        )
    if plan["left"]:
        notes += (
            f"\n\n{plan['from_name']} に残る所が {', '.join(plan['left'])} を呼んでいます。"
            "移すと呼べなくなります（パーツの関数は ui.part(...).call で呼ぶ）"
        )
    if not ui.confirm(
        f"分けた部品の動作 {len(plan['funcs'])} 個を、{plan['from_name']} から "
        f"{plan['to_name']} に移しますか？\n\n{funcs}{notes}\n\n（元に戻すでは戻りません）",
        "動作も移しますか？",
    ):
        say(
            ui,
            f"動作は {plan['from_name']} に残しました（実行すると警告します）",
        )
        return
    state.move_handlers(plan)
    say(ui, f"動作 {len(plan['funcs'])} 個を {plan['to_name']} に移しました")


def on_new_part(ui):
    """選んでいるパネルに、空のレイアウトのファイルを作って埋め込む（今の中身は消える）"""
    state = ui.edit_state
    wd, problem = state.part_panel()
    if problem:
        ui.alert(problem, "確認")
        return
    if not state.path and not save(ui):  # ファイルの場所は、この画面からの相対パスで書く
        return
    inner = [] if core.is_part(wd) else wd["panel"]["widgets"]
    if inner and not ui.confirm(
        f"パネルの中の部品 {len(inner)} 個は消えます（残すなら「中身を別のファイルに分ける...」）。"
        "新しいパーツを作りますか？"
    ):
        return
    path = ui.ask_save_file("新しいパーツのファイル", LAYOUT_TYPES, ".json")
    if path:
        finish_part(ui, *state.new_part(path))


def on_embed_part(ui):
    """選んでいるパネルに、レイアウトのファイルを埋め込む（今の中身は消える）"""
    state = ui.edit_state
    wd, problem = state.part_panel()
    if problem:
        ui.alert(problem, "確認")
        return
    if not state.path and not save(ui):
        return
    inner = [] if core.is_part(wd) else wd["panel"]["widgets"]
    if inner and not ui.confirm(f"パネルの中の部品 {len(inner)} 個は消えます。埋め込みますか？"):
        return
    path = ui.ask_open_file("埋め込むファイル", LAYOUT_TYPES)
    if path:
        finish_part(ui, *state.embed_part(path))


def on_fit_part(ui):
    state = ui.edit_state
    finish_part(ui, *state.fit_part())


def on_part_data(ui):
    """埋め込んだパネルの、パーツに渡す値（data）を JSON で書いてもらう"""
    state = ui.edit_state
    if state.part_file() is None:
        ui.alert("ファイルを埋め込んだパネルを 1 つ選んでください", "確認")
        return
    text = ui.ask_text(
        'パーツに渡す値を JSON で書いてください（例: {"title": "売上", "rows": 5}）。\n'
        "パーツの handlers では ui.data で読めます。空にすると外します。",
        "パーツに渡す値",
        state.part_data_text(),
    )
    if text is not None:
        finish_part(ui, *state.set_part_data(text))


def on_inline_part(ui):
    state = ui.edit_state
    finish_part(ui, *state.inline_part())


def finish_part(ui, problem, message):
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)
