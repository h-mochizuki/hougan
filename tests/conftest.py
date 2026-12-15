"""テスト全体の設定"""

import os
import sys
import time
import tkinter as tk
import warnings

import pytest

from hougan import core

# CI のように画面があるはずの環境では 1 にして、Tk を作れないときにスキップせず失敗にする
NEED_DISPLAY_ENV = "HOUGAN_TEST_NEED_DISPLAY"


@pytest.fixture(autouse=True)
def fixed_scale(monkeypatch):
    """画面の DPI（CI の xvfb は約 100dpi）で 1 マスの大きさが変わらないよう、
    倍率を 1 に決め打ちする。
    倍率そのものを調べるテストは、環境変数を自分で設定し直す"""
    monkeypatch.setenv(core.SCALE_ENV, "1")


def new_root(tries=3 if sys.platform == "win32" else 1):
    """tk.Tk() を作って返す。作れなければスキップする（NEED_DISPLAY_ENV が 1 なら失敗にする）。
    Windows では、たまに作れないことがあるので、何度か作り直す（作り直したら警告で知らせる）"""
    errors = []
    for _ in range(tries):
        try:
            root = tk.Tk()
        except tk.TclError as e:
            errors.append(e)
            time.sleep(0.2)
            continue
        if errors:
            warnings.warn(f"tk.Tk() を作り直しました: {errors[0]}", stacklevel=2)
        return root
    if os.environ.get(NEED_DISPLAY_ENV) == "1":
        pytest.fail(f"tk.Tk() を作れません: {errors[-1]}")
    pytest.skip(f"画面が無いのでスキップ: {errors[-1]}")


@pytest.fixture
def make_root():
    """new_root を使うための fixture（テストのファイルから conftest を import しないため）"""
    return new_root
