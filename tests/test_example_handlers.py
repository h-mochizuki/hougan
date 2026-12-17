"""examples/screens/windows と examples/screens/resize の handlers のテスト。
画面の代わりに値を辞書で持つ FakeUI を使う。"""

import pytest
import windows_handlers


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
    windows_handlers.on_greet(ui)
    assert ui.values["bar"] == after


def test_on_greet_message():
    ui = FakeUI(name="太郎", loud=True, bar=0)
    windows_handlers.on_greet(ui)
    assert ui.values["result"] == "こんにちは、太郎さん!!!"


# --- resize_handlers（伸びる列・行の見本） ------------------------------------


class FakeListUI(FakeUI):
    def set_items(self, wid, items):
        self.values[wid] = list(items)


def test_grow_filters_prefectures():
    import resize_handlers

    ui = FakeListUI(q=" 山 ")
    resize_handlers.on_q_change(ui)
    names = [name for _, name, _ in ui.values["items"]]
    assert names == ["山形県", "富山県", "山梨県", "和歌山県", "岡山県", "山口県"]
    assert ui.values["status"].startswith("6 件")

    ui.values["q"] = "四国"  # 地方でも絞り込める
    resize_handlers.on_q_change(ui)
    assert ui.values["items"] == [
        ["36", "徳島県", "四国"],
        ["37", "香川県", "四国"],
        ["38", "愛媛県", "四国"],
        ["39", "高知県", "四国"],
    ]
    ui.values["q"] = "1"  # 番号では絞り込まない
    resize_handlers.on_q_change(ui)
    assert ui.values["items"] == []

    resize_handlers.on_clear(ui)
    assert ui.values["q"] == "" and len(ui.values["items"]) == 47
    assert ui.values["items"][0] == ["1", "北海道", "北海道"]
    assert ui.values["items"][-1] == ["47", "沖縄県", "九州・沖縄"]


def test_grow_shows_selected_row():
    import resize_handlers

    ui = FakeListUI(items=["26", "京都府", "近畿"])
    resize_handlers.on_items(ui)
    assert ui.values["status"] == "京都府（近畿地方）を選びました"
