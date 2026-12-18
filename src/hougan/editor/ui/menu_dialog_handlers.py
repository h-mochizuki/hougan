"""menu_dialog.json（メニューバー・右クリックメニューを文章で書くダイアログ）の動作。

開く側が ui.data に渡すもの:
  title: タイトル、help: 書き方の説明、example: 例、text: 初めの文章、
  apply: 関数 apply(文章)。誤りがあればその説明を、無ければ None を返す
OK で apply を呼び、誤りがあれば知らせて開いたままにする。
"""


def startup(ui):
    d = ui.data
    ui.set_title(d["title"])
    ui.set("help", d["help"])
    ui.set("example", d["example"])
    ui.set("body", d["text"])
    ui.focus("body")


def on_ok(ui):
    problem = ui.data["apply"](ui.get("body"))
    if problem:
        ui.alert(problem, ui.data["title"])
        return
    ui.close(True)


def on_cancel(ui):
    ui.close()
