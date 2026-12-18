"""editor.json（hougan で作り直しているエディタの画面）の動作。

いまは、レイアウトを開いて方眼に描く・クリックで選んで右の欄に出す・パネルの中に入る・
拡大と縮小まで。中身が pass の関数は、まだ作っていない操作。
編集の状態は editor_state.py、方眼を描くのは editor_draw.py（どちらもこのフォルダ）。
決まりごとの多くは hougan/editor/model.py にあり、そこから呼ぶ。
動かして見る: uv run hougan run src/hougan/editor/ui/editor.json
"""

import subprocess
import sys

import editor_draw
from editor_state import MOVE_MESSAGE, START_MESSAGE, EditState

from hougan.editor import model

state = EditState()


def startup(ui):
    for key, (dx, dy) in ARROWS.items():  # 矢印キーで、選んでいる部品を 1 マス動かす
        ui.bind_key("grid", key, lambda ui, dx=dx, dy=dy: nudge(ui, dx, dy))
    state.new()
    ui.set_items("palette", state.palette_names())
    ui.select_index("palette", 0)
    ui.set("status", START_MESSAGE)
    refresh(ui)


PASTE_NOTE = "（Ctrl+V で貼り付け。別のパネルやタブ、別に開いたエディタにも貼れます）"
ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}


def nudge(ui, dx, dy):
    if state.move_selected(dx, dy):
        refresh(ui)


def refresh(ui):
    """方眼・右の欄・タイトル・パンくずを、いまの状態に合わせる"""
    redraw(ui)
    for wid, value in state.props().items():
        ui.set(wid, value)
    ui.set_items("columns", state.columns_rows())
    ui.set("crumb", "  >  ".join(state.crumbs))
    (ui.enable if state.stack else ui.disable)("go_up")
    ui.set_title(state.title())
    # 変えたあとは、閉じるときに「保存しますか？」と聞く
    ui.confirm_close(state.dirty, message="変更を保存しますか？", save=save)


def redraw(ui):
    editor_draw.draw(ui, ui.canvas("grid"), state)


def say(ui, text):
    ui.set("status", text)


def on_go_up(ui):
    state.go_up()
    refresh(ui)


def on_palette(ui):
    say(ui, state.set_tool(ui.selected_index("palette") or 0))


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
    if state.tool is None and ui.selected_index("palette") != 0:
        ui.select_index("palette", 0)  # 置いたら「選択・移動」に戻る
    refresh(ui)
    if message:
        say(ui, message)


def on_grid_double(ui):
    cv = ui.canvas("grid")
    wd = model.hit(state.panel(), *editor_draw.cell_at(ui, cv, state.doc))
    if wd and wd["type"] in ("panel", "tabs"):
        state.enter(wd["id"])
        refresh(ui)


def on_grid_wheel(ui):
    """Ctrl+ホイールで拡大・縮小。ほかはスクロール（Shift を押していれば横）"""
    cv = ui.canvas("grid")
    if cv.ctrl:
        zoom(ui, model.next_zoom(cv.zoom, cv.wheel), *cv.mouse)
    else:
        cv.scroll_wheel()


def zoom(ui, factor, x=None, y=None):
    """表示の倍率を factor にする（None で自動）"""
    state.zoom = factor
    cv = ui.canvas("grid")
    cv.set_zoom(factor or 1, x, y)
    say(ui, f"表示の倍率: {round(cv.zoom * 100)}%（Ctrl++ / Ctrl+- / Ctrl+0）")


def on_prop_id(ui):
    on_btn_apply(ui)


def on_prop_text(ui):
    on_btn_apply(ui)


def on_prop_tip(ui):
    on_btn_apply(ui)


def on_prop_x(ui):
    on_btn_apply(ui)


def on_prop_y(ui):
    on_btn_apply(ui)


def on_prop_w(ui):
    on_btn_apply(ui)


def on_prop_h(ui):
    on_btn_apply(ui)


def on_btn_apply(ui):
    """選んでいる部品を、右の欄の値にする（入力欄で Enter を押しても）。変えたら True"""
    wd = state.widget()
    if not wd:
        return False
    old_id = wd["id"]
    values = {k: ui.get("prop_" + k) for k in ("id", "text", "tip", "x", "y", "w", "h")}
    problem = state.apply_props(values, ui.items_of("columns"))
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


def on_btn_delete(ui):
    on_delete(ui)


def on_btn_duplicate(ui):
    on_duplicate(ui)


def on_btn_write_handlers(ui):
    # ボタン「動作を書く (Ctrl+E)」: 押されたときに呼ばれる
    pass


def on_btn_edit_check(ui):
    # ボタン「入力チェック...」: 押されたときに呼ばれる
    pass


def on_columns(ui):
    # 表: 行が選ばれたときに呼ばれる
    pass


def on_columns_edit(ui):
    if not on_btn_apply(ui):  # 幅・寄せ方を書き換えたら、すぐ決める
        ui.set_items("columns", state.columns_rows())  # 決められなければ、表を元に戻す


def on_inner_tab(ui):
    state.tab = int(ui.get("inner_tab")) - 1
    for wid, value in state.props().items():
        if wid.startswith("inner_"):
            ui.set(wid, value)


def on_inner_cols(ui):
    on_btn_apply_inner(ui)


def on_inner_rows(ui):
    on_btn_apply_inner(ui)


def on_btn_apply_inner(ui):
    problem, message = state.apply_inner(ui.get("inner_cols"), ui.get("inner_rows"))
    if problem:
        ui.alert(problem, "確認")
        return
    refresh(ui)
    if message:
        say(ui, message)


def on_btn_enter_inner(ui):
    problem = state.enter()
    if problem:
        ui.alert(problem)
        return
    refresh(ui)


def on_panel_cols(ui):
    on_btn_apply_panel(ui)


def on_panel_rows(ui):
    on_btn_apply_panel(ui)


def on_panel_grow_cols(ui):
    on_btn_apply_panel(ui)


def on_panel_grow_rows(ui):
    on_btn_apply_panel(ui)


def on_btn_apply_panel(ui):
    problem = state.apply_panel(
        ui.get("panel_cols"), ui.get("panel_rows"),
        ui.get("panel_grow_cols"), ui.get("panel_grow_rows"),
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
    if not path:
        return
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
    # メニューの「動作を書く（選択中の部品）」: 選ばれたときに呼ばれる（Ctrl+E でも）
    pass


def on_write_all_handlers(ui):
    # メニューの「動作をまとめて書く（全部品）」: 選ばれたときに呼ばれる
    pass


def on_align_left(ui):
    # メニューの「左端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_right(ui):
    # メニューの「右端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_hcenter(ui):
    # メニューの「左右の中央をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_top(ui):
    # メニューの「上端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_bottom(ui):
    # メニューの「下端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_vcenter(ui):
    # メニューの「上下の中央をそろえる」: 選ばれたときに呼ばれる
    pass


def on_align_width(ui):
    # メニューの「幅をそろえる（最初に選んだ部品に合わせる）」: 選ばれたときに呼ばれる
    pass


def on_align_height(ui):
    # メニューの「高さをそろえる（最初に選んだ部品に合わせる）」: 選ばれたときに呼ばれる
    pass


def on_align_hspace(ui):
    # メニューの「横に等間隔に並べる」: 選ばれたときに呼ばれる
    pass


def on_align_vspace(ui):
    # メニューの「縦に等間隔に並べる」: 選ばれたときに呼ばれる
    pass


def on_show_tab(ui):
    # メニューの「Tab の順番を表示」: 選ばれたときに呼ばれる
    pass


def on_tab_first(ui):
    # メニューの「選択中の部品を最初にする」: 選ばれたときに呼ばれる
    pass


def on_tab_prev(ui):
    # メニューの「選択中の部品を1 つ前にする」: 選ばれたときに呼ばれる
    pass


def on_tab_next(ui):
    # メニューの「選択中の部品を1 つ後にする」: 選ばれたときに呼ばれる
    pass


def on_tab_last(ui):
    # メニューの「選択中の部品を最後にする」: 選ばれたときに呼ばれる
    pass


def on_tab_sort(ui):
    # メニューの「位置の順に並べ直す（上の行から、左から右へ）」: 選ばれたときに呼ばれる
    pass


def on_set_title(ui):
    # メニューの「画面のタイトル...」: 選ばれたときに呼ばれる
    pass


def on_edit_menu(ui):
    # メニューの「メニューバー...」: 選ばれたときに呼ばれる
    pass


def on_edit_popups(ui):
    # メニューの「右クリックメニュー...」: 選ばれたときに呼ばれる
    pass


def on_set_confirm_close(ui):
    # メニューの「閉じるときの確認...」: 選ばれたときに呼ばれる
    pass


def on_set_cell(ui):
    # メニューの「1マスの大きさ(px)...」: 選ばれたときに呼ばれる
    pass


def on_zoom_in(ui):
    zoom(ui, model.next_zoom(ui.canvas("grid").zoom, 1))


def on_zoom_out(ui):
    zoom(ui, model.next_zoom(ui.canvas("grid").zoom, -1))


def on_zoom_auto(ui):
    zoom(ui, None)


def on_grow_col(ui):
    # メニューの「この列を伸ばす」: 選ばれたときに呼ばれる
    pass


def on_grow_row(ui):
    # メニューの「この行を伸ばす」: 選ばれたときに呼ばれる
    pass


def on_popup_align_left(ui):
    # メニューの「左端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_right(ui):
    # メニューの「右端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_hcenter(ui):
    # メニューの「左右の中央をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_top(ui):
    # メニューの「上端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_bottom(ui):
    # メニューの「下端をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_vcenter(ui):
    # メニューの「上下の中央をそろえる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_width(ui):
    # メニューの「幅をそろえる（最初に選んだ部品に合わせる）」: 選ばれたときに呼ばれる
    pass


def on_popup_align_height(ui):
    # メニューの「高さをそろえる（最初に選んだ部品に合わせる）」: 選ばれたときに呼ばれる
    pass


def on_popup_align_hspace(ui):
    # メニューの「横に等間隔に並べる」: 選ばれたときに呼ばれる
    pass


def on_popup_align_vspace(ui):
    # メニューの「縦に等間隔に並べる」: 選ばれたときに呼ばれる
    pass
