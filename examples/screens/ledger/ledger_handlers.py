"""ledger.json 用の動作（家計簿。収入と支出のパネルに、同じ tally.json をパーツとして埋め込む）。

パーツの合計が変わると、パーツの ui.emit("changed", 合計) で
on_income_changed / on_spending_changed が呼ばれる。
「全部消す」は、ui.part(パネルのid).call("reset") で、パーツの handlers の reset を呼ぶ。
"""

totals = {"income": 0, "spending": 0}


def startup(ui):
    show(ui)


def on_income_changed(ui, total):
    totals["income"] = total
    show(ui)


def on_spending_changed(ui, total):
    totals["spending"] = total
    show(ui)


def on_reset(ui):
    if ui.confirm("収入も支出も、全部消しますか？"):
        for pid in ("income", "spending"):
            ui.part(pid).call("reset")  # パーツが changed を知らせるので、残りも 0 に戻る


def show(ui):
    ui.set("balance", f"{totals['income'] - totals['spending']:,} 円")
