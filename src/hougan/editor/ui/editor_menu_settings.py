"""editor.json（hougan で作ったエディタ）の動作のうち、
メニューの「設定」「表示」と、方眼の右クリックメニューの伸びる列・行。

editor_handlers.py が import して、画面の動作にする。編集の状態（EditState）は画面ごとに別なので、
このファイルには持たず、ui.edit_state から受け取る（このファイルは、どの画面からも共有される）。
"""

from hougan import look, menu
from hougan.editor import model
from hougan.editor.ui.editor_common import part, refresh, say

MENU_EXAMPLE = (
    "例:\nファイル\n  開く... = open [Ctrl+O]\n  -\n  終了 = quit [Ctrl+Q]\n"
    "表示\n  [x] 折り返す = wrap"
)
POPUP_EXAMPLE = "例:\nshape_menu\n  塗る = paint\n  手前へ = front\n  -\n  消す = remove"


def _zoom_now(ui):
    """方眼の今の倍率（方眼を置いていなければ 1）"""
    grid = part(ui, "grid")
    return grid.canvas("grid").zoom if grid is not None else 1


def zoom(ui, factor, x=None, y=None):
    """表示の倍率を factor にする（None で自動）"""
    state = ui.edit_state
    state.zoom = factor
    grid = part(ui, "grid")
    if grid is None:
        return
    cv = grid.canvas("grid")
    cv.set_zoom(factor or 1, x, y)
    say(ui, f"表示の倍率: {round(cv.zoom * 100)}%（Ctrl++ / Ctrl+- / Ctrl+0）")


def on_set_title(ui):
    state = ui.edit_state
    title = ui.ask_text("ウィンドウのタイトル:", "画面のタイトル", state.doc["title"])
    if state.set_title(title):
        refresh(ui)


def on_edit_menu(ui):
    """メニューバーを、字下げした文章の形で編集するダイアログを開く"""
    state = ui.edit_state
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
    state = ui.edit_state
    edit_menu_text(ui, "右クリックメニュー", menu.POPUP_HELP, POPUP_EXAMPLE, state.popups_text(),
                   state.apply_popups_text)  # fmt: skip


def on_set_screen_look(ui):
    """画面全体の見え方（背景色・文字色・文字の大きさ・太字）を決める。
    中の部品の最初の見え方になる（部品に書いた見え方が勝つ）"""
    state = ui.edit_state
    said = []

    def try_apply(values):
        problem, message = state.set_screen_look(values)
        if message:
            said.append(message)
        return problem

    data = {
        "id": "画面", "type": "", "values": look.own(state.doc), "apply": try_apply,
        "props": look.props(), "title": "画面の見え方（中の部品の最初の見え方）",
    }  # fmt: skip
    if ui.open_modal("props_dialog.json", data=data):
        refresh(ui)
        if said:
            say(ui, said[-1])


def on_set_confirm_close(ui):
    """閉じるときに出す確認の文を決める（空にすると確認しない）"""
    state = ui.edit_state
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
    state = ui.edit_state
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
    zoom(ui, model.next_zoom(_zoom_now(ui), 1))


def on_zoom_out(ui):
    zoom(ui, model.next_zoom(_zoom_now(ui), -1))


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
    state = ui.edit_state
    say(ui, state.toggle_grow("cols", state.context[0]))
    refresh(ui)


def on_grow_row(ui):
    state = ui.edit_state
    say(ui, state.toggle_grow("rows", state.context[1]))
    refresh(ui)
