"""props_dialog.json（アプリが足した部品の種類の、設定の項目を書くダイアログ）の動作。
見え方（背景色・文字色など）を書くダイアログにも使う。

開く側が ui.data に渡すもの:
  id: 部品の id、type: 部品の種類、values: 今の値（"props" の辞書）、
  base_dir: レイアウトのフォルダ、
  apply: 関数 apply(値の辞書)。誤りがあればその説明を、無ければ None を返す
  props:（省略可）並べる項目（Prop のリスト）。省略すると、部品の種類の設定の項目
  title:（省略可）ダイアログのタイトル
"""

from hougan.editor.prop_fields import PropFields, props_of


def build_fields(ui, frame):
    d = ui.data
    props = d.get("props") or props_of(d["type"])
    return PropFields(frame, props, d["values"], d.get("base_dir", ""))


def startup(ui):
    ui.set_title(ui.data.get("title") or f"部品の設定（{ui.data['id']}）")


def on_ok(ui):
    values, problems = ui.custom("fields").read()
    problem = problems[0] if problems else ui.data["apply"](values)
    if problem:
        ui.alert(problem, "確認")
        return
    ui.close(True)


def on_cancel(ui):
    ui.close(None)
