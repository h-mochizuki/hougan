#!/usr/bin/env python3
"""方眼GUI 実行側: レイアウトJSONを読んで、固定サイズのウィンドウを作る

使い方:  uv run gridgui-run examples/sample.json [--handlers my_handlers.py]

ボタンなどの動作は handlers ファイルに  def on_<部品のid>(ui):  と書く。
使える機能（ui.get / ui.set、startup / shutdown、タイマー、別スレッド、別の画面を開く など）は
docs/handlers.md を参照。

モジュールの分担:
  runner   コマンドの入り口（このファイル）
  screen   画面を1つ開く（レイアウト読み込み・handlers の読み込みと検査・startup）
  ui       handlers 向けの窓口 UI（値の読み書き・画面の開閉・タイマー・別スレッド）
  widgets  部品を tkinter のウィジェットとして組み立てる
  errors   エラーの種類と、ダイアログでの知らせ方
"""

import argparse

from gridgui import screen


def main():
    ap = argparse.ArgumentParser(description="方眼GUI のレイアウトを実行する")
    ap.add_argument("layout", help="レイアウト（JSON）ファイル")
    ap.add_argument("--handlers", help="handlers ファイル（省略時は <レイアウト名>_handlers.py）")
    args = ap.parse_args()

    ui = screen.open_window(args.layout, handlers_path=args.handlers)
    ui.root.mainloop()


if __name__ == "__main__":
    main()
