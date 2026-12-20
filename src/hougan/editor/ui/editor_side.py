"""editor.json（hougan で作ったエディタ）の動作のうち、
左の部品の一覧と、右の欄（パーツ）から知らせを受ける動作（on_<パネルのid>_<名前>）。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

import os

from hougan.editor.ui import editor_menu_edit  # 互いに import し合うので、モジュールごと
from hougan.editor.ui.editor_common import field, redraw, refresh, say
from hougan.editor.ui.editor_menu_file import save


def on_palette_box_select(ui, value):  # 部品の一覧（パーツ）で選んだとき
    state = ui.edit_state
    say(ui, state.set_tool(value))


def on_props_apply(ui):
    """選んでいる部品を、右の欄の値にする（入力欄で Enter を押しても）。変えたら True"""
    state = ui.edit_state
    wd = state.widget()
    if not wd:
        return False
    old_id = wd["id"]
    props = ui.part("props")
    values = {k: props.get("prop_" + k) for k in ("id", "text", "tip", "align", "x", "y", "w", "h")}
    problem = state.apply_props(values, ui.part("columns_box").items_of("columns"))
    if problem:
        ui.alert(problem, "確認")
        return False
    refresh(ui)
    if state.selection[0] != old_id:
        rename_in_handlers(ui, old_id, state.selection[0])
    return True


def rename_in_handlers(ui, old_id, new_id):
    """id を変えたとき、handlers ファイルの on_<id> と ui.get("id") などを書き換えるか聞く"""
    state = ui.edit_state
    plan = state.rename_plan(old_id, new_id)
    if plan is None:
        return
    name, pre = plan["name"], plan["prefix"]
    if plan["conflict"]:
        ui.alert(
            f"{name} に {pre}{new_id} が既にあるため、書き換えませんでした。\n"
            f"{pre}{old_id} は手で直してください。",
            "確認",
        )
        return
    if not ui.confirm(
        f"{name} の中の id '{old_id}' を '{new_id}' に書き換えますか？\n\n"
        f"・関数名 {pre}{old_id}（呼び出しを含む）: {plan['funcs']} か所\n"
        f'・ui.get("{old_id}") などの id: {plan["calls"]} か所',
        "handlers も直しますか？",
    ):
        say(ui, f"{name} は書き換えませんでした（実行すると {pre}{old_id} を警告します）")
        return
    with open(plan["path"], "w", encoding="utf-8") as f:
        f.write(plan["source"])
    say(
        ui,
        f"{name} の '{old_id}' を '{new_id}' に書き換えました"
        f"（{plan['funcs'] + plan['calls']} か所）。レイアウトも保存してください",
    )


def on_props_delete(ui):
    editor_menu_edit.on_delete(ui)


def on_props_duplicate(ui):
    editor_menu_edit.on_duplicate(ui)


def on_props_write_handlers(ui):
    write_handlers(ui)


def write_handlers(ui, every=False):
    """handlers ファイルに on_<id>(ui) のひな形を書き足す（選択中の部品、または全部品）"""
    state = ui.edit_state
    widgets, problem = state.stub_targets(every)
    if problem:
        ui.alert(problem, "確認")
        return
    if not state.path and not save(ui):  # ファイル名はレイアウトの保存先で決まる
        return
    say(ui, state.write_stubs(widgets))


def on_props_widget_props(ui):
    """選択中の部品の設定の項目（props）を書くダイアログ（props_dialog.json）を開く"""
    state = ui.edit_state
    wd, problem = state.props_target()
    if problem:
        ui.alert(problem, "確認")
        return
    said = []

    def try_apply(values):
        problem, message = state.set_props(values)
        if message:
            said.append(message)
        return problem

    base_dir = os.path.dirname(state.path) if state.path else ""
    data = {
        "id": wd["id"], "type": wd["type"], "values": dict(wd.get("props", {})),
        "base_dir": base_dir, "apply": try_apply,
    }  # fmt: skip
    if ui.open_modal("props_dialog.json", data=data):
        refresh(ui)
        if said:
            say(ui, said[-1])


def on_props_custom_use(ui):
    """選択中の自由枠の作り方（"use" と "options"）を書いてもらう"""
    state = ui.edit_state
    _, problem = state.custom_target()
    if problem:
        ui.alert(problem, "確認")
        return
    use, options = state.custom_use_texts()
    use = ui.ask_text(
        "自由枠の中身を作る関数を「モジュール:関数」で書いてください\n"
        "（例: videoplayer.widget:Player）。その関数が (ui, frame, options) で中身を作ります。\n"
        "空にすると、handlers の build_<id> で作ります。",
        "自由枠の作り方（use）",
        use,
    )
    if use is None:
        return
    if use.strip():
        options = ui.ask_text(
            '作る関数に渡す値を JSON で書いてください（例: {"controls": true}）。\n'
            "空なら渡しません。",
            "渡す値（options）",
            options,
        )
        if options is None:
            return
    problem, message = state.set_custom_use(use, options)
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)


def on_props_edit_check(ui):
    """選択中の部品の入力チェックを決めるダイアログ（check_dialog.json）を開く"""
    state = ui.edit_state
    wd, problem = state.check_target()
    if problem:
        ui.alert(problem, "確認")
        return
    said = []

    def try_apply(form):
        problem, message = state.apply_check(form)
        if message:
            said.append(message)
        return problem

    data = {"id": wd["id"], "type": wd["type"], "rules": wd.get("check"), "apply": try_apply}
    if ui.open_modal("check_dialog.json", data=data):
        refresh(ui)
        if said:
            say(ui, said[-1])


def on_columns_box_edit(ui):  # 表の列の幅・寄せ方を書き換えたら、すぐ決める
    state = ui.edit_state
    if not on_props_apply(ui):  # 決められなければ、表を元に戻す
        ui.part("columns_box").set_items("columns", state.columns_rows())


def on_inner_box_tab(ui, number):  # タブ番号を変えたとき
    state = ui.edit_state
    state.tab = number - 1
    for wid, value in state.props().items():
        if wid.startswith("inner_"):
            field(ui, wid).set(wid, value)
    redraw(ui)  # 方眼のタブにも、そのタブの中身を描く


def on_inner_box_apply(ui):
    state = ui.edit_state
    inner = ui.part("inner_box")
    problem, message = state.apply_inner(inner.get("inner_cols"), inner.get("inner_rows"))
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)


def on_inner_box_enter(ui):
    state = ui.edit_state
    problem = state.enter()
    if problem:
        ui.alert(problem)
        return
    refresh(ui)


def on_panel_box_apply(ui):
    state = ui.edit_state
    box = ui.part("panel_box")
    problem = state.apply_panel(
        box.get("panel_cols"), box.get("panel_rows"),
        box.get("panel_grow_cols"), box.get("panel_grow_rows"),
    )  # fmt: skip
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
