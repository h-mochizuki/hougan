"""editor.json（hougan で作り直しているエディタの画面）の動作。

いまは、レイアウトを開いて方眼に描く・クリックで選んで右の欄に出す・パネルの中に入る・
拡大と縮小まで。中身が pass の関数は、まだ作っていない操作。
編集の状態は editor_state.py（役割ごとに editor_mouse.py などに分けてある）、
方眼を描くのは editor_draw.py（どれもこのフォルダ）。
決まりごとの多くは hougan/editor/model.py にあり、そこから呼ぶ。
動かして見る: uv run hougan run src/hougan/editor/ui/editor.json
"""

import os
import subprocess
import sys

import editor_draw
from editor_props import MOVE_MESSAGE
from editor_state import START_MESSAGE, EditState

from hougan import core, menu
from hougan.editor import model

state = EditState()

# 右の欄は、パネルに埋め込んだ別のファイル（パーツ）。欄の id の頭で、どのパーツのものかが決まる
FIELD_PARTS = {"prop_": "props", "inner_": "inner_box", "panel_": "panel_box"}


def field(ui, wid):
    """右の欄の欄 wid があるパーツの ui"""
    return ui.part(next(pid for pre, pid in FIELD_PARTS.items() if wid.startswith(pre)))


def palette(ui):
    return ui.part("palette_box")


def startup(ui):
    for key, (dx, dy) in ARROWS.items():  # 矢印キーで、選んでいる部品を 1 マス動かす
        ui.bind_key("grid", key, lambda ui, dx=dx, dy=dy: nudge(ui, dx, dy))
    ui.bind_key("grid", "Escape", clear_selection)
    state.new()
    palette(ui).set_items("palette", state.palette_names())
    palette(ui).select_index("palette", 0)
    ui.set("status", START_MESSAGE)
    refresh(ui)
    path = (ui.data or {}).get("path")  # hougan edit レイアウト.json で開いたとき
    if path:
        load_path(ui, path)


MENU_EXAMPLE = (
    "例:\nファイル\n  開く... = open [Ctrl+O]\n  -\n  終了 = quit [Ctrl+Q]\n"
    "表示\n  [x] 折り返す = wrap"
)
POPUP_EXAMPLE = "例:\nshape_menu\n  塗る = paint\n  手前へ = front\n  -\n  消す = remove"
PASTE_NOTE = "（Ctrl+V で貼り付け。別のパネルやタブ、別に開いたエディタにも貼れます）"
ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}


def clear_selection(ui):
    """Esc: 選択を外す"""
    state.selection = []
    refresh(ui)
    say(ui, START_MESSAGE)


def on_key_ctrl_shift_z(ui):
    """Ctrl+Shift+Z でも、やり直す（Ctrl+Y と同じ）"""
    on_redo(ui)


def nudge(ui, dx, dy):
    if state.move_selected(dx, dy):
        refresh(ui)


def refresh(ui):
    """方眼・右の欄・タイトル・パンくずを、いまの状態に合わせる"""
    redraw(ui)
    for wid, value in state.props().items():
        field(ui, wid).set(wid, value)
    ui.part("columns_box").set_items("columns", state.columns_rows())
    props = ui.part("props")
    (props.enable if state.can_align() else props.disable)("prop_align")
    panel, _ = state.part_panel()
    part = panel is not None and core.is_part(panel)
    (ui.enable if part else ui.disable)(["open_part", "inline_part", "part_data", "fit_part"])
    (ui.enable if panel is not None and not part else ui.disable)("split_part")
    (ui.enable if panel is not None else ui.disable)("embed_part")
    ui.set("crumb", "  >  ".join(state.crumbs))
    (ui.enable if state.stack else ui.disable)("go_up")
    ui.set_title(state.title())
    ui.set("show_tab", state.show_tab)
    # 変えたあとは、閉じるときに「保存しますか？」と聞く
    ui.confirm_close(state.dirty, message="変更を保存しますか？", save=save)


def redraw(ui):
    editor_draw.draw(ui, ui.canvas("grid"), state)


def say(ui, text):
    ui.set("status", text)


def on_go_up(ui):
    state.go_up()
    refresh(ui)


def on_palette_box_select(ui, index):  # 部品の一覧（パーツ）で選んだとき
    say(ui, state.set_tool(index))


def on_grid(ui):
    cv = ui.canvas("grid")
    cx, cy = editor_draw.cell_at(ui, cv, state.doc)
    state.press(cx, cy, editor_draw.on_handle(ui, cv, state), add=cv.shift or cv.ctrl)
    refresh(ui)
    editor_draw.draw_ghosts(ui, cv, state)
    say(ui, state.selection_message() or (MOVE_MESSAGE if state.selection else START_MESSAGE))


def on_grid_drag(ui):
    if not state.drag:
        return
    cv = ui.canvas("grid")
    state.motion(*editor_draw.cell_at(ui, cv, state.doc))
    if state.band():  # 範囲で選んでいる間は、選んだ部品の枠も変わる
        redraw(ui)
    editor_draw.draw_ghosts(ui, cv, state)


def on_grid_release(ui):
    message = state.release()
    if state.tool is None and palette(ui).selected_index("palette") != 0:
        palette(ui).select_index("palette", 0)  # 置いたら「選択・移動」に戻る
    refresh(ui)
    if message:
        say(ui, message)


def on_grid_double(ui):
    cv = ui.canvas("grid")
    wd = model.hit(state.panel(), *editor_draw.cell_at(ui, cv, state.doc))
    if wd and core.is_part(wd):
        on_open_part(ui)
    elif wd and core.has_inner(wd):
        state.enter(wd["id"])
        refresh(ui)


def on_grid_wheel(ui):
    """Ctrl+ホイールで拡大・縮小。ほかはスクロール（Shift を押していれば横）"""
    cv = ui.canvas("grid")
    if cv.ctrl:
        zoom(ui, model.next_zoom(cv.zoom, cv.wheel), *cv.mouse)
    else:
        cv.scroll_wheel()


def on_grid_right(ui):
    """右クリック: その列・行を伸ばすかの切り替えと、整列（2 つ以上選んでいるとき）のメニュー"""
    cv = ui.canvas("grid")
    cx, cy = editor_draw.cell_at(ui, cv, state.doc)
    grow = state.grow_at(cx, cy)
    if grow is None:
        return
    state.context = (cx, cy)
    ui.set("grow_col", grow[0])
    ui.set("grow_row", grow[1])
    ui.set_label("grow_col", f"列 {cx} を伸ばす")
    ui.set_label("grow_row", f"行 {cy} を伸ばす")
    aligns = [f"popup_align_{how}" for how in model.ALIGNS]
    (ui.enable if len(state.selected()) > 1 else ui.disable)(aligns)
    ui.popup("grid_menu")


def zoom(ui, factor, x=None, y=None):
    """表示の倍率を factor にする（None で自動）"""
    state.zoom = factor
    cv = ui.canvas("grid")
    cv.set_zoom(factor or 1, x, y)
    say(ui, f"表示の倍率: {round(cv.zoom * 100)}%（Ctrl++ / Ctrl+- / Ctrl+0）")


def on_props_apply(ui):
    """選んでいる部品を、右の欄の値にする（入力欄で Enter を押しても）。変えたら True"""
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
    on_delete(ui)


def on_props_duplicate(ui):
    on_duplicate(ui)


def on_props_write_handlers(ui):
    write_handlers(ui)


def write_handlers(ui, every=False):
    """handlers ファイルに on_<id>(ui) のひな形を書き足す（選択中の部品、または全部品）"""
    widgets, problem = state.stub_targets(every)
    if problem:
        ui.alert(problem, "確認")
        return
    if not state.path and not save(ui):  # ファイル名はレイアウトの保存先で決まる
        return
    say(ui, state.write_stubs(widgets))


def on_props_edit_check(ui):
    """選択中の部品の入力チェックを決めるダイアログ（check_dialog.json）を開く"""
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
    if not on_props_apply(ui):  # 決められなければ、表を元に戻す
        ui.part("columns_box").set_items("columns", state.columns_rows())


def on_inner_box_tab(ui, number):  # タブ番号を変えたとき
    state.tab = number - 1
    for wid, value in state.props().items():
        if wid.startswith("inner_"):
            field(ui, wid).set(wid, value)
    redraw(ui)  # 方眼のタブにも、そのタブの中身を描く


def on_inner_box_apply(ui):
    inner = ui.part("inner_box")
    problem, message = state.apply_inner(inner.get("inner_cols"), inner.get("inner_rows"))
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)


def on_inner_box_enter(ui):
    problem = state.enter()
    if problem:
        ui.alert(problem)
        return
    refresh(ui)


def on_panel_box_apply(ui):
    box = ui.part("panel_box")
    problem = state.apply_panel(
        box.get("panel_cols"), box.get("panel_rows"),
        box.get("panel_grow_cols"), box.get("panel_grow_rows"),
    )  # fmt: skip
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)


def on_new(ui):
    if confirm_discard(ui):
        state.new()
        refresh(ui)


def confirm_discard(ui):
    """変えたものを捨ててよいか聞く（保存するなら保存する）。続けてよければ True"""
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
    path = ui.ask_save_file(filetypes=[("レイアウト", "*.json")], default_ext=".json")
    if not path:
        return False
    state.path = path
    return save(ui)


def on_save_as(ui):
    save_as(ui)


def on_run(ui):
    if not save(ui):  # 問題があれば、保存のときに知らせる
        return
    subprocess.Popen([sys.executable, "-m", "hougan", "run", state.path])
    say(ui, "実行しました（別ウィンドウ）")


# ---- パネルに別のファイルを埋め込む（パーツ）
LAYOUT_TYPES = [("レイアウト", "*.json"), ("すべて", "*")]


def on_open_part(ui):
    """埋め込んだファイルを、このエディタの上にもう 1 つ開く（閉じるまで、こちらは操作できない）"""
    path = state.part_file()
    if path is None:
        ui.alert("ファイルを埋め込んだパネルを 1 つ選んでください", "確認")
        return
    if not os.path.exists(path):
        ui.alert(f"{os.path.basename(path)} が見つかりません", "確認")
        return
    say(ui, f"{os.path.basename(path)} を編集しています（閉じると、こちらに戻ります）")
    ui.open_modal("editor.json", data={"path": path})
    refresh(ui)
    say(ui, f"{os.path.basename(path)} の編集を終えました")


def on_split_part(ui):
    """選んでいるパネルの中身を、別のファイルに書き出して埋め込みにする"""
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


def on_embed_part(ui):
    """選んでいるパネルに、レイアウトのファイルを埋め込む（今の中身は消える）"""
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
    finish_part(ui, *state.fit_part())


def on_part_data(ui):
    """埋め込んだパネルの、パーツに渡す値（data）を JSON で書いてもらう"""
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
    finish_part(ui, *state.inline_part())


def finish_part(ui, problem, message):
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)


def on_quit(ui):
    ui.close()


def on_undo(ui):
    if state.undo():
        refresh(ui)
    else:
        say(ui, "これ以上戻せません")


def on_redo(ui):
    if state.redo():
        refresh(ui)
    else:
        say(ui, "これ以上やり直せません")


def on_cut(ui):
    n = len(state.selected())
    if copy(ui, "切り取り"):
        state.delete_selected()
        refresh(ui)
        say(
            ui,
            f"{n} 個を切り取りました{PASTE_NOTE}",
        )


def on_copy(ui):
    copy(ui, "コピー")


def copy(ui, done):
    """選択中の部品をクリップボードに入れる（ほかのアプリや、別に開いたエディタでも読める）"""
    text = state.copy()
    if text is None:
        say(ui, f"{done}する部品を選んでください")
        return False
    ui.copy_text(text)
    say(
        ui,
        f"{len(state.selected())} 個を{done}しました{PASTE_NOTE}",
    )
    return True


def on_paste(ui):
    new, problem = state.paste_text(ui.paste_text())
    show_pasted(ui, new, problem, f"{len(new or [])} 個を貼り付けました")


def show_pasted(ui, new, problem, done):
    """貼り付け・複製のあと。置く空きが無ければダイアログで、ほかの問題は下の欄で知らせる"""
    if new is not None:
        refresh(ui)
        say(ui, done)
    elif "空きがありません" in problem:
        ui.alert(problem, "確認")
    else:
        say(ui, problem)


def on_duplicate(ui):
    first = state.selected()[0]["id"] if state.selected() else None
    new, problem = state.duplicate()
    if new and len(new) == 1:
        done = f"{first} を {new[0]['id']} として複製しました"
    else:
        done = f"{len(new or [])} 個を複製しました"
    show_pasted(ui, new, problem, done)


def on_delete(ui):
    message = state.delete_selected()
    refresh(ui)
    if message:
        say(ui, message)


def on_select_all(ui):
    state.select_all()
    refresh(ui)
    say(ui, state.selection_message() or MOVE_MESSAGE)


def on_write_handlers(ui):
    write_handlers(ui)


def on_write_all_handlers(ui):
    write_handlers(ui, every=True)


def align(ui, how):
    message = state.align(how)
    refresh(ui)
    say(ui, message)


def on_align_left(ui):
    align(ui, "left")


def on_align_right(ui):
    align(ui, "right")


def on_align_hcenter(ui):
    align(ui, "hcenter")


def on_align_top(ui):
    align(ui, "top")


def on_align_bottom(ui):
    align(ui, "bottom")


def on_align_vcenter(ui):
    align(ui, "vcenter")


def on_align_width(ui):
    align(ui, "width")


def on_align_height(ui):
    align(ui, "height")


def on_align_hspace(ui):
    align(ui, "hspace")


def on_align_vspace(ui):
    align(ui, "vspace")


def on_show_tab(ui):
    state.show_tab = ui.get("show_tab")
    redraw(ui)


def on_tab_first(ui):
    tab_changed(ui, state.reorder_tab("first"))


def on_tab_prev(ui):
    tab_changed(ui, state.reorder_tab("prev"))


def on_tab_next(ui):
    tab_changed(ui, state.reorder_tab("next"))


def on_tab_last(ui):
    tab_changed(ui, state.reorder_tab("last"))


def on_tab_sort(ui):
    tab_changed(ui, state.sort_tab())


def tab_changed(ui, message):
    ui.set("show_tab", True)  # 順番を変えたら、番号を出す
    refresh(ui)
    if message:
        say(ui, message)


def on_set_title(ui):
    title = ui.ask_text("ウィンドウのタイトル:", "画面のタイトル", state.doc["title"])
    if state.set_title(title):
        refresh(ui)


def on_edit_menu(ui):
    """メニューバーを、字下げした文章の形で編集するダイアログを開く"""
    edit_menu_text(ui, "メニューバー", menu.TEXT_HELP, MENU_EXAMPLE, state.menu_text(),
                   state.apply_menu_text)  # fmt: skip


def edit_menu_text(ui, title, help_text, example, text, apply):
    """メニューを文章で書くダイアログ（menu_dialog.json）を開き、OK なら apply(文章) で変える"""
    said = []

    def try_apply(new_text):
        problem, message = apply(new_text)
        if message:
            said.append(message)
        return problem

    data = {"title": title, "help": help_text, "example": example, "text": text}
    if ui.open_modal("menu_dialog.json", data={**data, "apply": try_apply}):
        refresh(ui)
        if said:
            say(ui, said[-1])


def on_edit_popups(ui):
    """右クリックメニューを、字下げした文章の形で編集するダイアログを開く"""
    edit_menu_text(ui, "右クリックメニュー", menu.POPUP_HELP, POPUP_EXAMPLE, state.popups_text(),
                   state.apply_popups_text)  # fmt: skip


def on_set_confirm_close(ui):
    """閉じるときに出す確認の文を決める（空にすると確認しない）"""
    text = ui.ask_text(
        "画面を閉じるときに出す確認の文（空にすると確認しない）:\n"
        "動作の中で ui.confirm_close() / ui.confirm_close(False) で切り替えることもできます",
        "閉じるときの確認",
        state.close_message(),
    )
    if text is None:
        return  # キャンセル
    message = state.set_confirm_close(text)
    if message:
        refresh(ui)
        say(ui, message)


def on_set_cell(ui):
    lo, hi = state.CELL_RANGE
    n = ui.ask_int(
        f"1マスのピクセル数 ({lo}〜{hi}、96dpi の画面での大きさ):",
        "1マスの大きさ",
        state.doc["cell"],
        min=lo,
        max=hi,
    )
    if n is not None and state.set_cell(n):
        refresh(ui)


def on_zoom_in(ui):
    zoom(ui, model.next_zoom(ui.canvas("grid").zoom, 1))


def on_zoom_out(ui):
    zoom(ui, model.next_zoom(ui.canvas("grid").zoom, -1))


def on_key_ctrl_equal(ui):
    """Ctrl+=（US 配列で「+」のキー。Shift を押さなくても拡大できるように）"""
    on_zoom_in(ui)


def on_key_ctrl_numplus(ui):  # テンキーの +
    on_zoom_in(ui)


def on_key_ctrl_numminus(ui):  # テンキーの -
    on_zoom_out(ui)


def on_zoom_auto(ui):
    zoom(ui, None)


def on_grow_col(ui):
    say(ui, state.toggle_grow("cols", state.context[0]))
    refresh(ui)


def on_grow_row(ui):
    say(ui, state.toggle_grow("rows", state.context[1]))
    refresh(ui)


def on_popup_align_left(ui):
    align(ui, "left")


def on_popup_align_right(ui):
    align(ui, "right")


def on_popup_align_hcenter(ui):
    align(ui, "hcenter")


def on_popup_align_top(ui):
    align(ui, "top")


def on_popup_align_bottom(ui):
    align(ui, "bottom")


def on_popup_align_vcenter(ui):
    align(ui, "vcenter")


def on_popup_align_width(ui):
    align(ui, "width")


def on_popup_align_height(ui):
    align(ui, "height")


def on_popup_align_hspace(ui):
    align(ui, "hspace")


def on_popup_align_vspace(ui):
    align(ui, "vspace")
