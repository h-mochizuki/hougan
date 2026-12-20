"""editor.json（hougan で作ったエディタ）の動作のうち、
メニューの「編集」「整列」「Tab の順番」と、右クリックメニューの整列。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

from hougan.editor.ui import editor_side  # 互いに import し合うので、モジュールごと
from hougan.editor.ui.editor_common import redraw, refresh, say
from hougan.editor.ui.editor_props import MOVE_MESSAGE

PASTE_NOTE = "（Ctrl+V で貼り付け。別のパネルやタブ、別に開いたエディタにも貼れます）"


def on_undo(ui):
    state = ui.edit_state
    if state.undo():
        refresh(ui)
    else:
        say(ui, "これ以上戻せません")


def on_redo(ui):
    state = ui.edit_state
    if state.redo():
        refresh(ui)
    else:
        say(ui, "これ以上やり直せません")


def on_cut(ui):
    state = ui.edit_state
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
    state = ui.edit_state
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
    state = ui.edit_state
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
    state = ui.edit_state
    first = state.selected()[0]["id"] if state.selected() else None
    new, problem = state.duplicate()
    if new and len(new) == 1:
        done = f"{first} を {new[0]['id']} として複製しました"
    else:
        done = f"{len(new or [])} 個を複製しました"
    show_pasted(ui, new, problem, done)


def on_delete(ui):
    state = ui.edit_state
    message = state.delete_selected()
    refresh(ui)
    if message:
        say(ui, message)


def on_select_all(ui):
    state = ui.edit_state
    state.select_all()
    refresh(ui)
    say(ui, state.selection_message() or MOVE_MESSAGE)


def on_write_handlers(ui):
    editor_side.write_handlers(ui)


def on_write_all_handlers(ui):
    editor_side.write_handlers(ui, every=True)


def align(ui, how):
    state = ui.edit_state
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
    state = ui.edit_state
    state.show_tab = ui.get("show_tab")
    redraw(ui)


def on_tab_first(ui):
    state = ui.edit_state
    tab_changed(ui, state.reorder_tab("first"))


def on_tab_prev(ui):
    state = ui.edit_state
    tab_changed(ui, state.reorder_tab("prev"))


def on_tab_next(ui):
    state = ui.edit_state
    tab_changed(ui, state.reorder_tab("next"))


def on_tab_last(ui):
    state = ui.edit_state
    tab_changed(ui, state.reorder_tab("last"))


def on_tab_sort(ui):
    state = ui.edit_state
    tab_changed(ui, state.sort_tab())


def tab_changed(ui, message):
    ui.set("show_tab", True)  # 順番を変えたら、番号を出す
    refresh(ui)
    if message:
        say(ui, message)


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
