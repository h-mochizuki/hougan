"""自由枠の "use"（中身を作る関数をレイアウトに書く）と ui.notify のテスト"""

import itertools
import textwrap
import threading
import time

import pytest

from hougan import core, custom_use, embed, errors, screen
from hougan import ui as ui_module

_numbers = itertools.count()


class NoDialogs:
    """本物のメッセージボックスの代わり。使われたら、画面に出さずに記録する"""

    def __init__(self, shown):
        self.shown = shown

    def __getattr__(self, name):
        return lambda *args, **kwargs: self.shown.append((name, args))


@pytest.fixture(autouse=True)
def dialogs(monkeypatch):
    """警告・エラーのダイアログを画面に出さず、記録する（終わりに、出ていないことを確かめる）"""
    shown = []
    monkeypatch.setattr(screen, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(ui_module, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "messagebox", NoDialogs(shown))
    monkeypatch.setattr(errors, "report_error", lambda win, where, e: shown.append((where, e)))
    yield shown
    assert shown == [], f"ダイアログが出ました: {shown}"


@pytest.fixture
def app(make_root):
    root = make_root()
    root.withdraw()
    yield root
    try:
        root.destroy()
    except Exception:  # noqa: BLE001
        pass


PLAYER = """
    import tkinter as tk


    class Player:
        def __init__(self, ui, frame, options):
            self.ui, self.options = ui, options
            self.path = options.get("path", "")
            tk.Label(frame, text="動画").pack()

        def get(self):
            return self.path

        def set(self, value):
            self.path = value

        def finish(self):  # 再生し終わったことにする
            self.ui.notify(self.options["id"], "ended", self.path)


    def make(ui, frame, options):
        options["touched"] = True  # 渡した値を書き換えても、レイアウトは変わらない
        return Player(ui, frame, options)


    make.events = {"ended": "最後まで再生したとき", "error": "開けなかったとき"}
"""


def module(folder, source=PLAYER):
    """folder に、毎回違う名前のモジュールを置いて、その名前を返す"""
    name = f"hg_player{next(_numbers)}"
    (folder / f"{name}.py").write_text(textwrap.dedent(source), encoding="utf-8")
    return name


def write(folder, widgets, handlers):
    doc = core.new_doc(title="試し", cols=10, rows=4, cell=10)
    doc["panel"]["widgets"] += widgets
    core.save(folder / "main.json", doc)
    (folder / "main_handlers.py").write_text(textwrap.dedent(handlers), encoding="utf-8")
    return str(folder / "main.json")


def player(use, **more):
    return {"id": "player", "type": "custom", "text": "", "x": 0, "y": 0, "w": 6, "h": 3,
            "use": use, **more}  # fmt: skip


@pytest.mark.parametrize(
    ("wd", "message"),
    [
        ({"id": "b", "type": "button", "use": "m:f"}, "自由枠だけ"),
        ({"id": "c", "type": "custom", "options": {}}, '"use" がありません'),
        ({"id": "c", "type": "custom", "use": "m.f"}, "モジュール:関数"),
        ({"id": "c", "type": "custom", "use": "m:f", "options": [1]}, '{"名前": 値'),
    ],
)
def test_layout_problems(wd, message):
    [problem] = custom_use.layout_problems(wd)
    assert message in problem
    assert custom_use.layout_problems({"id": "c", "type": "custom", "use": "m:f"}) == []


def test_resolve_tells_what_is_missing(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    assert "が見つかりません" in custom_use.resolve("hg_no_such_module:f")[1]
    broken = module(tmp_path, "import hg_no_such_library\n")  # 使うライブラリが入っていない
    assert "hg_no_such_library" in custom_use.resolve(f"{broken}:f")[1]
    name = module(tmp_path)
    assert "に nope がありません" in custom_use.resolve(f"{name}:nope")[1]
    fn, problem = custom_use.resolve(f"{name}:make")
    assert problem is None and custom_use.events_of(fn) == {
        "ended": "最後まで再生したとき",
        "error": "開けなかったとき",
    }


def test_use_builds_the_custom_frame_and_notifies(app, tmp_path):
    name = module(tmp_path)
    wd = player(f"{name}:make", options={"id": "player", "path": "a.mp4"})
    layout = write(tmp_path, [wd], """
        got = []


        def on_player_ended(ui, path):
            got.append((path, ui.get("player")))
            return "受けた"
    """)  # fmt: skip
    assert screen.layout_problems(layout) == []  # build_player が無くても、問題は無い
    ui = embed.frame(app, layout)
    try:
        obj = ui.custom("player")
        assert obj.options == {"id": "player", "path": "a.mp4", "touched": True}
        assert core.load(layout)["panel"]["widgets"][0]["options"] == {
            "id": "player",
            "path": "a.mp4",
        }
        assert ui.get("player") == "a.mp4"
        ui.set("player", "b.mp4")
        assert ui.notify("player", "ended", "b.mp4") == "受けた"
        assert ui._handlers.got == [("b.mp4", "b.mp4")]
        assert ui.notify("player", "error") is None  # 受ける関数が無ければ何もしない

        # 別のスレッドから知らせると、画面の側で後から呼ぶ
        threading.Thread(target=obj.finish).start()
        deadline = time.monotonic() + 5
        while len(ui._handlers.got) < 2 and time.monotonic() < deadline:
            app.update()
            time.sleep(0.01)
        assert ui._handlers.got[1] == ("b.mp4", "b.mp4")
    finally:
        ui.close()


def test_notify_is_only_for_custom(app, tmp_path):
    name = module(tmp_path)
    btn = {"id": "ok", "type": "button", "text": "OK", "x": 6, "y": 0, "w": 3, "h": 1}
    layout = write(tmp_path, [player(f"{name}:make", options={"id": "player"}), btn], """
        def on_ok(ui):
            pass
    """)  # fmt: skip
    ui = embed.frame(app, layout)
    try:
        with pytest.raises(TypeError, match="自由枠だけ"):
            ui.notify("ok", "ended")
    finally:
        ui.close()


def test_handler_names_of_a_used_custom_frame(tmp_path):
    name = module(tmp_path)
    entry = {"id": "player_btn", "type": "entry", "text": "", "x": 6, "y": 0, "w": 4, "h": 1}
    layout = write(tmp_path, [player(f"{name}:make"), entry], """
        def build_player(ui, frame):
            pass


        def on_player_ended(ui, path):
            pass


        def on_player_endd(ui, path):
            pass


        def on_player_btn_change(ui):
            pass
    """)  # fmt: skip
    assert screen.layout_problems(layout) == [
        f"build_player: 自由枠 'player' は \"use\" の {name}:make で作るので、呼ばれません",
        f"on_player_endd: 自由枠 'player' の {name}:make は endd を知らせません"
        "（知らせるのは ended・error）",
    ]


def test_unreadable_module_is_reported_once(app, tmp_path, dialogs):
    layout = write(tmp_path, [player("hg_no_such_module:make")], """
        def on_player_anything(ui):
            pass
    """)  # fmt: skip
    expected = [
        "自由枠 'player' の \"use\": "
        "モジュール hg_no_such_module が見つかりません（入れてありますか？）"
    ]
    assert screen.layout_problems(layout) == expected
    ui = embed.frame(app, layout)  # 開くと、同じことを知らせる（中身は空のまま）
    try:
        assert [args[1] for name, args in dialogs if name == "showwarning"] == [
            "次の問題が見つかりました（画面はそのまま動かします）:\n\n" + expected[0]
        ]
    finally:
        ui.close()
        dialogs.clear()


def test_stubs_for_a_used_custom_frame(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(tmp_path))
    name = module(tmp_path)
    wd = player(f"{name}:make")
    assert core.handler_name(wd) is None  # build_player は書かない
    path = tmp_path / "x_handlers.py"
    added, _ = core.add_handler_stubs(str(path), [wd])
    assert added == ["on_player_ended", "on_player_error"]
    src = path.read_text(encoding="utf-8")
    assert f"# 自由枠（{name}:make）: 最後まで再生したときに呼ばれる" in src
    assert core.add_handler_stubs(str(path), [wd]) == ([], ["on_player_ended", "on_player_error"])
