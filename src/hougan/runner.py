"""方眼GUI 実行側: レイアウトJSONを読んで、ウィンドウを作る

使い方:  uv run hougan run examples/screens/windows/windows.json
            [--handlers my_handlers.py] [--scale 1.5]

ボタンなどの動作は handlers ファイルに  def on_<部品のid>(ui):  と書く。
使える機能（ui.get / ui.set、startup / shutdown、タイマー、別スレッド、別の画面を開く など）は
docs/handlers.md を参照。

モジュールの分担:
  runner   実行側の入り口（このファイル。コマンド hougan run は cli から呼ぶ）
  embed    既存の tkinter アプリに画面を出す入り口
  screen   画面を1つ開く（レイアウト読み込み・handlers の読み込みと検査・startup）
  ui       handlers 向けの窓口 UI（値の読み書き・画面の開閉・タイマー・別スレッド）。パッケージで、
           役割ごとにファイルを分けてある（分担は ui/__init__.py の冒頭）
  widgets  部品を tkinter のウィジェットとして組み立てる（パッケージ。表・ツリー・画像・
           キャンバスなどはファイルを分けてある。分担は widgets/__init__.py の冒頭）
  errors   エラーの種類と、ダイアログでの知らせ方
"""

from hougan import screen


def run(layout_path, handlers_path=None, *, data=None, scale=None):
    """レイアウトを画面として開き、閉じるまで待つ（hougan run）。
    data は handlers から ui.data で読める。handlers が ui.close(結果) で閉じたら、その結果を返す
    （× で閉じたときは None）。scale は 1 マスの倍率（None なら画面の DPI から自動）。"""
    ui = screen.open_window(layout_path, handlers_path=handlers_path, data=data, scale=scale)
    ui.root.mainloop()
    return ui.result
