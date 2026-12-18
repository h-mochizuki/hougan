"""UI の、埋め込んだパネル（別のファイルのレイアウト）とのやり取り（PartsMixin）

レイアウトでパネルに "file" を書くと、そのファイルのレイアウトが、自分の id・handlers・ui を持つ
小さな画面としてパネルの中に埋め込まれる（パーツ）。画面とパーツは、次の窓口でやり取りする:
  画面の側: ui.part("パネルのid") でパーツの ui を取り出す。ui.part(...).call("関数名", ...) で
            パーツの handlers の関数を呼ぶ
  パーツの側: ui.emit("名前", ...) で、画面の handlers の on_<パネルのid>_<名前>(ui, ...) を呼ぶ
"""

from hougan import errors


class PartsMixin:
    """UI の、埋め込んだパネル（パーツ）とのやり取り。UI がこれを受け継ぐ"""

    def part(self, wid):
        """パネル wid に埋め込んだパーツの ui"""
        if wid not in self._parts:
            if wid in self.items and self.items[wid][0] == "panel":
                raise TypeError(f"パネル '{wid}' には、ファイル（file）を埋め込んでいません")
            raise errors.UnknownIdError(wid, list(self._parts))
        return self._parts[wid]

    def parts(self):
        """埋め込んだパーツの {パネルの id: ui}（置いた順）"""
        return dict(self._parts)

    def emit(self, name, *args):
        """パーツから、埋め込んだ側の画面に知らせる。画面の handlers の
        on_<パネルのid>_<name>(ui, *args) を呼ぶ（ui は画面の ui）。無ければ何もしない。
        呼んだ関数の戻り値を返す（エラーはダイアログで知らせ、None を返す）"""
        owner = self.parent if self.part_id is not None else None
        if owner is None:
            raise RuntimeError("ui.emit は、埋め込んだパネル（パーツ）の handlers の中で使います")
        fn = getattr(owner._handlers, f"on_{self.part_id}_{name}", None)
        if not callable(fn):
            return None
        try:
            return fn(owner, *args)
        except Exception as e:
            errors.report_error(owner.root, f"on_{self.part_id}_{name}", e)
            return None

    def call(self, name, *args):
        """この画面（パーツ）の handlers の関数 name(ui, *args) を呼び、その戻り値を返す。
        画面の側から ui.part("id").call("関数名", ...) のように使う"""
        fn = getattr(self._handlers, name, None)
        if not callable(fn):
            where = self.layout_path or "この画面"
            raise AttributeError(f"{where} の handlers に、関数 {name}(ui, ...) がありません")
        return fn(self, *args)
