"""UI を分けたファイルどうしで使う、決まりと関数"""

POLL_MS = 50  # 別スレッドからの依頼（ui.post）を確認する間隔(ms)
# 閉じるときに、動いている別スレッドの処理（ui.run_in_thread）が終わるのを待つ長さ(秒)。
# 画面ごとに ui.thread_wait で変えられる
THREAD_WAIT_SECONDS = 10

MENU_TYPES = ("menuitem", "menucheck")  # メニューの項目（hougan.menu が作る）
# ui.bind_key でキーを登録できる部品（カーソルが入る部品）
KEY_TYPES = (
    "button", "entry", "checkbox", "combobox", "listbox", "table", "tree", "text", "radio",
    "spinbox", "scale", "canvas", "custom",
)  # fmt: skip
# ui.values() でまとめて読む部品（人が入力・選択する部品）
INPUT_TYPES = (
    "entry", "text", "checkbox", "combobox", "listbox", "table", "tree", "radio", "spinbox",
    "scale",
)  # fmt: skip


def _descendants(widget):
    """widget の中にある部品すべて（入れ子の中も）"""
    out = []
    for c in widget.winfo_children():
        out += [c, *_descendants(c)]
    return out
