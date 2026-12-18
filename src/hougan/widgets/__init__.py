"""レイアウトの部品を tkinter のウィジェットとして組み立てる

- build: レイアウトから部品を組み立てる（build_panel・make_widget）
- scroll: パネル・タブの中身をスクロールする入れ物（ScrollArea）
- table: 表（Table）と、行の並べ替えの順（sort_order）
- tree: ツリー（TreeView）
- image: 画像（ImageView）と、画像の読み込み・拡大縮小
- canvas: キャンバスの描く仕組み（CanvasArea）
- common: 部品どうしで使う、小さな決まりと関数
"""

from hougan.widgets.build import build_panel, make_widget, wrap_to_width
from hougan.widgets.canvas import CanvasArea
from hougan.widgets.common import PAD
from hougan.widgets.image import MAX_ZOOM_PIXELS, ImageView, fit_scale, load_photo, scaled
from hougan.widgets.scroll import ScrollArea
from hougan.widgets.table import Table, sort_order
from hougan.widgets.tree import ICON_GAP, TreeView, tree_items_from_text

__all__ = [
    "ICON_GAP",
    "MAX_ZOOM_PIXELS",
    "PAD",
    "CanvasArea",
    "ImageView",
    "ScrollArea",
    "Table",
    "TreeView",
    "build_panel",
    "fit_scale",
    "load_photo",
    "make_widget",
    "scaled",
    "sort_order",
    "tree_items_from_text",
    "wrap_to_width",
]
