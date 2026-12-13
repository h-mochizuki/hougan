"""gridgui.editor のテスト（動作のひな形づくり）。画面が無い環境ではスキップする。"""

import shutil
import tkinter as tk
from pathlib import Path

import pytest

from gridgui import editor, runner

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"


@pytest.fixture
def ed(tmp_path, monkeypatch):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("画面が無いのでスキップ")
    root.withdraw()
    warnings = []
    monkeypatch.setattr(editor.messagebox, "showwarning", lambda t, msg, **k: warnings.append(msg))
    layout = tmp_path / "sample.json"
    shutil.copy(EXAMPLES / "sample.json", layout)
    e = editor.Editor(root, str(layout))
    e.warnings = warnings
    yield e
    root.destroy()


def test_write_handlers_for_selected_widget(ed, tmp_path):
    ed.sel_id = "greet"
    ed.write_handlers()

    path = tmp_path / "sample_handlers.py"
    assert "def on_greet(ui):" in path.read_text(encoding="utf-8")
    assert "on_greet を追加しました" in ed.msg.get()

    ed.write_handlers()  # 2回目は追加しない
    assert path.read_text(encoding="utf-8").count("def on_greet(") == 1
    assert "既にあります" in ed.msg.get()


def test_write_handlers_rejects_widget_without_event(ed, tmp_path):
    ed.sel_id = "result"  # 表示欄
    ed.write_handlers()
    assert ed.warnings and "動作がありません" in ed.warnings[0]
    assert not (tmp_path / "sample_handlers.py").exists()


def test_write_handlers_for_every_widget_then_runner_finds_no_problem(ed, tmp_path):
    ed.write_handlers(every=True)

    layout = str(tmp_path / "sample.json")
    mod = runner.load_handlers(layout, None)
    names = sorted(n for n in vars(mod) if n.startswith("on_"))
    # トップのボタン等に加え、パネルやタブの中の部品の分も作られる
    assert {"on_greet", "on_loud", "on_name", "on_add", "on_items", "on_far", "on_sb1"} <= set(
        names
    )
    assert "on_result" not in names  # 表示欄は対象外
    assert runner.check_handlers(mod, editor.core.load(layout)) == []
