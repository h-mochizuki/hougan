"""sample.json 用の動作。on_<部品id>(ui) と書くと、その部品の操作で呼ばれる。
  ui.get(id) で値を読み、ui.set(id, 値) で書く。"""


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
