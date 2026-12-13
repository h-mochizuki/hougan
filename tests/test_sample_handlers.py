"""examples/sample_handlers.py のテスト。画面の代わりに値を辞書で持つ FakeUI を使う。"""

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
