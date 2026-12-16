"""examples/sample/sample_handlers.py のテスト。画面の代わりに値を辞書で持つ FakeUI を使う。"""

import pytest
import sample_handlers


class FakeUI:
    def __init__(self, **values):
        self.values = values

    def get(self, wid):
        return self.values[wid]

    def set(self, wid, value):
        self.values[wid] = value


@pytest.mark.parametrize(("before", "after"), [(0, 10), (90, 100), (100, 0)])
def test_on_greet_advances_bar_and_wraps(before, after):
    ui = FakeUI(name="", loud=False, bar=before)
    sample_handlers.on_greet(ui)
    assert ui.values["bar"] == after


def test_on_greet_message():
    ui = FakeUI(name="太郎", loud=True, bar=0)
    sample_handlers.on_greet(ui)
    assert ui.values["result"] == "こんにちは、太郎さん!!!"


# --- grow_handlers（伸びる列・行の見本） ------------------------------------


class FakeListUI(FakeUI):
    def set_items(self, wid, items):
        self.values[wid] = list(items)


def test_grow_filters_prefectures():
    import grow_handlers

    ui = FakeListUI(q=" 山 ")
    grow_handlers.on_q_change(ui)
    names = [name for name, _ in ui.values["items"]]
    assert names == ["山形県", "富山県", "山梨県", "和歌山県", "岡山県", "山口県"]
    assert ui.values["status"].startswith("6 件")

    ui.values["q"] = "四国"  # 地方でも絞り込める
    grow_handlers.on_q_change(ui)
    assert ui.values["items"] == [
        ["徳島県", "四国"],
        ["香川県", "四国"],
        ["愛媛県", "四国"],
        ["高知県", "四国"],
    ]

    grow_handlers.on_clear(ui)
    assert ui.values["q"] == "" and len(ui.values["items"]) == 47
    assert ui.values["items"][0] == ["北海道", "北海道"]
    assert ui.values["items"][-1] == ["沖縄県", "九州・沖縄"]


def test_grow_shows_selected_row():
    import grow_handlers

    ui = FakeListUI(items=["京都府", "近畿"])
    grow_handlers.on_items(ui)
    assert ui.values["status"] == "京都府（近畿地方）を選びました"
