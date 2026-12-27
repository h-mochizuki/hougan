"""hougan で作り直しているエディタの、編集の状態（tkinter を使わない）。

いま開いているレイアウト・編集中の階層・選んでいる部品・置く部品を持つ。
決まりごとの多くは hougan/editor/model.py にあり、ここから呼ぶ。

メソッドは役割ごとのファイルに分けてあり、EditState がそれぞれの Mixin を受け継ぐ:
  editor_mouse      マウスで置く・動かす・大きさを変える・範囲で選ぶ・消す
  editor_clipboard  複製・コピー・貼り付け
  editor_arrange    伸びる列・行、整列、Tab キーで移る順番
  editor_settings   画面の設定・メニュー・入力チェック・動作の雛形
  editor_props      置く部品の一覧と、右の欄（値を出す・「適用」）
  editor_parts      パネルに別のファイルを埋め込む（分ける・埋め込む・取り込む）
このファイルには、ファイル・元に戻す・階層・選択を置く。
"""

import os

from hougan import core, screen
from hougan.editor import model

# 編集の状態のメソッドは、役割ごとのファイルに分けてある（EditState がそれぞれを受け継ぐ）
from hougan.editor.ui.editor_arrange import ArrangeMixin
from hougan.editor.ui.editor_clipboard import ClipboardMixin
from hougan.editor.ui.editor_mouse import MouseMixin
from hougan.editor.ui.editor_parts import PartFilesMixin
from hougan.editor.ui.editor_props import PropsMixin
from hougan.editor.ui.editor_settings import SettingsMixin

START_MESSAGE = "部品を選んで方眼をクリック／ドラッグ"


class EditState(
    MouseMixin, ClipboardMixin, ArrangeMixin, SettingsMixin, PropsMixin, PartFilesMixin
):
    def __init__(self):
        self.catalog = None  # 部品の一覧に出す種類の名前（None なら全部。kit.start で決める）
        self.new_doc = (
            None  # 新しいレイアウトに最初の値を入れる関数 new_doc(doc)（kit.start で決める）
        )
        self.check = None  # アプリの確かめ方 check(doc, path) → 問題のリスト（kit.start で決める）
        self.doc = core.new_doc()
        self.path = None
        self.dirty = False
        self.stack = []  # 編集中の階層 [(部品id, タブ番号0始まり), ...]
        self.crumbs = ["画面"]
        self.selection = []  # 選択中の部品の id（いま編集中のパネルの中。選んだ順）
        self.tool = None  # None=選択・移動 / それ以外は置く部品の type
        self.tab = 0  # 右の欄のタブ番号（0 始まり）
        self.zoom = None  # 表示の倍率。None なら自動（1 倍）
        # ドラッグ中の操作（None・{"mode": "new" / "move" / "resize" / "group" / "band", ...}）
        self.drag = None
        self.ghosts = []  # ドラッグ中の枠 [(x, y, w, h, 置けるか), ...]
        self.history = model.History()  # 元に戻す・やり直す
        self.show_tab = False  # 部品に Tab キーで移る順番を出すか
        self.context = None  # 右クリックしたマス (列, 行)
        self.warned = []  # 知らせた問題（保存のとき、これ以外が無ければダイアログを出し直さない）

    # ---- ファイル
    def new(self):
        """新しいレイアウトにする（アプリの new_doc があれば、最初の値を入れる）"""
        self._reset()
        if self.new_doc is not None:
            self.new_doc(self.doc)

    def _reset(self):
        # 部品の組・new_doc・check は、アプリが決めたもの（新しくしても、開き直しても残す）
        catalog, new_doc, check = self.catalog, self.new_doc, self.check
        self.__init__()
        self.catalog, self.new_doc, self.check = catalog, new_doc, check

    def load(self, path):
        """path のレイアウトを読む。読めなければ例外のまま。読めたら問題のリストを返す"""
        doc = core.load(path)
        self._reset()
        self.doc, self.path = doc, path
        self.warned = core.validate(doc, path)
        return self.warned

    def save(self, path=None):
        """path（省略すると今のファイル）に保存する。
        (問題のリスト, まだ知らせていない問題があるか) を返す（問題があっても保存はする）"""
        if path:
            self.path = path
        core.save(self.path, self.doc)
        self.dirty = False
        problems = self.problems()
        new = any(x not in self.warned for x in problems)
        self.warned = problems
        return problems, new

    def problems(self):
        """レイアウトの問題と、handlers の書き間違い。埋め込んだファイル（パーツ）と
        その handlers も、中の中までたどって調べる（handlers は保存してあるファイルを読む）。
        アプリの確かめ方 check があれば、その問題を後ろに足す"""
        if not self.path:
            found = core.validate(self.doc)
        else:
            found = screen.layout_problems(self.path, self.doc)
        return found + self.app_problems()

    def app_problems(self):
        """アプリの確かめ方 check(doc, path) の問題のリスト（check が無ければ空）。
        check が例外を出したら、それも問題として知らせる（エディタは止めない）"""
        if self.check is None:
            return []
        try:
            return [str(x) for x in self.check(self.doc, self.path)]
        except Exception as e:  # アプリの確かめ方の誤りで、保存や「問題を調べる」を止めない
            return [f"アプリの確かめ方でエラーが起きました: {type(e).__name__}: {e}"]

    # ---- 元に戻す・やり直す
    def undo(self):
        """1 つ前に戻す。戻せなければ False"""
        return self._restore(self.history.undo(self.doc))

    def redo(self):
        """戻したのをやり直す。やり直せなければ False"""
        return self._restore(self.history.redo(self.doc))

    def _restore(self, doc):
        if doc is None:
            return False
        self.doc, self.dirty = doc, True
        ids = {wd["id"] for wd in self.panel()["widgets"]}
        self.selection = [wid for wid in self.selection if wid in ids]  # 消えた部品は外す
        return True

    def title(self):
        name = os.path.basename(self.path) if self.path else "（未保存）"
        return f"方眼GUIエディタ - {name}{' *' if self.dirty else ''}"

    # ---- 階層
    def panel(self):
        """いま編集中のパネル（消えた階層はここで取り除く）"""
        p, self.stack, self.crumbs = model.resolve(self.doc, self.stack)
        return p

    def enter(self, wid=None):
        """パネル・タブ wid（省略すると選んでいる部品）の中に入る。入れなければ、その理由"""
        wd = model.find(self.panel(), wid) if wid else self.widget()
        if not wd or not core.has_inner(wd):
            return "パネルかタブを選んでください"
        subs = core.child_panels(wd)
        self.stack.append((wd["id"], min(self.tab, len(subs) - 1)))
        self.selection = []
        return None

    def go_up(self):
        """1 つ上の階層に戻り、いままで中にいた部品を選ぶ"""
        if self.stack:
            wid, idx = self.stack.pop()
            self.selection, self.tab = [wid], idx

    # ---- 選択
    def widget(self):
        """1 つだけ選んでいるときの、その部品（それ以外は None）"""
        if len(self.selection) != 1:
            return None
        return model.find(self.panel(), self.selection[0])

    def selected(self):
        """選択中の部品（いま編集中のパネルに無いものは除く。置いた順）"""
        return [wd for wd in self.panel()["widgets"] if wd["id"] in self.selection]

    def click(self, cx, cy, add=False):
        """マス (cx, cy) をクリックした。add（Shift・Ctrl）なら選択に足す・外す"""
        wd = model.hit(self.panel(), cx, cy)
        if wd is None:
            if not add:
                self.selection = []
        elif add:
            if wd["id"] in self.selection:
                self.selection.remove(wd["id"])
            else:
                self.selection.append(wd["id"])
        elif wd["id"] not in self.selection:
            self.selection = [wd["id"]]
        if len(self.selection) == 1:
            self.tab = 0
        return wd

    def select_all(self):
        self.selection = [wd["id"] for wd in self.panel()["widgets"]]

    def selection_message(self):
        """2 つ以上選んでいるとき、できることの案内（それ以外は None）"""
        n = len(self.selected())
        if n > 1:
            return (
                f"{n} 個を選択中（ドラッグ・矢印キーでまとめて移動、Delete で削除、"
                "Ctrl+C / Ctrl+X でコピー・切り取り）"
            )
        return None

    # ---- マウスで置く・動かす・大きさを変える・範囲で選ぶ
    def will_change(self, before=None):
        """レイアウトを変える直前に呼ぶ（元に戻すための記録を取る。やり直しの記録は消える）。
        before: 変える前の状態（json.dumps した doc。省略すると今の状態）"""
        self.history.push(before if before is not None else self.doc)
        self.dirty = True
