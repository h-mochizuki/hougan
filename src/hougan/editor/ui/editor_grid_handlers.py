"""editor_grid.json（真ん中: 方眼）の動作。方眼のマウスとキー、右クリックメニュー。

編集の状態は、editor_common.host でたどったエディタの画面の ui.edit_state から受け取る。
描き直す・右の欄に出すなどは、エディタの画面の ui（host）に対して呼ぶ（方眼はこのパーツの中）。
"""

from hougan import core
from hougan.editor import model
from hougan.editor.ui import editor_draw, editor_menu_edit, editor_menu_panel, editor_menu_settings
from hougan.editor.ui.editor_common import host, palette, redraw, refresh, say
from hougan.editor.ui.editor_props import MOVE_ITEM, MOVE_MESSAGE
from hougan.editor.ui.editor_state import START_MESSAGE

ARROWS = {"Left": (-1, 0), "Right": (1, 0), "Up": (0, -1), "Down": (0, 1)}


def startup(ui):
    for key, (dx, dy) in ARROWS.items():  # 矢印キーで、選んでいる部品を 1 マス動かす
        ui.bind_key("grid", key, lambda ui, dx=dx, dy=dy: nudge(ui, dx, dy))
    ui.bind_key("grid", "Escape", clear_selection)


def clear_selection(ui):
    """Esc: 選択を外す"""
    editor = host(ui)
    editor.edit_state.selection = []
    refresh(editor)
    say(editor, START_MESSAGE)


def nudge(ui, dx, dy):
    editor = host(ui)
    if editor.edit_state.move_selected(dx, dy):
        refresh(editor)


def on_grid(ui):
    editor = host(ui)
    state = editor.edit_state
    cv = ui.canvas("grid")
    cx, cy = editor_draw.cell_at(ui, cv, state.doc)
    state.press(cx, cy, editor_draw.on_handle(ui, cv, state), add=cv.shift or cv.ctrl)
    refresh(editor)
    editor_draw.draw_ghosts(ui, cv, state)
    say(editor, state.selection_message() or (MOVE_MESSAGE if state.selection else START_MESSAGE))


def on_grid_drag(ui):
    editor = host(ui)
    state = editor.edit_state
    if not state.drag:
        return
    cv = ui.canvas("grid")
    state.motion(*editor_draw.cell_at(ui, cv, state.doc))
    if state.band():  # 範囲で選んでいる間は、選んだ部品の枠も変わる
        redraw(editor)
    editor_draw.draw_ghosts(ui, cv, state)


def on_grid_release(ui):
    editor = host(ui)
    state = editor.edit_state
    message = state.release()
    box = palette(editor)
    if state.tool is None and box is not None and box.tree("palette").selected_value != "":
        box.set("palette", [MOVE_ITEM])  # 置いたら「選択・移動」に戻る
    refresh(editor)
    if message:
        say(editor, message)


def on_grid_double(ui):
    editor = host(ui)
    state = editor.edit_state
    cv = ui.canvas("grid")
    wd = model.hit(state.panel(), *editor_draw.cell_at(ui, cv, state.doc))
    if wd and core.is_part(wd):
        editor_menu_panel.on_open_part(editor)
    elif wd and core.has_inner(wd):
        state.enter(wd["id"])
        refresh(editor)


def on_grid_wheel(ui):
    """Ctrl+ホイールで拡大・縮小。ほかはスクロール（Shift を押していれば横）"""
    cv = ui.canvas("grid")
    if cv.ctrl:
        editor_menu_settings.zoom(host(ui), model.next_zoom(cv.zoom, cv.wheel), *cv.mouse)
    else:
        cv.scroll_wheel()


def on_grid_right(ui):
    """右クリック: その列・行を伸ばすかの切り替えと、整列（2 つ以上選んでいるとき）のメニュー"""
    state = host(ui).edit_state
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


# ---- 右クリックメニュー（grid_menu）
def on_grow_col(ui):
    editor_menu_settings.on_grow_col(host(ui))


def on_grow_row(ui):
    editor_menu_settings.on_grow_row(host(ui))


def on_popup_align_left(ui):
    editor_menu_edit.align(host(ui), "left")


def on_popup_align_right(ui):
    editor_menu_edit.align(host(ui), "right")


def on_popup_align_hcenter(ui):
    editor_menu_edit.align(host(ui), "hcenter")


def on_popup_align_top(ui):
    editor_menu_edit.align(host(ui), "top")


def on_popup_align_bottom(ui):
    editor_menu_edit.align(host(ui), "bottom")


def on_popup_align_vcenter(ui):
    editor_menu_edit.align(host(ui), "vcenter")


def on_popup_align_width(ui):
    editor_menu_edit.align(host(ui), "width")


def on_popup_align_height(ui):
    editor_menu_edit.align(host(ui), "height")


def on_popup_align_hspace(ui):
    editor_menu_edit.align(host(ui), "hspace")


def on_popup_align_vspace(ui):
    editor_menu_edit.align(host(ui), "vspace")
