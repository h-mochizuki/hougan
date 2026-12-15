"""既存の tkinter アプリに、方眼GUI の画面を出す

    from hougan import embed

    ui = embed.frame(master, "screens/search.json")      # master の中に埋め込む（tk.Frame）
    ui.root.pack()                                        # 置き方は呼んだ側が決める

    embed.window(master, "screens/log.json")             # 別ウィンドウで開く（モーダルでない）
    result = embed.modal(master, "screens/edit.json", data={"id": 3})   # 閉じるまで待つ

画面は、hougan run と同じくレイアウトと handlers（on_<id> / startup / shutdown）で動く。
data は handlers から ui.data で読め、handlers の ui.close(結果) の結果は
done(結果) / modal の戻り値で受け取れる。レイアウトの相対パスは、今のフォルダが起点。

scale は 1 マスの倍率（None なら HOUGAN_SCALE か画面の DPI から自動。1 なら設計どおり）。
埋め込んだ画面を片付けるときは ui.close() を呼ぶ（shutdown を通り、False なら閉じない）。
master ごと destroy してもよいが、そのときは shutdown も done も呼ばれない。
"""

from hougan import screen
from hougan.ui import wait_modal


def frame(master, layout, *, handlers_path=None, data=None, done=None, scale=None):
    """master（既存アプリのウィジェット）の中に、画面を tk.Frame として作り、その UI を返す。
    Frame（ui.root）は置いていないので、ui.root.pack() などで置く。
    ui.close(結果) で閉じたら、done(結果) を呼ぶ。"""
    return _open(master, layout, handlers_path, data, done, scale, frame=True)


def window(master, layout, *, handlers_path=None, data=None, done=None, scale=None):
    """master（既存アプリのウィジェット）を親にして、画面を別ウィンドウ（tk.Toplevel）で開き、
    その UI を返す。開いたまま、アプリ側も操作できる。
    閉じたら done(結果) を呼ぶ（× のときは None）。"""
    return _open(master, layout, handlers_path, data, done, scale, frame=False)


def modal(master, layout, *, handlers_path=None, data=None, scale=None):
    """master（既存アプリのウィジェット）を親にして、画面を別ウィンドウで開き、閉じるまで待つ。
    その間アプリ側は操作できない。ui.close(結果) の結果を返す（× で閉じたときは None）。"""
    ui = _open(master, layout, handlers_path, data, None, scale, frame=False)
    wait_modal(master, ui)
    return ui.result


def _open(master, layout, handlers_path, data, done, scale, *, frame):
    ui = screen.open_window(
        layout, handlers_path=handlers_path, data=data, master=master, frame=frame, scale=scale
    )
    if done:
        ui._on_close = done
    return ui
