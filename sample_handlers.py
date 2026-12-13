"""sample.json 用の動作。on_<部品id>(ui) と書くと、その部品の操作で呼ばれる。
  ui.get(id) で値を読み、ui.set(id, 値) で書く。
  startup(ui) は画面表示の直後、shutdown(ui) は × で閉じるときに呼ばれる。"""
from tkinter import messagebox


def startup(ui):
    # 初期データの読み込みなど（ここではリストに項目を足し、案内を表示）
    ui.set_items("items", ui.items_of("items") + ["もも"])
    ui.set("result", "読み込み中…")
    ui.every(100, loading)  # 100ミリ秒ごとに loading(ui) を呼ぶ


def loading(ui):
    # タイマーの例: 進捗バーを進め、100% になったら止める
    ui.set("bar", ui.get("bar") + 5)
    if ui.get("bar") >= 100:
        ui.cancel(loading)
        ui.set("result", "名前を入れて「あいさつ」を押してください")


def shutdown(ui):
    # 保存・後片付けなど。False を返すと閉じるのを取りやめる
    return messagebox.askokcancel("終了", "閉じてもよいですか？")


def on_greet(ui):
    name = ui.get("name") or "名無し"
    msg = f"こんにちは、{name}さん"
    if ui.get("loud"):
        msg = msg + "!!!"
    ui.set("result", msg)
    ui.set("bar", (ui.get("bar") + 10) % 110)


def on_add(ui):
    text = ui.get("newitem").strip()
    if text:
        ui.set_items("items", ui.items_of("items") + [text])
        ui.set("newitem", "")


def on_items(ui):
    ui.set("memo", "選択: " + ui.get("items"))


def on_far(ui):
    ui.set("result", "右下のボタンが押されました")
