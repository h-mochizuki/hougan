"""エディタの真ん中の方眼の色などの決まり（描くのは ui/editor_draw.py）"""

from hougan import widget_types

COLORS = widget_types.color_view()  # 部品の種類 → 地の色（宣言の color）
HANDLE = 10  # 右下のリサイズ用つまみ(px、倍率 1 のとき)
GROW_COL_BG = "#dcecff"  # 伸びる列の背景
GROW_ROW_BG = "#dcf5dc"  # 伸びる行の背景
GROW_BOTH_BG = "#cfe6e6"  # 伸びる列と行が重なるところ
LINE = "#e2e2e2"  # 方眼の線
LINE_SHADE = (
    0xE2 / 0xFF
)  # 部品の上の方眼の線は、部品の色をこの割合に暗くする（白地なら LINE と同じ）
TAB_NUMBER = "#6a3d9a"  # Tab キーで移る順番の番号の地の色
SELECTED = "#d22"  # 選択中の部品の枠とつまみ
SHOW_TEXT = (
    widget_types.show_text_view()
)  # 方眼に、種類の名前でなく文字を出す部品（宣言の show_text）
BAND = "#1a5fb4"  # ドラッグで範囲を選ぶときの枠


def shade(color):
    """ "#rrggbb" の色を LINE_SHADE の割合に暗くする（部品の上の方眼の線の色）"""
    r, g, b = (int(color[i : i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(v * LINE_SHADE):02x}" for v in (r, g, b))
