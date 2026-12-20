"""editor.json（hougan で作り直しているエディタの画面）の動作。

このファイルには、方眼のマウスとキーの動作と、起動（startup）を置く。
ほかの動作は役割ごとに分けて、ここで import して並べる（画面の動作は、このファイルの名前から探す）:
editor_side.py（左の一覧・右の欄）、editor_menu_file.py・editor_menu_edit.py・editor_menu_panel.py・
editor_menu_settings.py（メニュー）、editor_common.py（描き直す・下の欄に出すなど、共通のもの）。
分けたファイルは、開いたどのエディタからも共有されるので、編集の状態は持たず
ui.edit_state から受け取る。
編集の状態は editor_state.py（役割ごとに editor_mouse.py などに分けてある）、
方眼を描くのは editor_draw.py（どれもこのフォルダ）。
決まりごとの多くは hougan/editor/model.py にあり、そこから呼ぶ。
動かして見る: uv run hougan run src/hougan/editor/ui/editor.json
"""

from hougan import core
from hougan.editor import model
from hougan.editor.ui import editor_draw
from hougan.editor.ui.editor_common import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    palette,
    redraw,
    refresh,
    say,
)
from hougan.editor.ui.editor_menu_edit import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    on_align_bottom,
    on_align_hcenter,
    on_align_height,
    on_align_hspace,
    on_align_left,
    on_align_right,
    on_align_top,
    on_align_vcenter,
    on_align_vspace,
    on_align_width,
    on_copy,
    on_cut,
    on_delete,
    on_duplicate,
    on_paste,
    on_popup_align_bottom,
    on_popup_align_hcenter,
    on_popup_align_height,
    on_popup_align_hspace,
    on_popup_align_left,
    on_popup_align_right,
    on_popup_align_top,
    on_popup_align_vcenter,
    on_popup_align_vspace,
    on_popup_align_width,
    on_redo,
    on_select_all,
    on_show_tab,
    on_tab_first,
    on_tab_last,
    on_tab_next,
    on_tab_prev,
    on_tab_sort,
    on_undo,
    on_write_all_handlers,
    on_write_handlers,
)
from hougan.editor.ui.editor_menu_file import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    load_path,
    on_check_all,
    on_new,
    on_open,
    on_quit,
    on_run,
    on_save,
    on_save_as,
    save,
)
from hougan.editor.ui.editor_menu_panel import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    on_embed_part,
    on_fit_part,
    on_inline_part,
    on_new_part,
    on_open_part,
    on_part_data,
    on_split_part,
)
from hougan.editor.ui.editor_menu_settings import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    on_edit_menu,
    on_edit_popups,
    on_grow_col,
    on_grow_row,
    on_key_ctrl_equal,
    on_key_ctrl_numminus,
    on_key_ctrl_numplus,
    on_set_cell,
    on_set_confirm_close,
    on_set_title,
    on_zoom_auto,
    on_zoom_in,
    on_zoom_out,
    zoom,
)
from hougan.editor.ui.editor_props import MOVE_ITEM, MOVE_MESSAGE
from hougan.editor.ui.editor_side import (  # noqa: F401  画面の動作（on_<id>）として、この handlers に並べる
    on_columns_box_edit,
    on_inner_box_apply,
    on_inner_box_enter,
    on_inner_box_tab,
    on_palette_box_select,
    on_panel_box_apply,
    on_props_apply,
    on_props_custom_use,
    on_props_delete,
    on_props_duplicate,
    on_props_edit_check,
    on_props_widget_props,
    on_props_write_handlers,
)
from hougan.editor.ui.editor_state import START_MESSAGE, EditState

state = EditState()


def startup(ui):
    ui.edit_state = state  # 分けたファイル（editor_side.py など）は、ここから状態を受け取る
    for key, (dx, dy) in ARROWS.items():  # 矢印キーで、選んでいる部品を 1 マス動かす
        ui.bind_key("grid", key, lambda ui, dx=dx, dy=dy: nudge(ui, dx, dy))
    ui.bind_key("grid", "Escape", clear_selection)
    state.new()
    palette(ui).set_items("palette", state.palette_items())
    palette(ui).tree("palette").open_all()
    palette(ui).set("palette", [MOVE_ITEM])
    ui.set("status", START_MESSAGE)
    refresh(ui)
    path = (ui.data or {}).get("path")  # hougan edit レイアウト.json で開いたとき
    if path:
        load_path(ui, path)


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


def on_go_up(ui):
    state.go_up()
    refresh(ui)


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
    if state.tool is None and palette(ui).tree("palette").selected_value != "":
        palette(ui).set("palette", [MOVE_ITEM])  # 置いたら「選択・移動」に戻る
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
