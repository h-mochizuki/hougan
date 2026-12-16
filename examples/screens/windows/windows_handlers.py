"""windows.json 用の動作。on_<部品id>(ui) と書くと、その部品の操作で呼ばれる。
ui.get(id) で値を読み、ui.set(id, 値) で書く。
startup(ui) は画面表示の直後、shutdown(ui) は × で閉じるときに呼ばれる。"""

import json
import time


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
    return ui.confirm("閉じてもよいですか？")


def on_greet(ui):
    name = ui.get("name") or "名無し"
    msg = f"こんにちは、{name}さん"
    if ui.get("loud"):
        msg = msg + "!!!"
    ui.set("result", msg)
    # 押すたびに進捗バーを 10 進め、100 の次は 0 に戻す
    bar = ui.get("bar")
    ui.set("bar", 0 if bar >= 100 else bar + 10)


def on_add(ui):
    text = ui.get("newitem").strip()
    if text:
        ui.set_items("items", ui.items_of("items") + [text])
        ui.set("newitem", "")


def on_items(ui):
    ui.set("memo", "選択: " + ui.get("items"))


def on_far(ui):
    ui.set("result", "右下のボタンが押されました")


def on_sb1(ui):
    # 重い処理の例: 3秒かかる処理を別スレッドで動かす（その間も画面は操作できる）
    name = ui.get("name") or "名無し"  # 画面の値は、スレッドを始める前に読んでおく
    ui.set("result", "処理中…（その間も画面は操作できます）")
    ui.set("bar", 0)
    ui.disable("sb1")  # 終わるまで、このボタンをもう一度押せないようにする

    def work():  # 別スレッドで動く。ここでは ui.get / ui.set を使わない
        for i in range(1, 11):
            if ui.is_closing():  # 画面を閉じ始めたら、区切りのよいところで止める
                return None
            time.sleep(0.3)
            ui.post(lambda u, v: u.set("bar", v * 10), i)  # 進み具合は ui.post で画面側へ
        return f"{name}さんの処理が終わりました"

    ui.run_in_thread(work, done=show_result)


def show_result(ui, message):  # 画面側で呼ばれる
    ui.set("result", message)
    ui.enable("sb1")


def on_sb2(ui):
    # 別の画面をモーダルで開く例: 閉じるまで待ち、結果を受け取る
    result = ui.open_modal("settings.json", data={"name": ui.get("name")})
    if result is None:
        ui.set("result", "名前の設定をキャンセルしました")
        return
    ui.set("name", result["name"])
    ui.set("result", f"名前を「{result['name']}」にしました")


def on_sb3(ui):
    # 別の画面を非モーダルで開く例: 開いたまま、この画面も操作できる。閉じたら done が呼ばれる
    ui.open("about.json", done=about_closed)


def about_closed(ui, result):
    ui.set("result", "「この画面について」を閉じました")


def on_sb4(ui):
    # フォームの値をまとめて保存する例: ui.values() は入力する部品の値を {id: 値} で返す
    path = ui.ask_save_file(filetypes=[("JSON", "*.json")], default_ext=".json")
    if path is None:  # キャンセル
        return
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ui.values(), f, ensure_ascii=False, indent=2)
    ui.alert(f"入力内容を保存しました:\n{path}")


def on_sb5(ui):
    # 保存した値をまとめて戻す例: ui.set_values({id: 値})
    path = ui.ask_open_file(filetypes=[("JSON", "*.json")])
    if path is None:
        return
    with open(path, encoding="utf-8") as f:
        ui.set_values(json.load(f))
    ui.set("result", "入力内容を読み込みました")
