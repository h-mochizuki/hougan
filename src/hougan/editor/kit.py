"""エディタを組み立てるための入口（hougan を使うアプリが、自分のエディタの画面を組むときに使う）。

アプリは、自分の画面に hougan のエディタのパーツ
（"hougan:editor/ui/editor_palette.json" など）を
好きな id で埋め込み、startup で kit.start(ui) を呼ぶ。パーツは、何のパーツか
（ファイルの名前）で見つけるので、置いていないパーツは使わない。
メニューは、アプリの handlers の on_<メニューのid> から、使う動作だけ呼ぶ:

    from hougan.editor import kit

    def startup(ui):
        kit.start(ui, catalog=["label", "report.field"])

    def on_save(ui):
        kit.save(ui)

標準のパーツ（PARTS）: 方眼 grid・部品の一覧 palette・選択中の部品 props（または、id・文字・
位置・大きさだけの basic）・部品の設定の項目をその場に並べる widget_props・表の列 columns・
中身 inner・編集中のパネル panel。画面に直に置く部品 status（下の欄）・crumb（パンくず）・
go_up（上の階層へ）も、置いてあれば使う。
標準のエディタ（hougan edit）も、同じ kit で動いている（editor/ui/editor_handlers.py）。
設計は docs/design-extensions.md の「拡張ポイント 2」。
"""

from hougan.editor.ui import (
    editor_common,
    editor_menu_edit,
    editor_menu_file,
    editor_menu_panel,
    editor_menu_settings,
)
from hougan.editor.ui.editor_props import MOVE_ITEM
from hougan.editor.ui.editor_state import START_MESSAGE, EditState

# 標準のパーツ: 種類 → hougan の中のファイル（"file" にそのまま書ける）
PARTS = {kind: f"hougan:editor/ui/{name}" for kind, name in editor_common.PART_FILES.items()}


def start(ui, state=None, catalog=None, new_doc=None, check=None):
    """画面 ui をエディタにする: 編集の状態を作り（state を渡せばそれを使う）、置いてあるパーツに
    今の状態を出す。catalog: 部品の一覧に出す部品の種類の名前（None なら登録してある全部）。
    new_doc: 新しいレイアウトを作るたび（起動したとき・kit.new）に new_doc(doc) を呼ぶ。
    アプリの最初の値（doc["app"] の紙の大きさなど）を入れる（開いたファイルには呼ばない）。
    check: アプリの確かめ方 check(doc, path) → 問題の文のリスト（path は保存していなければ None）。
    「問題を調べる」と保存のときに、hougan の問題の後ろに並べて知らせる
    （帳票の式の書き間違いなど）。
    編集の状態を返す（ui.edit_state でも取り出せる）"""
    state = state if state is not None else EditState()
    state.catalog = tuple(catalog) if catalog is not None else None
    state.new_doc = new_doc
    state.check = check
    ui.edit_state = state
    state.new()
    palette = editor_common.palette(ui)
    if palette is not None:
        palette.set_items("palette", state.palette_items())
        palette.tree("palette").open_all()
        palette.set("palette", [MOVE_ITEM])
    editor_common.say(ui, START_MESSAGE)
    refresh(ui)
    return state


def go_up(ui):
    """パネル・タブの中を編集しているとき、1 つ上の階層に戻る"""
    state = state_of(ui)
    state.go_up()
    refresh(ui)


def state_of(ui):
    """エディタの画面（またはそこに置いたパーツ）の ui から、編集の状態を取り出す"""
    return editor_common.host(ui).edit_state


def part(ui, kind):
    """エディタの画面 ui に置いた、種類 kind（PARTS のどれか）の標準のパーツの ui。無ければ None"""
    return editor_common.part(ui, kind)


refresh = (
    editor_common.refresh
)  # 方眼・右の欄・タイトルを、今の状態に合わせる（状態を直接変えたあとに）
say = editor_common.say  # 下の欄（id "status"）に文を出す

# ---- メニューから呼ぶ動作（引数はエディタの画面の ui）
# ファイル
new = editor_menu_file.on_new
open = editor_menu_file.on_open  # noqa: A001  メニューの「開く」
load = editor_menu_file.load_path  # load(ui, パス)
save = editor_menu_file.on_save
save_as = editor_menu_file.on_save_as
check_all = editor_menu_file.on_check_all  # 問題を調べる
run = editor_menu_file.on_run  # 動かしてみる
quit = editor_menu_file.on_quit  # noqa: A001
# 編集
undo = editor_menu_edit.on_undo
redo = editor_menu_edit.on_redo
cut = editor_menu_edit.on_cut
copy = editor_menu_edit.on_copy
paste = editor_menu_edit.on_paste
delete = editor_menu_edit.on_delete
duplicate = editor_menu_edit.on_duplicate
select_all = editor_menu_edit.on_select_all
write_handlers = editor_menu_edit.on_write_handlers
write_all_handlers = editor_menu_edit.on_write_all_handlers
# パネル
open_part = editor_menu_panel.on_open_part
split_part = editor_menu_panel.on_split_part
new_part = editor_menu_panel.on_new_part
embed_part = editor_menu_panel.on_embed_part
inline_part = editor_menu_panel.on_inline_part
fit_part = editor_menu_panel.on_fit_part
part_data = editor_menu_panel.on_part_data
# 設定・表示
set_title = editor_menu_settings.on_set_title
set_cell = editor_menu_settings.on_set_cell
set_confirm_close = editor_menu_settings.on_set_confirm_close
set_screen_look = editor_menu_settings.on_set_screen_look  # 画面の見え方
edit_menu = editor_menu_settings.on_edit_menu
edit_popups = editor_menu_settings.on_edit_popups
zoom_in = editor_menu_settings.on_zoom_in
zoom_out = editor_menu_settings.on_zoom_out
zoom_auto = editor_menu_settings.on_zoom_auto
