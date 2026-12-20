"""editor.json（hougan で作ったエディタ）の動作のうち、
画面のあちこちから使う、描き直す・右の欄に出す・下の欄に出すなど。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

from hougan import core
from hougan.editor.ui import editor_draw

# 右の欄は、パネルに埋め込んだ別のファイル（パーツ）。欄の id の頭で、どのパーツのものかが決まる
FIELD_PARTS = {"prop_": "props", "inner_": "inner_box", "panel_": "panel_box"}


def field(ui, wid):
    """右の欄の欄 wid があるパーツの ui"""
    return ui.part(next(pid for pre, pid in FIELD_PARTS.items() if wid.startswith(pre)))


def palette(ui):
    return ui.part("palette_box")


def refresh(ui):
    """方眼・右の欄・タイトル・パンくずを、いまの状態に合わせる"""
    state = ui.edit_state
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
    (ui.enable if panel is not None else ui.disable)(["embed_part", "new_part"])
    ui.set("crumb", "  >  ".join(state.crumbs))
    (ui.enable if state.stack else ui.disable)("go_up")
    ui.set_title(state.title())
    ui.set("show_tab", state.show_tab)
    # 変えたあとは、閉じるときに「保存しますか？」と聞く
    from hougan.editor.ui.editor_menu_file import (
        save,  # editor_menu_file はこのファイルを import するので、使うときに
    )

    ui.confirm_close(state.dirty, message="変更を保存しますか？", save=save)


def redraw(ui):
    state = ui.edit_state
    editor_draw.draw(ui, ui.canvas("grid"), state)


def say(ui, text):
    ui.set("status", text)
