"""settings.json 用の動作（windows.json の「名前の設定」からモーダルで開かれる画面）。
開いた側から渡された値は ui.data、結果は ui.close(結果) で返す。"""


def startup(ui):
    ui.set("name", (ui.data or {}).get("name", ""))


def on_ok(ui):
    if not ui.check():  # 入力チェック（名前は必須・20 文字まで）に合わなければ、知らせて閉じない
        return
    ui.close(ui.values())  # 入力内容 {"name": ...} を結果として返して閉じる


def on_name(ui):  # 入力欄で Enter を押したときも OK と同じ
    on_ok(ui)


def on_cancel(ui):
    ui.close()  # 結果なし（None）で閉じる
