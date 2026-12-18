"""hougan で作り直しているエディタの画面（src/hougan/editor/ui/editor.json）のテスト"""

from pathlib import Path

from hougan import core, menu, screen, widgets
from hougan.ui import UI

LAYOUT = str(
    Path(__file__).resolve().parent.parent / "src" / "hougan" / "editor" / "ui" / "editor.json"
)


def test_layout_and_handlers_have_no_problem():
    doc = core.load(LAYOUT)
    assert core.validate(doc) == []
    assert screen.check_handlers(screen.load_handlers(LAYOUT), doc) == []
    assert screen.check_handlers_file(core.handlers_path(LAYOUT), doc) == []


def test_palette_lists_every_widget_type():
    doc = core.load(LAYOUT)
    palette = next(w for w in core.all_widgets(doc["panel"]) if w["id"] == "palette")
    names = core.split_items(palette["text"])
    assert names[1:] == [core.WIDGET_TYPES[t][0] for t in core.ORDER]  # 先頭は「選択・移動」


def test_startup_draws_an_empty_grid(root):
    doc, h = core.load(LAYOUT), screen.load_handlers(LAYOUT)
    ui = UI(root, layout_path=LAYOUT)
    widgets.build_panel(root, doc["panel"], doc["cell"], ui, h)
    menu.build_menubar(root, doc, ui, h)
    menu.build_popups(root, doc, ui, h)
    h.startup(ui)
    empty = core.new_doc()["panel"]
    lines = [i for i in ui.canvas("grid").items() if ui.canvas("grid").kind(i) == "line"]
    assert len(lines) == (empty["cols"] - 1) + (empty["rows"] - 1)
