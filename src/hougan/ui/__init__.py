"""handlers から画面を読み書きするための窓口（UI）

UI のメソッドは、役割ごとのファイルに分けてある（UI がそれぞれの Mixin を受け継ぐ）:
  values  部品の値の読み書き・入力チェック・まとめて読み書き
  state   使えなくする・隠す・カーソルを移す、画面のタイトル
  keys    部品ごとのキー（ui.bind_key）と、右クリックメニュー（ui.popup）
  timers  タイマー（ui.every・ui.after）と、別スレッドの処理（ui.run_in_thread）
  parts   埋め込んだパネル（別のファイルのレイアウト）とのやり取り（ui.part・ui.emit・ui.call）
  common  分けたファイルどうしで使う決まりと関数
このファイルには、UI の本体（作るとき・ダイアログ・クリップボード・画面を開く・閉じる）を置く。
"""

import os
import platform
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, simpledialog

from hougan import errors
from hougan.ui.common import INPUT_TYPES, KEY_TYPES, MENU_TYPES, POLL_MS, THREAD_WAIT_SECONDS
from hougan.ui.keys import KeysMixin
from hougan.ui.parts import PartsMixin
from hougan.ui.state import StateMixin
from hougan.ui.timers import TimersMixin
from hougan.ui.values import ValuesMixin

# WSL で、Windows 側の既定のブラウザでページを開くコマンド（上から順に、あるものを使う）
WSL_OPENERS = ("wslview", "explorer.exe")

_waiting = set()  # 閉じる途中で、別スレッドの処理が終わるのを待っている画面の UI

CLOSE_MESSAGE = "閉じてもよろしいですか？"
CLOSE_SAVE_MESSAGE = "保存していない変更があります。保存してから閉じますか？"

__all__ = [
    "CLOSE_MESSAGE",
    "CLOSE_SAVE_MESSAGE",
    "INPUT_TYPES",
    "KEY_TYPES",
    "MENU_TYPES",
    "POLL_MS",
    "THREAD_WAIT_SECONDS",
    "UI",
    "is_wsl",
    "wait_modal",
]


class UI(ValuesMixin, StateMixin, KeysMixin, TimersMixin, PartsMixin):
    """1つの画面（ウィンドウ）に対応する、handlers 向けの窓口。

    root: その画面のウィンドウ（メイン画面は tk.Tk、ui.open で開いた画面は tk.Toplevel。
          hougan.embed で既存のアプリに出した画面は tk.Frame か tk.Toplevel）
    data: ui.open / ui.open_modal で渡された値（メイン画面は runner.run の data。省略すると None）
    """

    def __init__(self, root, *, layout_path=None, data=None, parent=None):
        self.root = root
        self.layout_path = layout_path
        self.data = data
        self.parent = parent  # 開いた側の画面の UI（メイン画面は None）
        self.children = []  # この画面から開いて、まだ開いている画面の UI（埋め込んだパーツも）
        self._parts = {}  # 埋め込んだパーツ: パネルの id -> パーツの UI
        # これから埋め込むパーツ: (パネルの id, 入れる枠, ファイル, パーツに渡す値 data)
        self._parts_pending = []
        self._looks = {}  # id -> (レイアウトの見え方, 今の見え方)（ui.set_color で変える）
        self.part_id = None  # パーツなら、埋め込んだ側のパネルの id（ふつうの画面は None）
        self._handlers = None  # この画面の handlers（モジュール）。screen.open_window で設定する
        self.result = None  # ui.close(結果) で渡された結果
        self.items = {}  # id -> (type, tkウィジェット, 変数 or None)
        self.outer = {}  # id -> 部品のいちばん外側の tkウィジェット（画面に置いているもの）
        self._disabled = set()  # ui.disable で使えなくしている部品の id
        self._builders = []  # 自由枠の (id, build_<id>)。画面の部品がそろってから呼ぶ
        self._menubar = None  # メニューバー（tk.Menu。レイアウトに menu が無ければ None）
        self._menu_keys = {}  # メニューの項目に付けたキー: menu.Key -> 項目の id
        self._popups = {}  # 右クリックメニュー: id -> tk.Menu（レイアウトの popups）
        self._key_handlers = {}  # ショートカットキー: menu.Key -> 押したときの処理
        self._widget_keys = {}  # ui.bind_key で登録したキー: (id, menu.Key) -> 押したときの処理
        self.quiet = False  # ui.set で値を入れている間は True（その間は on_<id> を呼ばない）
        self.timers = {}  # 番号 -> [関数, tkのafter id]
        self._next_tid = 1
        self.shutdown = None  # handlers の shutdown(ui)。screen.open_window で設定する
        # 1 マスの倍率の指定（None は自動。実際にかかった倍率ではない）。開く画面に引き継ぐ
        self._scale = None
        # 実際にかかった倍率（画面の 1 マスの px ÷ レイアウトの 1 マスの px）。
        # キャンバスに、レイアウトと同じ大きさで描くとき（cv.set_zoom(ui.scale)）に使う
        self.scale = 1.0
        self._on_close = None  # 閉じたあとに呼ぶ関数（ui.open の done 用）
        # 閉じるときの確認: (文, 保存する関数 or None)。None なら確認しない
        self._close_confirm = None
        self._close_fns = []  # ui.on_close で登録した、閉じたときに呼ぶ関数
        self._checks = {}  # 入力チェック: id -> 決まり（hougan.checks）
        self._check_names = {}  # 入力チェックのエラーの文に使う、部品の名前
        self._check_touched = set()  # 一度確かめた部品（直すとその場で赤い枠を外す）
        self._check_bound = set()  # 入力チェックのためにイベントを結び付けた部品
        self._tips = {}  # ツールチップ: id -> hougan.tips.Tip
        self._threads = set()  # ui.run_in_thread で動かしていて、まだ終わっていないスレッド
        self._stop = threading.Event()  # 閉じる合図（別スレッドから ui.is_closing() で見る）
        self._finish = None  # 別スレッドの終わりを待ったあとにする、閉じる処理の残り
        self.thread_wait = THREAD_WAIT_SECONDS
        self._app = root._root()  # アプリの tk.Tk（この画面が消えたあとも、待つのに使う）
        self._closed = False
        self._closing = False
        self._posted = queue.Queue()  # 別スレッドからの依頼: (関数, 引数)
        self._thread = threading.current_thread()  # 画面を作ったスレッド（ui.notify が見る）
        self._poll_id = None
        self._poll()
        root.bind("<Destroy>", self._destroyed, add="+")

    # --- ダイアログ -----------------------------------------------------------
    # どれもこの画面を親にして開き、閉じるまで待つ。
    def alert(self, message, title="お知らせ"):
        """メッセージを表示する"""
        messagebox.showinfo(title, message, parent=self.root)

    def confirm(self, message, title="確認"):
        """「はい／いいえ」で聞く。はいなら True"""
        return bool(messagebox.askyesno(title, message, parent=self.root))

    def ask_yes_no_cancel(self, message, title="確認"):
        """「はい／いいえ／キャンセル」で聞く。
        はいなら True、いいえなら False、キャンセル（× で閉じた）なら None"""
        return messagebox.askyesnocancel(title, message, parent=self.root)

    def ask_text(self, message, title="入力", initial=""):
        """文字を入力してもらう。キャンセルなら None"""
        return simpledialog.askstring(title, message, initialvalue=initial, parent=self.root)

    def ask_int(self, message, title="入力", initial=None, min=None, max=None):  # noqa: A002
        """整数を入力してもらう。整数でないときや、min〜max に入らないときは、知らせて聞き直す。
        キャンセルなら None"""
        text = "" if initial is None else str(initial)
        while True:
            text = self.ask_text(message, title, text)
            if text is None:
                return None
            try:
                n = int(text.strip())
            except ValueError:
                n = None
            if n is not None and (min is None or n >= min) and (max is None or n <= max):
                return n
            if min is not None and max is not None:
                need = f"{min}〜{max} の整数"
            elif min is not None:
                need = f"{min} 以上の整数"
            elif max is not None:
                need = f"{max} 以下の整数"
            else:
                need = "整数"
            self.alert(f"{need}を入力してください", title)

    def ask_open_file(self, title="開く", filetypes=None):
        """開くファイルを選んでもらう。キャンセルなら None。
        filetypes は [("テキスト", "*.txt"), ...] の形"""
        path = filedialog.askopenfilename(
            title=title, filetypes=filetypes or [("すべて", "*")], parent=self.root
        )
        return path or None

    def ask_save_file(self, title="保存", filetypes=None, default_ext=""):
        """保存先を選んでもらう。キャンセルなら None。
        default_ext（例: ".json"）は、拡張子を付けずに入力されたときに足す"""
        path = filedialog.asksaveasfilename(
            title=title,
            filetypes=filetypes or [("すべて", "*")],
            defaultextension=default_ext,
            parent=self.root,
        )
        return path or None

    def open_url(self, url):
        """url のページを、既定のブラウザで開く（開けたら True）。
        WSL では Windows 側のブラウザで開く（Linux 側の仕組みでは開けないことが多いため）"""
        url = str(url)
        if is_wsl():
            for command in WSL_OPENERS:
                path = shutil.which(command)
                if path is None:
                    continue
                try:
                    subprocess.Popen(
                        [path, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                except OSError:
                    continue
                return True
        return webbrowser.open(url)

    # --- クリップボード ----------------------------------------------------------
    def copy_text(self, text):
        """文字 text をクリップボードにコピーする（ほかのアプリに貼り付けられる）。
        Linux では、アプリを閉じるとコピーした文字が消えることがある（クリップボードを
        預かるアプリが無いとき）"""
        self.root.clipboard_clear()
        self.root.clipboard_append(str(text))

    def paste_text(self):
        """クリップボードの文字を返す。空のときや、文字でないもの（画像など）のときは """ ""
        try:
            return self.root.clipboard_get()
        except tk.TclError:
            return ""

    # --- 画面を開く・閉じる -------------------------------------------------
    def open(self, layout, data=None, done=None):
        """別の画面を開く（非モーダル: 開いたまま、この画面も操作できる）。
        閉じたら done(ui, 結果) を呼ぶ。開いた画面の UI を返す。"""
        child = self._open_child(layout, data)
        if done:
            child._on_close = lambda result: self._call(done, result)
        return child

    def open_modal(self, layout, data=None):
        """別の画面を開き、閉じるまで待つ（モーダル: その間この画面は操作できない）。
        開いた画面が ui.close(結果) で渡した結果を返す（× で閉じたときは None）。"""
        child = self._open_child(layout, data)
        wait_modal(self.root, child)
        return child.result

    def _open_child(self, layout, data):
        from hougan import screen  # screen が UI を使うので、ここで読み込む

        path = layout
        if not os.path.isabs(path) and self.layout_path:
            # 開いた側のレイアウトと同じフォルダを起点にする
            path = os.path.join(os.path.dirname(self.layout_path), path)
        return screen.open_window(path, parent=self, data=data)

    def confirm_close(self, on=True, message=None, save=None):
        """閉じるときに確認する（on=False なら確認しない）。何度でも切り替えられる。
        save（関数 save(ui)）を渡すと「はい（保存して閉じる）／いいえ（保存せずに閉じる）／
        キャンセル」で聞く。save が False を返したら（保存をやめた・失敗した）閉じない。
        message を省略すると、save の有無に合った文にする"""
        if not on:
            self._close_confirm = None
            return
        if save is not None and not callable(save):
            raise TypeError("ui.confirm_close の save には、関数 save(ui) を渡してください")
        if message is None:
            message = CLOSE_SAVE_MESSAGE if save else CLOSE_MESSAGE
        self._close_confirm = (str(message), save)

    def is_confirm_close_on(self):
        """閉じるときに確認するなら True"""
        return self._close_confirm is not None

    def _ask_parts_close(self):
        """このパーツ（と、その中のパーツ）の閉じるときの確認を聞く。やめたら False"""
        inner = [c for c in self.children if c.part_id is not None]
        return all(p._ask_parts_close() for p in inner) and self._ask_close()

    def _ask_close(self):
        """閉じるときの確認。閉じてよければ True"""
        if self._close_confirm is None:
            return True
        message, save = self._close_confirm
        if save is None:
            return self.confirm(message, "閉じる")
        answer = self.ask_yes_no_cancel(message, "閉じる")
        if answer is None:
            return False
        if answer:
            try:
                return save(self) is not False
            except Exception as e:
                errors.report_error(self.root, errors.name_of(save), e)
                return False  # 保存できていないので閉じない
        return True

    def close(self, result=None, confirm=True):
        """画面を閉じる。この画面から開いた画面も先に閉じる。
        ui.confirm_close で確認を入れていれば先に聞き（confirm=False なら聞かない）、
        やめたら閉じずに False を返す。shutdown(ui) が False を返したときも
        （開いた画面のものも含む）閉じずに False を返す。
        result は ui.open_modal の戻り値 / ui.open の done に渡る
        （メイン画面なら runner.run の戻り値）。"""
        if self._closed:
            return True
        if self.part_id is not None and self.parent and not self.parent._closing:
            return self.parent.close(result, confirm)  # パーツは、埋め込んだ側の画面ごと閉じる
        self._closing = True
        try:
            parts = [c for c in self.children if c.part_id is not None]
            for child in [c for c in self.children if c.part_id is None]:
                if not child.close(confirm=confirm):
                    return False
            # 埋め込んだパーツは、画面と一緒に閉じる。確認はパーツのものから聞く
            # （やめたら何も閉じない）
            if confirm and not all(p._ask_parts_close() for p in parts):
                return False
            if confirm and not self._ask_close():
                return False
            for p in parts:
                if not p.close(confirm=False):
                    return False
            if self.shutdown:
                try:
                    if self.shutdown(self) is False:
                        return False
                except Exception as e:
                    # shutdown が壊れていても閉じられるよう、知らせたうえで閉じる
                    errors.report_error(self.root, "shutdown", e)
        finally:
            self._closing = False
        self._closed = True
        self.result = result
        # 開いた側の画面が閉じる途中なら、done は呼ばない
        notify = self._on_close is not None and not (self.parent and self.parent._closing)
        self._stop.set()  # 別スレッドの処理に、閉じる合図を出す
        self.cancel_all()
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
        if self.parent and self in self.parent.children:
            self.parent.children.remove(self)

        def finish():
            self._run_close_fns()
            self.root.destroy()
            if notify:
                self._on_close(result)

        self._after_threads(finish)
        return True

    # --- 閉じたときの後片付け ---------------------------------------------------
    def on_close(self, fn):
        """画面を閉じたときに fn(ui) を呼ぶよう登録する（ロックの解除・接続を閉じる など）。
        ui.close でも、ウィンドウを直接消されたときも、閉じたときに 1 回だけ呼ぶ。
        別スレッドの処理（ui.run_in_thread）が動いていれば、終わるのを待ってから呼ぶ。
        登録と逆の順に呼ぶ。fn を返す（@ui.on_close のようにも書ける）"""
        if not callable(fn):
            raise TypeError("ui.on_close には、関数 fn(ui) を渡してください")
        self._close_fns.append(fn)
        return fn

    def remove_on_close(self, fn):
        """ui.on_close の登録を外す（同じ関数を何度も登録していれば、最後の 1 つ）。
        外せたら True、登録が無ければ False"""
        for i in range(len(self._close_fns) - 1, -1, -1):
            if self._close_fns[i] == fn:
                del self._close_fns[i]
                return True
        return False

    def is_closing(self):
        """画面を閉じ始めていれば True。別スレッドの処理（ui.run_in_thread の work）からも呼べる。
        True になったら、区切りのよいところで処理を終える"""
        return self._stop.is_set()

    def _run_close_fns(self):
        fns, self._close_fns = self._close_fns, []
        for fn in reversed(fns):
            try:
                fn(self)
            except Exception as e:  # 1 つが失敗しても、残りの後片付けはする
                errors.report_error(self.root, errors.name_of(fn), e)

    def _busy(self):
        """待つものがあるか: この画面の別スレッドの処理と、
        メイン画面なら、同じアプリで閉じる途中の画面（アプリごと終わる前に待つ）"""
        if any(t.is_alive() for t in self._threads):
            return True
        if self.root is self._app:
            return any(w is not self and w._app is self._app for w in _waiting)
        return False

    def _after_threads(self, finish):
        """別スレッドの処理が終わってから finish() を呼ぶ。待つあいだは画面を隠し、
        アプリの tk.Tk のタイマーで様子を見る（画面は固まらない）。
        thread_wait 秒たっても終わらなければ、知らせてから finish() を呼ぶ"""
        if not self._busy():
            finish()
            return
        self._hide()
        self._finish = finish
        _waiting.add(self)
        deadline = time.monotonic() + self.thread_wait

        def step():
            if self._finish is None:
                return  # メイン画面が先に終わらせた
            if self._busy() and time.monotonic() < deadline:
                self._app.after(POLL_MS, step)
                return
            self._done_waiting()

        step()

    def _done_waiting(self):
        """待つのをやめて、閉じる処理の残りをする"""
        if self._finish is None:
            return
        finish, self._finish = self._finish, None
        _waiting.discard(self)
        if any(t.is_alive() for t in self._threads):
            print(
                f"警告: {self.thread_wait} 秒待っても別スレッドの処理が終わらないので、"
                "終わる前に閉じます",
                file=sys.stderr,
            )
        if self.root is self._app:  # アプリごと終わるので、待っているほかの画面も先に閉じる
            for other in [w for w in _waiting if w._app is self._app]:
                other._done_waiting()
        finish()

    def _hide(self):
        """閉じる途中の画面を見えなくする（別スレッドの処理の終わりを待つあいだ）"""
        try:
            self.root.grab_release()  # ui.open_modal の画面なら、元の画面を使えるように
            if isinstance(self.root, tk.Tk | tk.Toplevel):
                self.root.withdraw()
        except tk.TclError:
            pass

    def _destroyed(self, event):
        """ui.close を通らずにウィンドウが消えたとき（埋め込んだ先のアプリが destroy した など）の
        後片付け。shutdown はもう呼べない（部品が消えている）ので、タイマーと
        別スレッドからの依頼の確認を止めるだけ"""
        if str(event.widget) != str(self.root):
            return  # 中の部品が消えた
        self._release()
        if self._closed:
            return  # ui.close で閉じた（後片付けは済んでいる）
        self._closed = True
        self._stop.set()
        self.cancel_all()
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
        if self.parent and self in self.parent.children:
            self.parent.children.remove(self)
        # 画面はもう無いので、別スレッドの処理の終わりはここで待つ
        # （アプリごと終わる途中かもしれず、タイマーでは待てない）
        for t in list(self._threads):
            t.join(self.thread_wait)
        self._run_close_fns()

    def _release(self):
        """画面が消えたら、変数の監視（on_<id>_change 用）を外し、部品への参照を手放す。
        監視のコールバックは Tcl 側に残って、この UI と画面の部品すべてを参照し続けるので、
        外さないと、既存のアプリに出した画面を閉じてもメモリが解放されない"""
        for _, _, var in self.items.values():
            # 自由枠の build_<id> の戻り値や、キャンバスの窓口は Tk の変数ではない
            if not isinstance(var, tk.Variable):
                continue
            for mode, cbname in var.trace_info():
                try:
                    var.trace_remove(mode, cbname)
                except tk.TclError:
                    pass  # アプリごと終わっている
        self.items.clear()

    def _call(self, fn, *args):
        """画面側で fn(ui, *args) を呼ぶ。エラーはダイアログで知らせる"""
        try:
            fn(self, *args)
        except Exception as e:
            errors.report_error(self.root, errors.name_of(fn), e)


def wait_modal(owner, child):
    """child の画面を owner（ウィジェット）のウィンドウの手前に出し、閉じるまで待つ。
    その間、ほかの画面は操作できない。"""
    if child._closed:  # startup の中で閉じられることもある
        return
    child.root.transient(owner.winfo_toplevel())
    try:
        child.root.wait_visibility()
        child.root.grab_set()  # ほかの画面の操作を止める
    except tk.TclError:
        pass
    # 表示を待つ間（macOS は時間がかかる）に、タイマーなどで閉じられていることもある
    if child._closed or not child.root.winfo_exists():
        return
    owner.wait_window(child.root)


def is_wsl():
    """WSL（Windows の上の Linux）で動いているか"""
    return sys.platform.startswith("linux") and (
        "WSL_DISTRO_NAME" in os.environ or "microsoft" in platform.release().lower()
    )
