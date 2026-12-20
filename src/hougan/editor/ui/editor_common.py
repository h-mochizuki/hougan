"""editor.json（hougan で作ったエディタ）の動作のうち、
画面のあちこちから使う、描き直す・右の欄に出す・下の欄に出すなど。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

import os

from hougan import core
from hougan.editor.ui import editor_draw

# エディタの標準のパーツ: 種類 → ファイルの名前。パーツは、埋め込んだパネルの id ではなく、
# このファイルの名前で見つける（アプリが自分の画面に、好きな id で置ける。
# 置いていないパーツは使わない）
PART_FILES = {
    "grid": "editor_grid.json",
    "palette": "editor_palette.json",
    "props": "editor_props.json",
    "basic": "editor_basic.json",
    "widget_props": "editor_widget_props.json",
    "columns": "editor_columns.json",
    "inner": "editor_inner.json",
    "panel": "editor_panel.json",
}
# 右の欄の欄の id の頭 → どのパーツのものか（選択中の部品の欄は、props か basic のどちらか）
FIELD_PARTS = {"prop_": ("props", "basic"), "inner_": ("inner",), "panel_": ("panel",)}


def part(ui, kind):
    """エディタの画面 ui に埋め込んだ、種類 kind（PART_FILES）の標準のパーツの ui。無ければ None"""
    for p in ui.parts().values():
        if os.path.basename(p.layout_path or "") == PART_FILES[kind]:
            return p
    return None


def host(ui):
    """パーツの ui から、編集の状態（ui.edit_state）を持つ画面（エディタ）の ui をたどる"""
    while getattr(ui, "edit_state", None) is None and ui.parent is not None:
        ui = ui.parent
    return ui


def field(ui, wid):
    """右の欄の欄 wid があるパーツの ui（その欄のあるパーツを置いていなければ None）"""
    kinds = next(kinds for pre, kinds in FIELD_PARTS.items() if wid.startswith(pre))
    for kind in kinds:
        box = part(ui, kind)
        if box is not None and wid in box.items:
            return box
    return None


def palette(ui):
    return part(ui, "palette")


def has(ui, *ids):
    """画面 ui に、部品・メニューの項目 ids がみんなあるか
    （アプリが組んだ画面には、無いものもある）"""
    return all(i in ui.items for i in ids)


def refresh(ui):
    """方眼・右の欄・タイトル・パンくずを、いまの状態に合わせる"""
    state = ui.edit_state
    redraw(ui)
    for wid, value in state.props().items():
        box = field(ui, wid)
        if box is not None:
            box.set(wid, value)
    columns = part(ui, "columns")
    if columns is not None:
        columns.set_items("columns", state.columns_rows())
    props = part(ui, "props")
    if props is not None:
        (props.enable if state.can_align() else props.disable)("prop_align")
    settings = part(ui, "widget_props")
    if settings is not None:  # 選んだ部品の設定の項目を、その場に並べるパーツ
        settings.call("show", state.widget())
    panel, _ = state.part_panel()
    is_part = panel is not None and core.is_part(panel)
    for ids, on in (
        (["open_part", "inline_part", "part_data", "fit_part"], is_part),
        (["split_part"], panel is not None and not is_part),
        (["embed_part", "new_part"], panel is not None),
        (["go_up"], bool(state.stack)),
    ):
        ids = [i for i in ids if has(ui, i)]
        if ids:
            (ui.enable if on else ui.disable)(ids)
    if has(ui, "crumb"):
        ui.set("crumb", "  >  ".join(state.crumbs))
    ui.set_title(state.title())
    if has(ui, "show_tab"):
        ui.set("show_tab", state.show_tab)
    # 変えたあとは、閉じるときに「保存しますか？」と聞く
    from hougan.editor.ui.editor_menu_file import (
        save,  # editor_menu_file はこのファイルを import するので、使うときに
    )

    ui.confirm_close(state.dirty, message="変更を保存しますか？", save=save)


def redraw(ui):
    state = ui.edit_state
    grid = part(ui, "grid")
    if grid is not None:  # 方眼を置いていない画面もある
        editor_draw.draw(grid, grid.canvas("grid"), state)


def say(ui, text):
    if has(ui, "status"):
        ui.set("status", text)
