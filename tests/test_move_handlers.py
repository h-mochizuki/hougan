"""パネルを別のファイルに分けるとき、中の部品の動作を移す（hougan.editor.move_handlers）"""

import textwrap

from hougan.editor import move_handlers

SOURCE = textwrap.dedent('''\
    """画面の動作"""

    import json
    import os

    count = 0


    def helper(ui):
        return 1


    # ボタン a を押したとき
    def on_a(ui):
        global count
        count += helper(ui)
        ui.set("b", json.dumps(count))


    def on_b_change(ui):
        pass


    def on_out(ui):
        on_a(ui)


    def build_c(ui, frame):
        return os.getcwd()
    ''')


def test_plan_moves_handlers_of_inner_widgets():
    p = move_handlers.plan(SOURCE, ["a", "b", "c"], ["box", "out", "a", "b", "c"])
    assert p["funcs"] == ["on_a", "on_b_change", "build_c"]
    assert p["moved"].startswith("# ボタン a を押したとき\ndef on_a(ui):")  # 前のコメントも一緒
    assert "def on_a" not in p["kept"] and "def on_out(ui):" in p["kept"]
    assert "\n\n\n\n" not in p["kept"]
    assert p["imports"] == ["import json", "import os"]
    assert p["missing"] == ["count", "helper"]  # 元のファイルにしか無い（移さない）
    assert p["left"] == ["on_a"]  # 残る on_out が、まだ呼んでいる


def test_plan_without_handlers_is_none():
    assert move_handlers.plan(SOURCE, ["zzz"], ["zzz", "a"]) is None


def test_part_source_new_and_existing():
    p = move_handlers.plan(SOURCE, ["c"], ["c"])
    new = move_handlers.part_source(None, p, "p.json", "main_handlers.py")
    assert new == (
        '"""p.json の動作（main_handlers.py から移した）"""\n\nimport os\n\n\n'
        "def build_c(ui, frame):\n    return os.getcwd()\n"
    )
    compile(new, "p_handlers.py", "exec")
    old = '"""既にある"""\n\n\ndef on_x(ui):\n    pass\n'
    added = move_handlers.part_source(old, p, "p.json", "main_handlers.py")
    assert added.startswith(old) and "import os" in added and added.endswith(p["moved"])
    compile(added, "p_handlers.py", "exec")
