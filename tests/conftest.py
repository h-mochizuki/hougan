"""テスト全体の設定"""

import pytest

from hougan import core


@pytest.fixture(autouse=True)
def fixed_scale(monkeypatch):
    """画面の DPI（CI の xvfb は約 100dpi）で 1 マスの大きさが変わらないよう、
    倍率を 1 に決め打ちする。
    倍率そのものを調べるテストは、環境変数を自分で設定し直す"""
    monkeypatch.setenv(core.SCALE_ENV, "1")
