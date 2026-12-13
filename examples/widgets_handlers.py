"""widgets.json 用の動作。ラジオ・数値入力・スライダーと、追加のイベント
（on_<id>_change: 文字が変わるたび / on_<id>_double: リストのダブルクリック）の見本。"""

FRUITS = []  # 絞り込む前のリストの項目


def startup(ui):
    FRUITS.extend(ui.items_of("fruits"))
    show_order(ui)


def show_order(ui):
    ui.set("order", f"サイズ {ui.get('size')} を {ui.get('count')} 個（音量 {ui.get('vol')}）")


def on_size(ui):  # ラジオ: 項目が選ばれたとき
    show_order(ui)


def on_count(ui):  # 数値入力: ▲▼ か Enter で値が変わったとき
    show_order(ui)


def on_vol(ui):  # スライダー: 動かしている間ずっと
    show_order(ui)


def on_query_change(ui):  # 入力欄: 文字が変わるたびに（Enter を待たない）
    word = ui.get("query")
    hits = [f for f in FRUITS if word in f]
    ui.set_items("fruits", hits)
    ui.set("result", f"{len(hits)} 件")


def on_fruits(ui):  # リスト: 項目が選ばれたとき
    ui.set("result", f"選択: {ui.get('fruits')}")


def on_fruits_double(ui):  # リスト: ダブルクリックされたとき
    memo = ui.get("memo")
    ui.set("memo", memo + ui.get("fruits") + "\n")


def on_memo_change(ui):  # 複数行入力: 文字が変わるたびに（ui.set で変えたときは呼ばれない）
    ui.set("result", f"メモ: {len(ui.get('memo'))} 文字")
