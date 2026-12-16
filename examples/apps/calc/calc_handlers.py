"""calc.json 用の動作。四則演算の電卓。

- 数字のボタン（n0〜n9）と「.」で数を入れ、+ − × ÷ で計算をつなげ、= で答えを出す
- C で全部消し、← で 1 文字消す
- Ctrl+C で表示している数をコピーし、Ctrl+V でコピーした数を貼り付ける
  （ui.copy_text / ui.paste_text）
- 0.1 + 0.2 が 0.30000000000000004 にならないよう、小数は Decimal で計算する
"""

from decimal import Decimal, DivisionByZero, InvalidOperation

# 電卓の様子
#   shown:   表示している数（文字）
#   stored:  + − × ÷ を押す前の数（Decimal。まだ無ければ None）
#   op:      押した + − × ÷（まだ無ければ None）
#   fresh:   次に数字を押したら、表示を入れ替えるか（+ − × ÷ = を押した直後は True）
state = {"shown": "0", "stored": None, "op": None, "fresh": True}


def startup(ui):
    clear(ui)


def clear(ui):
    state.update(shown="0", stored=None, op=None, fresh=True)
    ui.set("screen", "0")


# --- 数を入れる ------------------------------------------------------------------


def press_digit(ui, digit):
    """数字か "." を 1 つ入れる"""
    shown = "0" if state["fresh"] else state["shown"]
    if digit == "." and "." in shown:
        return  # 小数点は 1 つだけ
    if shown == "0" and digit != ".":
        shown = digit  # 先頭の 0 は置き換える
    else:
        shown += digit
    state.update(shown=shown, fresh=False)
    ui.set("screen", shown)


def on_n0(ui):
    press_digit(ui, "0")


def on_n1(ui):
    press_digit(ui, "1")


def on_n2(ui):
    press_digit(ui, "2")


def on_n3(ui):
    press_digit(ui, "3")


def on_n4(ui):
    press_digit(ui, "4")


def on_n5(ui):
    press_digit(ui, "5")


def on_n6(ui):
    press_digit(ui, "6")


def on_n7(ui):
    press_digit(ui, "7")


def on_n8(ui):
    press_digit(ui, "8")


def on_n9(ui):
    press_digit(ui, "9")


def on_dot(ui):
    press_digit(ui, ".")


def on_back(ui):  # ← : 1 文字消す
    if state["fresh"]:
        return
    shown = state["shown"][:-1] or "0"
    state["shown"] = shown
    ui.set("screen", shown)


def on_clear(ui):  # C : 全部消す
    clear(ui)


# --- 計算する --------------------------------------------------------------------


def press_op(ui, op):
    """+ − × ÷ を押した。前に押した計算があれば、先に計算しておく"""
    if state["op"] and not state["fresh"]:
        if not calculate(ui):
            return
    state.update(stored=Decimal(state["shown"]), op=op, fresh=True)


def on_add(ui):
    press_op(ui, "+")


def on_sub(ui):
    press_op(ui, "−")


def on_mul(ui):
    press_op(ui, "×")


def on_div(ui):
    press_op(ui, "÷")


def on_equals(ui):
    if state["op"]:
        if calculate(ui):
            state.update(stored=None, op=None)


def calculate(ui):
    """stored（op）shown を計算して表示する。計算できたら True"""
    a, b = state["stored"], Decimal(state["shown"])
    try:
        if state["op"] == "+":
            answer = a + b
        elif state["op"] == "−":
            answer = a - b
        elif state["op"] == "×":
            answer = a * b
        else:
            answer = a / b
    except (DivisionByZero, InvalidOperation):
        clear(ui)
        ui.set("screen", "0 では割れません")
        return False
    state.update(shown=to_text(answer), fresh=True)
    ui.set("screen", state["shown"])
    return True


def on_key_ctrl_c(ui):  # Ctrl+C : 表示している数をコピーする
    ui.copy_text(state["shown"])


def on_key_ctrl_v(ui):  # Ctrl+V : コピーしてある数を表示に入れる（数でなければ何もしない）
    text = ui.paste_text().strip().replace(",", "")
    try:
        number = Decimal(text)
    except InvalidOperation:
        return
    if not number.is_finite():  # "Infinity" や "NaN" は数として扱わない
        return
    state.update(shown=to_text(number), fresh=True)
    ui.set("screen", state["shown"])


def to_text(number):
    """Decimal を表示する文字にする（12 桁に丸め、余分な 0 や小数点を付けない）"""
    text = f"{number:.12g}"
    if "e" not in text and "." in text:
        text = text.rstrip("0").rstrip(".")
    return text
