"""check_dialog.json（部品の入力チェックを決めるダイアログ）の動作。

開く側が ui.data に渡すもの:
  id: 部品の id、type: 部品の種類、rules: 今の決まり（無ければ None）、
  apply: 関数 apply(欄の値の辞書 か None（外す）)。誤りがあればその説明を、無ければ None を返す
"""

from hougan import checks

FIELDS = ("kind", "min", "max", "min_len", "max_len", "pattern", "name", "message")


def usable(ui):
    return checks.RULES_FOR[ui.data["type"]]


def startup(ui):
    d = ui.data
    ui.set_title(f"入力チェック（{d['id']}）")
    form = checks.rules_to_form(d["rules"])
    ui.set_items("kind", ["", *checks.KINDS.values()])
    ui.set("required", form["required"])
    if "required" not in usable(ui):
        ui.hide("required")
    for key in FIELDS:
        if key in usable(ui):
            ui.set(key, form[key])
        else:  # この部品では使えない決まりは、欄ごと隠す
            ui.hide(["lbl_" + key, key])
    hint = "最小値・最大値は、種類が整数か数のときに使えます。\n" if "min" in usable(ui) else ""
    ui.set("hint", hint + "名前を空にすると、左隣（または上）のラベルの文字を使います。")


def done(ui, form):
    problem = ui.data["apply"](form)
    if problem:
        ui.alert(problem, "入力チェック")
        return
    ui.close(True)


def on_ok(ui):
    done(ui, {key: ui.get(key) for key in ("required", *FIELDS) if key in usable(ui)})


def on_remove(ui):
    done(ui, None)


def on_cancel(ui):
    ui.close()
