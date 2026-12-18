"""エディタの編集の状態のうち、パネルに別のファイルを埋め込む（パーツ）操作。

PartFilesMixin にまとめ、EditState が受け継ぐ。
"""

import copy
import os

from hougan import core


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
        if not wd or not core.is_part(wd):
            return None
        return core.part_path(self.path, wd)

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
        return None, (
            f"中身を {name} に分けました。中の部品の動作（on_<id>）は {stem}_handlers.py に書きます"
            "（この画面の handlers にあるものは移してください）"
        )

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
        wd["panel"] = part["panel"]
        message = (
            f"{name} の中身を取り込みました（中の部品の動作は、この画面の handlers に書きます）"
        )
        dup = [p for p in core.validate(self.doc) if "重複" in p]
        return None, message + ("。" + dup[0] if dup else "")
