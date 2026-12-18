"""tally.json 用の動作（ledger.json の左右のパネルに埋め込まれるパーツ。金額を足して合計を出す）。

同じ tally.json を 2 つ埋め込んでも、handlers はパーツごとに読み込むので、amounts は別々になる。
- 埋め込んだ側のパネルに書いた data（{"title": 見出し}）は、ui.data で読む
- 合計が変わったら ui.emit("changed", 合計) で、埋め込んだ側の on_<パネルのid>_changed に知らせる
- 埋め込んだ側からは ui.part("income").call("reset") のように、reset を呼べる
- on_key_ctrl_d は、カーソルがこのパーツの中にあるときだけ効く
"""

amounts = []  # 足した金額（パーツごとに別）


def startup(ui):
    ui.set("title", (ui.data or {}).get("title", ""))
    show(ui)


def on_add(ui):
    text = ui.get("amount").strip().replace(",", "")
    if not text.isdigit():
        ui.alert("金額は 0 以上の整数（円）で入れてください")
        return
    amounts.append(int(text))
    ui.set("amount", "")
    changed(ui)


def on_amount(ui):  # 入力欄で Enter を押したときも、足す
    on_add(ui)


def on_key_ctrl_d(ui):  # 最後に足した金額を消す
    if amounts:
        amounts.pop()
        changed(ui)


def reset(ui):
    """全部消す（埋め込んだ側から ui.part(...).call("reset") で呼ぶ）"""
    amounts.clear()
    changed(ui)


def show(ui):
    ui.set_items("items", [f"{a:,} 円" for a in amounts])
    ui.set("sum", f"合計 {sum(amounts):,} 円")


def changed(ui):
    show(ui)
    ui.emit("changed", sum(amounts))
