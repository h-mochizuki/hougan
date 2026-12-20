"""editor.json（hougan で作り直しているエディタの画面）の動作。

このファイルには、起動（startup）と、画面に直に置いた部品の動作を置く。方眼のマウスとキーの動作は、
方眼のパーツ（editor_grid.json）の editor_grid_handlers.py にある。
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
    on_key_ctrl_equal,
    on_key_ctrl_numminus,
    on_key_ctrl_numplus,
    on_set_cell,
    on_set_confirm_close,
    on_set_screen_look,
    on_set_title,
    on_zoom_auto,
    on_zoom_in,
    on_zoom_out,
    zoom,
)
from hougan.editor.ui.editor_state import EditState

state = EditState()


def startup(ui):
    from hougan.editor import kit  # kit はこのフォルダのファイルを読むので、使うときに

    kit.start(
        ui, state
    )  # 分けたファイル（editor_side.py など）は、ui.edit_state から状態を受け取る
    path = (ui.data or {}).get("path")  # hougan edit レイアウト.json で開いたとき
    if path:
        load_path(ui, path)


def on_key_ctrl_shift_z(ui):
    """Ctrl+Shift+Z でも、やり直す（Ctrl+Y と同じ）"""
    on_redo(ui)


def on_go_up(ui):
    from hougan.editor import kit

    kit.go_up(ui)
