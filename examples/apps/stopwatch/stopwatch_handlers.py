"""stopwatch.json 用の動作。スタート・ストップ・ラップ・リセットのできるストップウォッチ。

- ui.every(100, tick) で 0.1 秒ごとに表示を更新し、ストップで ui.cancel(tick) して止める
- 動いているかどうかに合わせて、ボタンを ui.enable で使える・使えないにする
"""

import time

clock = time.monotonic  # 今の時刻（秒）。時計を合わせても飛ばない時計を使う

# ストップウォッチの様子
#   started: スタートを押した時刻（止まっていれば None）
#   total:   これまでに計った秒数（ストップを押すたびに足す）
#   laps:    ラップの秒数のリスト
state = {"started": None, "total": 0.0, "laps": []}


def startup(ui):
    state.update(started=None, total=0.0, laps=[])
    show(ui)


def elapsed():
    """今までに計った秒数（動いていれば、今の分も足す）"""
    if state["started"] is None:
        return state["total"]
    return state["total"] + clock() - state["started"]


def to_text(seconds):
    """秒数を「分:秒.1/10 秒」の文字にする（例: 75.3 → 1:15.3）"""
    minutes, seconds = divmod(seconds, 60)
    return f"{int(minutes)}:{seconds:04.1f}"


def show(ui):
    """時間・ラップの一覧・ボタンを、今の様子に合わせる"""
    running = state["started"] is not None
    ui.set("time", to_text(elapsed()))
    ui.set_items("laps", [f"{n}.  {to_text(s)}" for n, s in enumerate(state["laps"], 1)])
    ui.enable("start", not running)
    ui.enable(["stop", "lap"], running)
    ui.enable("reset", not running and elapsed() > 0)


def tick(ui):  # 動いている間、0.1 秒ごとに呼ばれる
    ui.set("time", to_text(elapsed()))


def on_start(ui):
    state["started"] = clock()
    ui.every(100, tick)
    show(ui)


def on_stop(ui):
    ui.cancel(tick)
    state["total"] = elapsed()
    state["started"] = None
    show(ui)


def on_lap(ui):
    state["laps"].append(elapsed())
    show(ui)


def on_reset(ui):
    state.update(total=0.0, laps=[])
    show(ui)
