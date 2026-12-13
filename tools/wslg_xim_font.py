#!/usr/bin/env python3
"""WSLg で Tkinter の日本語入力（XIM）を使えるようにする。
Tk は XIM の準備に X11 のコアフォント "-*-*-*-R-Normal--14-130-75-75-*-*" を要求するが、
WSLg の X サーバーには該当フォントが無く、入力準備に失敗する。
そこで内蔵フォントへの別名を X サーバーのフォントパスに追加する
（WSLg 再起動で消えるので毎回実行）。"""

import ctypes as C
import os
import sys

FONT_DIR = os.path.expanduser("~/.local/share/wslg-xim-font")
ALIAS = (
    "-misc-fixed-medium-r-normal--14-130-75-75-c-70-iso8859-1 "
    "-misc-fixed-medium-r-semicondensed--13-120-75-75-c-60-iso8859-1\n"
)

if not os.path.exists(os.path.join(FONT_DIR, "fonts.alias")):
    os.makedirs(FONT_DIR, exist_ok=True)
    with open(os.path.join(FONT_DIR, "fonts.dir"), "w") as f:
        f.write("0\n")
    with open(os.path.join(FONT_DIR, "fonts.alias"), "w") as f:
        f.write(ALIAS)

# WSLg の X サーバーからは、このディストリビューションのファイルが /mnt/wslg/distro 以下に見える
path = ("/mnt/wslg/distro" + FONT_DIR).encode()
X = C.CDLL("libX11.so.6")
X.XOpenDisplay.restype = C.c_void_p
X.XGetFontPath.restype = C.POINTER(C.c_char_p)
d = X.XOpenDisplay(None)
if not d:
    sys.exit(0)  # 画面が無い（WSLg 無効など）
d = C.c_void_p(d)
n = C.c_int()
cur = X.XGetFontPath(d, C.byref(n))
paths = [cur[i] for i in range(n.value)]
if path not in paths:
    paths.append(path)
    X.XSetFontPath(d, (C.c_char_p * len(paths))(*paths), len(paths))
    X.XSync(d, 0)
