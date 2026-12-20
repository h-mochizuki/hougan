"""組み込みの部品の ui.get / ui.set（部品の種類の宣言の get・set から呼ぶ）。

get_<名前>(部品, 変数) が値を返し、set_<名前>(部品, 変数, 値) が値を入れる。
on_<id> を呼ばないようにすることと、入力チェックの見直しは ui.set の側でする。
"""


def get_label(w, var):  # ラベル・ボタン: 見えている文字
    return w.cget("text")


def set_label(w, var, value):
    w.config(text=str(value))


def get_var(w, var):  # 入力欄・表示欄・選択肢・ラジオ: 文字
    return var.get()


def set_var(w, var, value):
    var.set(str(value))


def get_check(w, var):
    return bool(var.get())


def set_check(w, var, value):
    var.set(bool(value))


def _in_range(w, value):
    lo, hi = w.range
    return min(hi, max(lo, round(float(value))))  # 範囲に収める


def get_spinbox(w, var):
    try:
        return int(var.get())
    except ValueError:
        return None  # 空など、数になっていないとき


def set_spinbox(w, var, value):
    var.set(_in_range(w, value))


def get_scale(w, var):
    return var.get()


def set_scale(w, var, value):
    n = _in_range(w, value)
    var.set(n)
    w.last = n


def get_text(w, var):
    return w.get("1.0", "end-1c")


def set_text(w, var, value):
    w.delete("1.0", "end")
    w.insert("1.0", str(value))
    w.edit_modified(False)


def get_listbox(w, var):
    lb = w.listbox
    sel = lb.curselection()
    return lb.get(sel[0]) if sel else ""


def set_listbox(w, var, value):
    lb = w.listbox
    lb.selection_clear(0, "end")
    for i in range(lb.size()):
        if lb.get(i) == str(value):
            lb.selection_set(i)


def get_table(w, var):
    i = w.selected_index()
    return list(w.data[i]) if i is not None else []


def set_table(w, var, value):
    # 行番号なら その行、行（値のリスト）なら同じ値の最初の行を選ぶ。無ければ選択なし
    if isinstance(value, int) and not isinstance(value, bool):
        w.select(value)
    else:
        row = [str(v) for v in value] if isinstance(value, list | tuple) else None
        w.select(w.data.index(row) if row in w.data else None)


def get_tree(w, var):
    return w.selected_text


def set_tree(w, var, value):
    # パス（["果物", "りんご"]）か、文字（上から探して最初の項目）。無ければ選択なし
    w.select(list(value) if isinstance(value, list | tuple) else str(value))


def get_progress(w, var):
    return round(float(w["value"]))  # 0〜100 の整数


def set_progress(w, var, value):
    w["value"] = min(100, max(0, round(float(value))))  # 0〜100 に収める


def get_image(w, var):
    return w.path


def set_image(w, var, value):
    w.load(value, strict=True)
