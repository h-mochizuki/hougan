"""editor.json（hougan で作り直しているエディタの画面）の動作。

いまは画面だけを作った段階で、ほとんどの関数は中身がまだ無い（pass）。
エディタの中身の処理は hougan/editor/model.py にあり、ここから呼んで作っていく。
動かして見る: uv run hougan run src/hougan/editor/ui/editor.json
"""

from hougan import core

EMPTY = core.new_doc()  # 作りかけの間、方眼に出しておく空のレイアウト


def startup(ui):
    draw_grid(ui, EMPTY["panel"], EMPTY["cell"])


def draw_grid(ui, panel, cell):
    """方眼（白地に薄い線）を描く"""
    cv = ui.canvas("grid")
    cv.clear()
    w, h = panel["cols"] * cell, panel["rows"] * cell
    cv.rect(0, 0, w, h, color="#333", fill="white")
    for i in range(1, panel["cols"]):
        cv.line(i * cell, 0, i * cell, h, color="#e2e2e2", width=1)
    for j in range(1, panel["rows"]):
        cv.line(0, j * cell, w, j * cell, color="#e2e2e2", width=1)


def on_go_up(ui):
    # ボタン「↑ 上の階層へ」: 押されたときに呼ばれる
    pass


def on_palette(ui):
    # リスト: 項目が選ばれたときに呼ばれる
    pass


def on_grid(ui):
    # キャンバス: マウスの左ボタンが押されたときに呼ばれる
    cv = ui.canvas("grid")
    x, y = cv.mouse  # 押した位置（px。左上が 0, 0）
    pass


def on_prop_id(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_text(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_tip(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_x(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_y(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_w(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_prop_h(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_btn_apply(ui):
    # ボタン「適用」: 押されたときに呼ばれる
    pass


def on_btn_delete(ui):
    # ボタン「削除」: 押されたときに呼ばれる
    pass


def on_btn_duplicate(ui):
    # ボタン「複製」: 押されたときに呼ばれる
    pass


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
    # 表: 列の幅・寄せ方のセルが書き換えられたときに呼ばれる
    row, col = ui.edited("columns")
    pass


def on_inner_tab(ui):
    # 数値入力: 値が変わったとき（矢印・Enter キー）に呼ばれる
    pass


def on_inner_cols(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_inner_rows(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_btn_apply_inner(ui):
    # ボタン「サイズ適用」: 押されたときに呼ばれる
    pass


def on_btn_enter_inner(ui):
    # ボタン「中を編集」: 押されたときに呼ばれる
    pass


def on_panel_cols(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_panel_rows(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_panel_grow_cols(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_panel_grow_rows(ui):
    # 入力欄: Enter キーが押されたときに呼ばれる
    pass


def on_btn_apply_panel(ui):
    # ボタン「適用」: 押されたときに呼ばれる
    pass


def on_new(ui):
    # メニューの「新規」: 選ばれたときに呼ばれる
    pass


def on_open(ui):
    # メニューの「開く...」: 選ばれたときに呼ばれる（Ctrl+O でも）
    pass


def on_save(ui):
    # メニューの「保存」: 選ばれたときに呼ばれる（Ctrl+S でも）
    pass


def on_save_as(ui):
    # メニューの「名前を付けて保存...」: 選ばれたときに呼ばれる
    pass


def on_run(ui):
    # メニューの「実行」: 選ばれたときに呼ばれる（F5 でも）
    pass


def on_quit(ui):
    # メニューの「終了」: 選ばれたときに呼ばれる
    pass


def on_undo(ui):
    # メニューの「元に戻す」: 選ばれたときに呼ばれる（Ctrl+Z でも）
    pass


def on_redo(ui):
    # メニューの「やり直す」: 選ばれたときに呼ばれる（Ctrl+Y でも）
    pass


def on_cut(ui):
    # メニューの「切り取り」: 選ばれたときに呼ばれる（Ctrl+X でも）
    pass


def on_copy(ui):
    # メニューの「コピー」: 選ばれたときに呼ばれる（Ctrl+C でも）
    pass


def on_paste(ui):
    # メニューの「貼り付け」: 選ばれたときに呼ばれる（Ctrl+V でも）
    pass


def on_duplicate(ui):
    # メニューの「選択中の部品を複製」: 選ばれたときに呼ばれる（Ctrl+D でも）
    pass


def on_delete(ui):
    # メニューの「選択中の部品を削除」: 選ばれたときに呼ばれる（Delete でも）
    pass


def on_select_all(ui):
    # メニューの「すべて選択」: 選ばれたときに呼ばれる（Ctrl+A でも）
    pass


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
    # メニューの「拡大」: 選ばれたときに呼ばれる（Ctrl+Plus でも）
    pass


def on_zoom_out(ui):
    # メニューの「縮小」: 選ばれたときに呼ばれる（Ctrl+Minus でも）
    pass


def on_zoom_auto(ui):
    # メニューの「画面に合わせる（自動）」: 選ばれたときに呼ばれる（Ctrl+0 でも）
    pass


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
