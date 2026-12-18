"""hougan で作り直しているエディタの、編集の状態（tkinter を使わない）。

いま開いているレイアウト・編集中の階層・選んでいる部品・置く部品を持つ。
決まりごとの多くは hougan/editor/model.py にあり、ここから呼ぶ。
"""

import json
import os

from hougan import checks, core, menu, screen, tips
from hougan.editor import model
from hougan.ui import CLOSE_MESSAGE

ALIGN_NAMES = {"left": "左", "center": "中央", "right": "右"}  # 寄せ方の、欄に出す文字
START_MESSAGE = "部品を選んで方眼をクリック／ドラッグ"
MOVE_MESSAGE = "部品をドラッグで移動、右下の赤い■で大きさ変更（Shift+クリックで複数選択）"


class EditState:
    def __init__(self):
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
        self.__init__()

    def load(self, path):
        """path のレイアウトを読む。読めなければ例外のまま。読めたら問題のリストを返す"""
        doc = core.load(path)
        self.new()
        self.doc, self.path = doc, path
        self.warned = core.validate(doc)
        return self.warned

    def save(self, path=None):
        """path（省略すると今のファイル）に保存する。
        (問題のリスト, まだ知らせていない問題があるか) を返す（問題があっても保存はする）"""
        if path:
            self.path = path
        core.save(self.path, self.doc)
        self.dirty = False
        problems = core.validate(self.doc) + screen.check_handlers_file(
            core.handlers_path(self.path), self.doc
        )
        new = any(x not in self.warned for x in problems)
        self.warned = problems
        return problems, new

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
        if not wd or wd["type"] not in ("panel", "tabs"):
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

    def press(self, cx, cy, on_handle=False, add=False):
        """方眼のマス (cx, cy) で左ボタンを押した。
        on_handle: 1 つだけ選んでいる部品の右下のつまみの上か。add: Shift・Ctrl を押しながら"""
        p = self.panel()
        self.ghosts = []
        self.drag = None
        if self.tool:
            if 0 <= cx < p["cols"] and 0 <= cy < p["rows"]:
                self.drag = {"mode": "new", "x0": cx, "y0": cy}
                self._ghost(cx, cy)
            return
        if on_handle and not add and self.widget():
            self.drag = {"mode": "resize", "id": self.selection[0]}
            return
        wd = model.hit(p, cx, cy)
        if wd is None:  # 空いた所: ドラッグで範囲を選ぶ（add なら今の選択に足す）
            base = list(self.selection) if add else []
            self.drag = {"mode": "band", "x0": cx, "y0": cy, "base": base, "band": None}
            self.selection = list(base)
        elif add:
            self.click(cx, cy, add=True)
        elif wd["id"] in self.selection and len(self.selection) > 1:
            self.drag = {"mode": "group", "x0": cx, "y0": cy, "delta": (0, 0), "ok": True}
        else:
            self.selection, self.tab = [wd["id"]], 0
            self.drag = {"mode": "move", "id": wd["id"], "ox": cx - wd["x"], "oy": cy - wd["y"]}

    def _ghost(self, cx, cy):
        g = model.ghost(self.panel(), self.drag, cx, cy, self.tool)
        self.ghosts = [g] if g else []

    def motion(self, cx, cy):
        """押したままマスの (cx, cy) に動かした"""
        d = self.drag
        if not d:
            return
        if d["mode"] == "band":
            d["band"] = (d["x0"], d["y0"], cx, cy)
            inside = model.in_band(self.panel(), *d["band"])
            self.selection = d["base"] + [i for i in inside if i not in d["base"]]
        elif d["mode"] == "group":
            rects, d["delta"], d["ok"] = model.move_group(
                self.panel(), self.selection, cx - d["x0"], cy - d["y0"]
            )
            self.ghosts = [(*r, d["ok"]) for r in rects]
        else:
            self._ghost(cx, cy)

    def band(self):
        """ドラッグで選んでいる範囲（マス (x0, y0, x1, y1)）。選んでいなければ None"""
        return self.drag["band"] if self.drag and self.drag["mode"] == "band" else None

    def release(self):
        """ボタンを離した。下の欄に出す文を返す（出さなければ None）"""
        d, ghosts = self.drag, self.ghosts
        self.drag, self.ghosts = None, []
        if not d:
            return None
        if d["mode"] == "band":
            return self.selection_message()
        if d["mode"] == "group":
            if not d["ok"]:
                return "そこには置けません（他の部品と重なっています）"
            if d["delta"] != (0, 0):
                self.move_selected(*d["delta"])
            return None
        if not ghosts:
            return None
        x, y, w, h, ok = ghosts[0]
        if not ok:
            return "そこには置けません（範囲外か他の部品と重なっています）"
        p = self.panel()
        if d["mode"] == "new":
            self.will_change()
            wd = core.make_widget(self.doc, self.tool, x, y, w, h)
            self.panel()["widgets"].append(wd)
            self.selection, self.tool = [wd["id"]], None
            return f"{wd['id']} を置きました"
        wd = model.find(p, d["id"])
        if wd and (wd["x"], wd["y"], wd["w"], wd["h"]) != (x, y, w, h):
            self.will_change()
            model.find(self.panel(), d["id"]).update(x=x, y=y, w=w, h=h)
        return None

    def move_selected(self, dx, dy):
        """選択中の部品をまとめて (dx, dy) マス動かす。はみ出す・重なるなら動かさず False"""
        rects, delta, ok = model.move_group(self.panel(), self.selection, dx, dy)
        if not rects or not ok or delta != (dx, dy):
            return False
        self.will_change()
        for wd, (x, y, _, _) in zip(self.selected(), rects, strict=True):
            wd.update(x=x, y=y)
        return True

    def delete_selected(self):
        """選択中の部品を消す。下の欄に出す文を返す（出さなければ None）"""
        if not self.selected():
            return None
        self.will_change()
        group = self.selected()
        for wd in group:
            self.panel()["widgets"].remove(wd)
        self.selection = []
        return f"{len(group)} 個を削除しました" if len(group) > 1 else None

    # ---- 複製・コピー・貼り付け
    def copy(self):
        """選択中の部品を、クリップボードに入れる文字にする（選んでいなければ None）"""
        if not self.selected():
            return None
        return model.copy_widgets(self.panel(), self.selection)

    def paste_text(self, text):
        """クリップボードの文字 text の部品を、いま編集中のパネルに貼り付ける。
        (貼った部品のリスト, 問題の文) を返す（どちらかは None）"""
        if not text.strip():
            return None, "先に部品をコピー（Ctrl+C）か切り取り（Ctrl+X）してください"
        clip = model.widgets_from_text(text)
        if clip is None:
            return None, (
                "クリップボードの文字は hougan の部品ではありません"
                "（部品を選んで Ctrl+C でコピーしてから貼り付けます）"
            )
        return self.paste_clip(clip, "貼り付ける空きがありません")

    def duplicate(self):
        """選択中の部品を複製する。(複製した部品のリスト, 問題の文) を返す（どちらかは None）"""
        if not self.selected():
            return None, "複製する部品を選んでください"
        return self.paste_clip(self.copy(), "複製を置く空きがありません")

    def paste_clip(self, clip, no_room):
        """model.copy_widgets の形の clip の部品を、いま編集中のパネルに置いて選ぶ"""
        before = json.dumps(self.doc)
        new = model.paste_widgets(self.doc, self.panel(), clip)
        if new is None:
            return None, f"{no_room}（パネルを広げるか、部品を動かしてください）"
        self.will_change(before)
        self.selection = [wd["id"] for wd in new]
        return new, None

    # ---- 伸びる列・行
    def grow_at(self, cx, cy):
        """右クリックしたマス (cx, cy) の列・行が伸びるか (列, 行)。パネルの外なら None"""
        p = self.panel()
        if not (0 <= cx < p["cols"] and 0 <= cy < p["rows"]):
            return None
        return cx in core.grow_list(p, "cols"), cy in core.grow_list(p, "rows")

    def toggle_grow(self, axis, i):
        """列（axis="cols"）・行（"rows"）の i 番の、伸びるかどうかを切り替える。
        下の欄に出す文を返す"""
        self.will_change()
        on = core.toggle_grow(self.panel(), axis, i)
        return model.grow_message(axis, i, on)

    # ---- 整列
    def align(self, how):
        """選択中の部品を how（model.ALIGNS のキー）でそろえる。下の欄に出す文を返す
        （そろえられなければ、その理由）"""
        rects, problem = model.align(self.panel(), self.selection, how)
        if problem:
            return problem
        group = self.selected()
        if all((wd["x"], wd["y"], wd["w"], wd["h"]) == rects[wd["id"]] for wd in group):
            return "もうそろっています"
        self.will_change()
        for wd in self.selected():
            x, y, w, h = rects[wd["id"]]
            wd.update(x=x, y=y, w=w, h=h)
        name = model.ALIGNS[how][0]
        return f"{len(group)} 個を「{name}」でそろえました（Ctrl+Z で元に戻せます）"

    # ---- Tab の順番
    def tab_numbers(self):
        """{部品の id: Tab キーで移る順番}（順番を出さないときは None）"""
        return model.tab_numbers(self.panel()) if self.show_tab else None

    def reorder_tab(self, how):
        """選択中の部品の Tab の順番を変える（how: model.TAB_MOVES のキー）。
        下の欄に出す文を返す"""
        self.show_tab = True
        group = [wd for wd in self.selected() if wd["type"] in model.TAB_TYPES]
        if not group:
            return "Tab キーで止まる部品（ボタン・入力欄など）を選んでください"
        changed = self._set_tab_order(model.reorder_tab(self.panel(), self.selection, how))
        if len(group) != 1:
            return None if changed else "Tab の順番は変わりません"
        n = model.tab_numbers(self.panel())[group[0]["id"]]
        more = "" if changed else "（これ以上動かせません）"
        return f"{group[0]['id']} は Tab で {n} 番目です{more}"

    def sort_tab(self):
        """Tab の順番を、部品の位置の順（上の行から、左から右へ）に並べ直す"""
        self.show_tab = True
        if self._set_tab_order(model.reorder_tab(self.panel(), [], "position")):
            return "Tab の順番を、位置の順に並べ直しました（Ctrl+Z で元に戻せます）"
        return "Tab の順番は変わりません"

    def _set_tab_order(self, widgets):
        """widgets（並べ替えたリスト）を今のパネルに入れる。変わらなければ False"""
        if [wd["id"] for wd in widgets] == [wd["id"] for wd in self.panel()["widgets"]]:
            return False
        ids = [wd["id"] for wd in widgets]
        self.will_change()
        p = self.panel()
        by_id = {wd["id"]: wd for wd in p["widgets"]}
        p["widgets"][:] = [by_id[i] for i in ids]
        return True

    # ---- 設定
    def set_title(self, title):
        """画面のタイトルを title にする（空・同じなら何もしない）。変えたら True"""
        title = (title or "").strip()
        if not title or title == self.doc["title"]:
            return False
        self.will_change()
        self.doc["title"] = title
        return True

    def close_message(self):
        """「閉じるときの確認」の欄に初めに出す文"""
        now = self.doc.get("confirm_close")
        return now if isinstance(now, str) and now else CLOSE_MESSAGE

    def set_confirm_close(self, text):
        """閉じるときに出す確認の文を text にする（空なら確認しない）。下の欄に出す文を返す
        （変わらなければ None）"""
        text = text.strip()
        if text == (self.doc.get("confirm_close") or ""):
            return None
        self.will_change()
        if text:
            self.doc["confirm_close"] = text
            return f"閉じるときに「{text}」と確認します"
        self.doc.pop("confirm_close", None)
        return "閉じるときに確認しません"

    CELL_RANGE = (16, 96)  # 1 マスの大きさ(px) の範囲

    def set_cell(self, n):
        """1 マスの大きさ(px) を n（CELL_RANGE の中の整数）にする。変えたら True"""
        if n == self.doc["cell"]:
            return False
        self.will_change()
        self.doc["cell"] = n
        return True

    def menu_text(self):
        return menu.menu_to_text(self.doc.get("menu"))

    def popups_text(self):
        return menu.popups_to_text(menu.popup_menus(self.doc))

    def apply_menu_text(self, text):
        """メニューバーを文章 text の内容にする。(誤りの説明, 下の欄に出す文) を返す"""
        try:
            entries = menu.text_to_menu(text)
        except ValueError as e:
            return str(e), None
        problem = self._menu_problem({**self.doc, "menu": entries})
        if problem:
            return problem, None
        if entries == (self.doc.get("menu") or []):
            return None, None
        self.will_change()
        if entries:
            self.doc["menu"] = entries
        else:
            self.doc.pop("menu", None)
        return None, (
            f"メニューバーを変えました（項目 {len(menu.menu_items(self.doc))} 個）。"
            "動作は「動作をまとめて書く」で書けます"
        )

    def apply_popups_text(self, text):
        """右クリックメニューを文章 text の内容にする。(誤りの説明, 下の欄に出す文) を返す"""
        try:
            popups = menu.text_to_popups(text)
        except ValueError as e:
            return str(e), None
        problem = self._menu_problem({**self.doc, "popups": popups})
        if problem:
            return problem, None
        if popups == menu.popup_menus(self.doc):
            return None, None
        self.will_change()
        if popups:
            self.doc["popups"] = popups
        else:
            self.doc.pop("popups", None)
        return None, (
            f"右クリックメニューを変えました（{len(popups)} 個）。"
            'handlers で ui.popup("id") と書いて出します。動作は「動作をまとめて書く」で書けます'
        )

    def _menu_problem(self, trial):
        ids = [wd["id"] for wd in core.all_widgets(self.doc["panel"])]
        problems = menu.validate_menu(trial, ids)
        return "\n".join(problems) if problems else None

    # ---- 入力チェック
    def check_target(self):
        """入力チェックを付ける部品。(部品, 問題の文) を返す（どちらかは None）"""
        wd = self.widget()
        if not wd:
            return None, "入力チェックを付ける部品を 1 つ選んでください"
        if wd["type"] not in checks.RULES_FOR:
            return (
                None,
                "入力チェックを付けられるのは、入力欄・複数行入力・選択肢・数値入力だけです",
            )
        return wd, None

    def apply_check(self, form):
        """選択中の部品の入力チェックを、ダイアログの欄の値 form にする（None なら外す）。
        (誤りの説明, 下の欄に出す文) を返す"""
        wd = self.widget()
        if not wd:
            return "部品が選ばれていません", None
        rules = None
        if form is not None:
            rules, problem = checks.rules_from_form(wd["type"], form)
            if problem:
                return problem, None
        if rules == wd.get("check"):
            return None, None
        self.will_change()
        wd = self.widget()
        if rules:
            wd["check"] = rules
            return None, f"'{wd['id']}' に入力チェックを付けました（handlers で ui.check() を呼ぶ）"
        wd.pop("check", None)
        return None, f"'{wd['id']}' の入力チェックを外しました"

    # ---- 動作の雛形
    def stub_targets(self, every=False):
        """動作の雛形を書く部品（every なら全部品とメニューの項目）。(部品のリスト, 問題の文)"""
        if every:
            return list(core.all_widgets(self.doc["panel"])) + core.menu_handler_items(
                self.doc
            ), None
        wd = self.widget()
        if not wd:
            return None, (
                "動作を書く部品を 1 つ選んでください"
                "（全部品の分は、編集メニューの「動作をまとめて書く」）"
            )
        problem = model.stub_problem(wd)
        return (None, problem) if problem else ([wd], None)

    def write_stubs(self, widgets):
        """handlers ファイルに、widgets の動作の雛形を書き足す（保存してから呼ぶ）。
        下の欄に出す文を返す"""
        path = core.handlers_path(self.path)
        added, already = core.add_handler_stubs(path, widgets)
        name = os.path.basename(path)
        if added:
            return f"{name} に {', '.join(added)} を追加しました（エディタで中身を書いてください）"
        if already:
            return f"{name} には {', '.join(already)} が既にあります"
        return "動作を書ける部品がありません"

    # ---- 置く部品
    def palette_names(self):
        return ["▶ 選択・移動"] + [core.WIDGET_TYPES[t][0] for t in core.ORDER]

    def set_tool(self, index):
        """部品の一覧の index 番を選んだ（0 は選択・移動）。案内の文を返す"""
        self.tool = core.ORDER[index - 1] if index else None
        if self.tool is None:
            return MOVE_MESSAGE
        mw, mh = core.min_size(self.tool)
        return (
            f"{core.WIDGET_TYPES[self.tool][0]}: 最小 {mw}×{mh} マス。"
            "クリックで置く／ドラッグで大きさ指定"
        )

    # ---- 右の欄
    def props(self):
        """右の欄に出す値 {部品の id: 値}"""
        p, wd = self.panel(), self.widget()
        out = {
            "panel_cols": str(p["cols"]),
            "panel_rows": str(p["rows"]),
            "panel_grow_cols": ",".join(map(str, core.grow_list(p, "cols"))),
            "panel_grow_rows": ",".join(map(str, core.grow_list(p, "rows"))),
        }
        for k in ("id", "text", "tip", "x", "y", "w", "h"):
            out["prop_" + k] = "" if wd is None else str(wd.get(k, ""))
        can = self.can_align()
        out["prop_align"] = ALIGN_NAMES[wd.get("align", "left")] if can else ""
        subs = core.child_panels(wd) if wd else []
        if subs:
            self.tab = min(self.tab, len(subs) - 1)
            out["inner_tab"] = self.tab + 1
            out["inner_cols"], out["inner_rows"] = (
                str(subs[self.tab]["cols"]),
                str(subs[self.tab]["rows"]),
            )
        else:
            out["inner_tab"] = 1
            out["inner_cols"] = out["inner_rows"] = ""
        return out

    def can_align(self):
        """選んでいる部品が、文字の寄せ方を決められる部品（ラベル・表示欄）か"""
        wd = self.widget()
        return bool(wd) and wd["type"] in core.ALIGN_TYPES

    def columns_rows(self):
        """「表の列」の表の行（表を選んでいなければ空）"""
        wd = self.widget()
        if not wd or wd["type"] != "table":
            return []
        return [
            [c.title, "" if c.width is None else f"{c.width:g}", ALIGN_NAMES[c.align]]
            for c in core.table_columns(wd)
        ]

    # ---- 右の欄の「適用」
    def apply_props(self, values, column_rows=()):
        """選んでいる部品を、右の欄の値 values（{"id", "text", "tip", "x", "y", "w", "h"} の文字。
        "align"（寄せ方の欄の文字）もあれば使う）にする。
        表なら「表の列」の行 column_rows（[見出し, 幅, 寄せ方]）も使う。
        変えられなければ問題の文を、変えたら None を返す"""
        wd = self.widget()
        if not wd:
            return None
        try:
            x, y, w, h = (int(values[k]) for k in ("x", "y", "w", "h"))
        except ValueError:
            return "x, y, 横マス, 縦マスは整数で入力してください"
        new_id = values["id"].strip()
        problem = model.props_problem(self.doc, self.panel(), wd, new_id, x, y, w, h)
        if problem:
            return problem
        tip = values["tip"].strip()
        if tip and wd["type"] in tips.NO_TIP_TYPES:
            return "パネル・タブには説明を付けられません（中の部品に付けてください）"
        columns = None
        if wd["type"] == "table":
            columns = read_columns(wd, values["text"], column_rows)
            if isinstance(columns, str):
                return columns
        self.will_change()
        wd = self.widget()
        wd.update(id=new_id, text=values["text"], x=x, y=y, w=w, h=h)
        if columns is not None:
            core.set_table_columns(wd, columns)
        if tip:
            wd["tip"] = tip
        else:
            wd.pop("tip", None)
        aligns = {name: a for a, name in ALIGN_NAMES.items()}
        align = aligns.get(values.get("align", ""), "left")
        if wd["type"] in core.ALIGN_TYPES and align != "left":
            wd["align"] = align
        else:
            wd.pop("align", None)
        core.fix_children(wd)
        self.selection = [new_id]
        return None

    def apply_inner(self, cols, rows):
        """選んでいるパネル・タブ（いまのタブ番号）の中の大きさを変える。
        (問題の文, 下の欄に出す文) を返す（どちらも無ければ None）"""
        wd = self.widget()
        if not wd or wd["type"] not in ("panel", "tabs"):
            return "パネルかタブを選んでください", None
        try:
            cols, rows = int(cols), int(rows)
        except ValueError:
            return "整数で入力してください", None
        subs = core.child_panels(wd)
        if not 0 <= self.tab < len(subs):
            return "そのタブ番号はありません", None
        problem = model.size_problem(subs[self.tab], cols, rows)
        if problem:
            return problem, None
        self.will_change()
        sub = core.child_panels(self.widget())[self.tab]
        sub.update(cols=cols, rows=rows)
        if core.trim_grow(sub):
            return None, "範囲外になった伸びる列・行を取り除きました"
        return None, None

    def apply_panel(self, cols, rows, grow_cols, grow_rows):
        """いま編集中のパネルの大きさと、伸びる列・行を変える。変えられなければ問題の文"""
        try:
            cols, rows = int(cols), int(rows)
        except ValueError:
            return "整数で入力してください"
        try:
            gx, gy = core.parse_grow(grow_cols), core.parse_grow(grow_rows)
        except ValueError:
            return "伸びる列・行は「3,10」のように整数をカンマ区切りで入力してください"
        p = self.panel()
        problem = model.grow_problem(gx, gy, cols, rows) or model.size_problem(p, cols, rows)
        if problem:
            return problem
        self.will_change()
        p = self.panel()
        p.update(cols=cols, rows=rows)
        core.set_grow(p, "cols", gx)
        core.set_grow(p, "rows", gy)
        return None

    def rename_plan(self, old_id, new_id):
        """id を変えたとき、handlers ファイルをどう書き換えるか。書き換えるものが無ければ None。
        {"path", "name", "source"（書き換えたあと）, "funcs", "calls"（か所の数）, "prefix",
        "conflict"（新しい id の関数がもうあって書き換えられない）}"""
        if not self.path:
            return None
        path = core.handlers_path(self.path)
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            src = f.read()
        new_src, funcs, calls = core.rename_id_in_source(src, old_id, new_id)
        if funcs + calls == 0:
            return None
        wd = model.find(self.panel(), new_id)
        return {
            "path": path,
            "name": os.path.basename(path),
            "source": new_src,
            "funcs": funcs,
            "calls": calls,
            "prefix": "build_" if wd and wd["type"] == "custom" else "on_",  # 自由枠は build_
            "conflict": core.defines_handler(src, new_id) and core.defines_handler(src, old_id),
        }


def read_columns(wd, text, rows):
    """右の欄の文字 text と「表の列」の行 rows（[見出し, 幅, 寄せ方]）から、表の列を作る
    （core.Column のリスト）。幅が読めなければ、問題を文字で返す。
    文字（見出し）を変えていなければ、列の並びはそのまま（カンマを含む見出しも保つ）。
    変えていれば、同じ見出しの列の幅・寄せ方・セルの編集を引き継ぐ"""
    aligns = {name: a for a, name in ALIGN_NAMES.items()}
    old = core.table_columns(wd)
    edits = {c.title: c.edit for c in old}
    columns = []
    for title, width_text, align_name in rows:
        width_text = width_text.strip()
        width = None
        if width_text:
            try:
                width = float(width_text)
            except ValueError:
                width = 0.0
            if not 0 < width < float("inf"):
                return (
                    f"列「{title}」の幅は、0 より大きい数（マス）で入力してください（空なら自動）"
                )
            width = int(width) if width.is_integer() else width
        columns.append(core.Column(title, width, aligns.get(align_name, "left"), edits.get(title)))
    columns = [c._replace(edit=c.edit or False) for c in columns]
    if text == ",".join(c.title for c in old) and len(columns) == len(old):
        return columns
    by_title = {}
    for c in columns:
        by_title.setdefault(c.title, c)
    return [by_title.get(t, core.Column(t)) for t in core.split_items(text) or ["列1"]]
