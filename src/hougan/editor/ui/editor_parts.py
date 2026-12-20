"""エディタの編集の状態のうち、パネルに別のファイルを埋め込む（パーツ）操作。

PartFilesMixin にまとめ、EditState が受け継ぐ。
"""

import copy
import json
import os

from hougan import core
from hougan.editor import model, move_handlers


class PartFilesMixin:
    def part_panel(self):
        """パネルの操作の対象（選んでいるパネル 1 つ）。
        (部品, 問題の文) を返す（どちらかは None）"""
        wd = self.widget()
        if not wd or wd["type"] != "panel":
            return None, "パネルを 1 つ選んでください"
        return wd, None

    def part_file(self, wd=None):
        """埋め込むパネル wd（省略すると選んでいる部品）のファイルのパス。埋め込みでなければ None"""
        wd = wd or self.widget()
        if not wd or not core.is_part(wd) or not self.path:
            return None
        try:
            return core.part_path(self.path, wd)
        except FileNotFoundError:
            return wd["file"]  # パッケージが無い（見つからないファイルとして扱う）

    def _relative(self, path):
        """ファイル path を、このレイアウトのフォルダからの相対パス（/ 区切り）にする"""
        folder = os.path.dirname(os.path.abspath(self.path))
        return os.path.relpath(os.path.abspath(path), folder).replace(os.sep, "/")

    def split_part(self, path):
        """選んでいるパネルの中身を、ファイル path に書き出して埋め込みにする。
        (問題の文, 下の欄に出す文) を返す（どちらかは None）。保存してから呼ぶ"""
        wd, problem = self.part_panel()
        if problem:
            return problem, None
        if core.is_part(wd):
            return "このパネルは、もうファイルを埋め込んでいます", None
        part = core.new_doc(title=wd.get("text") or wd["id"], cell=self.doc["cell"])
        part["panel"] = copy.deepcopy(wd["panel"])
        core.save(path, part)
        self.will_change()
        wd = self.widget()
        wd["file"] = self._relative(path)
        core.fix_children(wd)
        name = os.path.basename(path)
        stem = os.path.splitext(name)[0]
        return (
            None,
            f"中身を {name} に分けました。中の部品の動作は {stem}_handlers.py に書きます",
        )

    def new_part(self, path):
        """選んでいるパネルに、ファイル path の空のレイアウトを作って埋め込む（今の中身は消える）。
        方眼は、パネルにちょうど入る大きさ（core.part_room）。handlers（<名前>_handlers.py）が
        無ければ、説明だけのものを作る。(問題の文, 下の欄に出す文) を返す（どちらかは None）。
        保存してから呼ぶ"""
        wd, problem = self.part_panel()
        if problem:
            return problem, None
        name = os.path.basename(path)
        if os.path.exists(path):
            return (
                f"{name} はもうあります。あるファイルは「ファイルを埋め込む...」で埋め込めます",
                None,
            )
        cols, rows = core.part_room(wd)
        title = wd.get("text", "").strip() or wd["id"]
        core.save(path, core.new_doc(title=title, cols=cols, rows=rows, cell=self.doc["cell"]))
        handlers = core.handlers_path(path)
        made = not os.path.exists(handlers)
        if made:
            stem = os.path.splitext(name)[0]
            with open(handlers, "w", encoding="utf-8") as f:
                f.write(core.handlers_header(stem))
        self.will_change()
        wd = self.widget()
        wd["file"] = self._relative(path)
        wd.pop("data", None)  # 前に埋め込んでいたファイルに渡す値は、新しいパーツには使わない
        core.fix_children(wd)
        h_name = os.path.basename(handlers)
        return None, (
            f"空のパーツ {name}（{cols}x{rows} マス）を作って埋め込みました"
            + (f"（動作は {h_name}）" if made else f"（動作は、もとからある {h_name} を使います）")
            + "。ダブルクリックで開いて、部品を置けます"
        )

    def move_plan(self, part_path):
        """分けたファイル part_path の部品の動作を、この画面の handlers から移す計画。
        移すものが無ければ None。あれば move_handlers.plan の辞書に、
        from_path・to_path（handlers ファイル）・from_name・to_name を足したもの。
        handlers が文法エラーなら、その説明の文字（移さない）"""
        if not self.path:
            return None
        src_path = core.handlers_path(self.path)
        if not os.path.exists(src_path):
            return None
        with open(src_path, encoding="utf-8") as f:
            src = f.read()
        part = core.load(part_path)
        ids = [w["id"] for w in core.all_widgets(part["panel"])]
        all_ids = [w["id"] for w in core.all_widgets(self.doc["panel"])] + ids
        try:
            plan = move_handlers.plan(src, ids, all_ids)
        except SyntaxError as e:
            name = os.path.basename(src_path)
            return f"{name} に文法エラーがあるため（{e.lineno} 行目）、動作は移しません"
        if plan is None:
            return None
        to_path = core.handlers_path(part_path)
        plan.update(
            from_path=src_path,
            to_path=to_path,
            from_name=os.path.basename(src_path),
            to_name=os.path.basename(to_path),
            part_name=os.path.basename(part_path),
        )
        return plan

    def move_handlers(self, plan):
        """move_plan の計画どおりに、2 つの handlers ファイルを書き換える（元に戻すでは戻らない）"""
        old = None
        if os.path.exists(plan["to_path"]):
            with open(plan["to_path"], encoding="utf-8") as f:
                old = f.read()
        new = move_handlers.part_source(old, plan, plan["part_name"], plan["from_name"])
        with open(plan["to_path"], "w", encoding="utf-8") as f:
            f.write(new)
        with open(plan["from_path"], "w", encoding="utf-8") as f:
            f.write(plan["kept"])

    def fit_part(self):
        """選んでいる埋め込むパネルの大きさを、埋め込んだファイルの方眼がちょうど入る大きさにする
        （左上はそのまま）。(問題の文, 下の欄に出す文) を返す（どちらかは None）"""
        path = self.part_file()
        if path is None:
            return "ファイルを埋め込んだパネルを 1 つ選んでください", None
        try:
            part = core.load(path)
        except Exception as e:  # noqa: BLE001
            return f"{os.path.basename(path)} を読めません: {e}", None
        wd = self.widget()
        heading = 1 if wd.get("text", "").strip() else 0  # core.part_room と同じ決まり
        min_w, min_h = core.min_size(wd["type"])
        w = max(min_w, part["panel"]["cols"])
        h = max(min_h, part["panel"]["rows"] + heading)
        if (w, h) == (wd["w"], wd["h"]):
            return None, f"'{wd['id']}' は、もう中身の大きさ（{w}x{h} マス）です"
        problem = model.props_problem(self.doc, self.panel(), wd, wd["id"], wd["x"], wd["y"], w, h)
        if problem:
            return f"{w}x{h} マスにできません: {problem}", None
        self.will_change()
        self.widget().update(w=w, h=h)
        return None, f"'{wd['id']}' を、中身に合わせて {w}x{h} マスにしました"

    def part_data_text(self):
        """選んでいる埋め込むパネルの、パーツに渡す値 data を JSON の文字で（無ければ空）"""
        wd = self.widget()
        data = wd.get("data") if wd else None
        return json.dumps(data, ensure_ascii=False) if data else ""

    def set_part_data(self, text):
        """選んでいる埋め込むパネルの data を、JSON の文字 text にする（空なら外す）。
        (問題の文, 下の欄に出す文) を返す（どちらかは None）"""
        wd = self.widget()
        if not wd or not core.is_part(wd):
            return "ファイルを埋め込んだパネルを 1 つ選んでください", None
        text = text.strip()
        data = None
        if text:
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                return f"JSON として読めません（{e.msg}、{e.colno} 文字目）", None
            if not isinstance(data, dict):
                return '{"名前": 値, ...} の形で書いてください', None
        if data == wd.get("data"):
            return None, None
        self.will_change()
        wd = self.widget()
        if data:
            wd["data"] = data
            return None, f"'{wd['id']}' のパーツに渡す値を決めました（パーツでは ui.data で読む）"
        wd.pop("data", None)
        return None, f"'{wd['id']}' のパーツに渡す値を外しました"

    def embed_part(self, path):
        """選んでいるパネルに、ファイル path を埋め込む（中身は消える）。
        (問題の文, 下の欄に出す文) を返す（どちらかは None）"""
        wd, problem = self.part_panel()
        if problem:
            return problem, None
        try:
            core.load(path)
        except Exception as e:  # noqa: BLE001
            return f"レイアウトのファイルとして読めません: {e}", None
        rel = self._relative(path)
        if os.path.normpath(os.path.abspath(path)) == os.path.normpath(os.path.abspath(self.path)):
            return "編集中のファイルは、自分の中に埋め込めません", None
        self.will_change()
        wd = self.widget()
        wd["file"] = rel
        core.fix_children(wd)
        problems = [p for p in core.validate(self.doc, self.path) if f"'{wd['id']}'" in p]
        message = f"{rel} を埋め込みました（ダブルクリックで、そのファイルを開けます）"
        return None, message + ("。" + problems[0] if problems else "")

    def inline_part(self):
        """選んでいるパネルの、埋め込んだファイルの中身を取り込み、埋め込みをやめる。
        (問題の文, 下の欄に出す文) を返す（どちらかは None）"""
        wd, problem = self.part_panel()
        if problem:
            return problem, None
        path = self.part_file(wd)
        if path is None:
            return "このパネルは、ファイルを埋め込んでいません", None
        try:
            part = core.load(path)
        except Exception as e:  # noqa: BLE001
            return f"{wd['file']} を読めません: {e}", None
        self.will_change()
        wd = self.widget()
        name = wd.pop("file")
        wd.pop("data", None)  # パーツに渡す値は、埋め込みをやめると使われない
        wd["panel"] = part["panel"]
        message = (
            f"{name} の中身を取り込みました（中の部品の動作は、この画面の handlers に書きます）"
        )
        dup = [p for p in core.validate(self.doc) if "重複" in p]
        return None, message + ("。" + dup[0] if dup else "")
