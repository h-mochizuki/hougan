"""テスト全体の設定"""

import ctypes
import gc
import os
import select
import shutil
import signal
import subprocess
import sys
import time
import tkinter as tk
import warnings

import pytest

from hougan import core

# CI のように画面があるはずの環境では 1 にして、Tk を作れないときにスキップせず失敗にする
NEED_DISPLAY_ENV = "HOUGAN_TEST_NEED_DISPLAY"
# 1 にすると、仮想の画面（Xvfb）を使わず、テスト中のウィンドウを今の画面に出す（見て確かめたいとき）
SHOW_ENV = "HOUGAN_TEST_SHOW"
XVFB_START_TIMEOUT = 10  # 秒
XVFB_DISPLAYS = range(99, 120)  # Xvfb に使う画面の番号の候補（ふだんの画面と重ならない番号）

PR_SET_PDEATHSIG = 1  # Linux の prctl: 親のプロセスが終わったら、子にシグナルを送らせる

_xvfb = None  # 起動した Xvfb のプロセス（pytest のプロセスが終わると、一緒に止まる）
_display_note = None  # テストの始めに表示する、画面についての一言


def pytest_configure(config):
    """Linux では、テストのウィンドウが今の画面に出ないよう、仮想の画面（Xvfb）を起動して使う"""
    global _xvfb, _display_note
    if not sys.platform.startswith("linux") or os.environ.get(SHOW_ENV) == "1":
        return
    path = shutil.which("Xvfb")
    if path is None:
        if os.environ.get("DISPLAY"):
            _display_note = (
                "Xvfb が無いので、テスト中のウィンドウが画面に出ます"
                "（sudo apt install xvfb で出なくなります）"
            )
        return
    for number in XVFB_DISPLAYS:
        if _display_in_use(number):
            continue
        _xvfb = _start_xvfb(path, number)
        if _xvfb is not None:
            os.environ["DISPLAY"] = f":{number}"
            _display_note = f"仮想の画面 Xvfb（DISPLAY=:{number}）でテストします"
            return
    _display_note = "Xvfb を起動できなかったので、テスト中のウィンドウが画面に出ます"


def _display_in_use(number):
    """その番号の画面を、ほかの X サーバーが使っているか（WSLg は :0 を使う）"""
    return os.path.exists(f"/tmp/.X11-unix/X{number}") or os.path.exists(f"/tmp/.X{number}-lock")


def _start_xvfb(path, number):
    """Xvfb を :number で起動し、つながるようになったらそのプロセスを返す（起動できなければ None）。
    接続口はファイル（/tmp/.X11-unix）ではなく abstract socket だけにする。WSLg では
    /tmp/.X11-unix が WSLg の X サーバー用で、Xvfb がそこにファイルを作れないため"""
    read_fd, write_fd = os.pipe()
    # -displayfd: 待ち受けを始めたら、画面の番号を write_fd に書く（起動を待つのに使う）
    proc = subprocess.Popen(
        [path, f":{number}", "-displayfd", str(write_fd), "-screen", "0", "1280x1024x24"]
        + ["-nolisten", "tcp", "-nolisten", "unix"],
        pass_fds=(write_fd,),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        preexec_fn=_stop_with_parent,
    )
    os.close(write_fd)
    ready, _, _ = select.select([read_fd], [], [], XVFB_START_TIMEOUT)
    answer = os.read(read_fd, 16) if ready else b""  # 起動に失敗して終わると b"" になる
    os.close(read_fd)
    if answer.strip() == str(number).encode():
        return proc
    proc.terminate()
    proc.wait(timeout=10)
    return None


def _stop_with_parent():
    """Xvfb を起動する直前（子のプロセスの中）で呼ぶ。pytest のプロセスが終わったら Xvfb も止める。
    pytest の終わり（pytest_unconfigure）で止めると、そのあと Python が終わるときに Tk が
    Xvfb とのつながりを片付けようとして「XIO: fatal IO error」で終わり、終了コードが 1 になる"""
    ctypes.CDLL(None, use_errno=True).prctl(PR_SET_PDEATHSIG, signal.SIGTERM)


def pytest_report_header(config):
    return _display_note


@pytest.fixture(autouse=True)
def collect_on_main_thread():
    """テストのあと、壊した Tk の部品や変数をメインスレッドで片付ける。
    残しておくと、次のテストの別スレッド（ui.run_in_thread）でガベージコレクションが走ったときに
    そこで片付けられ、Tcl が別スレッドから呼ばれて Python ごと落ちることがある"""
    yield
    gc.collect()


@pytest.fixture(autouse=True)
def fixed_scale(monkeypatch):
    """画面の DPI（CI の xvfb は約 100dpi）で 1 マスの大きさが変わらないよう、
    倍率を 1 に決め打ちする。
    倍率そのものを調べるテストは、環境変数を自分で設定し直す"""
    monkeypatch.setenv(core.SCALE_ENV, "1")


# 1×1 の PNG 画像（Tk が PNG を読めるか確かめるのに使う）
TINY_PNG = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
    "2mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


def tk_problem(root):
    """作った Tk が使える状態か確かめ、使えなければその理由を返す（使えれば None）。
    Windows の CI では、tk.Tk() はできても初期化のスクリプト（init.tcl）が読めておらず、
    あとで画像を読むときなどに中身の無い TclError になることがある"""
    for command in ("tcl_findLibrary", "ttk::style"):
        if not root.tk.call("info", "commands", command):
            return f"{command} がありません（Tcl/Tk の初期化が途中で失敗しています）"
    try:
        tk.PhotoImage(master=root, data=TINY_PNG, format="png")
    except tk.TclError as e:
        return f"PNG 画像を読めません: {e!r}"
    return None


def new_root(tries=3 if sys.platform == "win32" else 1):
    """tk.Tk() を作って返す。作れなければスキップする（NEED_DISPLAY_ENV が 1 なら失敗にする）。
    作れても使える状態でなければ（tk_problem）、作れなかったのと同じに扱う。
    Windows では、たまに作れないことがあるので、何度か作り直す（作り直したら警告で知らせる）"""
    errors = []
    for _ in range(tries):
        try:
            root = tk.Tk()
        except tk.TclError as e:
            errors.append(e)
            time.sleep(0.2)
            continue
        problem = tk_problem(root)
        if problem:
            errors.append(problem)
            root.destroy()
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


@pytest.fixture
def check_tk():
    """tk_problem を使うための fixture（make_root と同じ理由）"""
    return tk_problem
