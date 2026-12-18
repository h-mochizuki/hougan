"""UI のタイマー（ui.every・ui.after）と、別スレッドの処理（ui.run_in_thread）（TimersMixin）"""

import queue
import threading

from hougan import errors
from hougan.ui.common import POLL_MS


def _report_from_thread(ui, where, exc):
    errors.report_error(ui.root, where, exc)


class TimersMixin:
    """UI のタイマー（ui.every・ui.after）と、別スレッドの処理（ui.run_in_thread）。
    UI がこれを受け継ぐ"""

    # --- タイマー -----------------------------------------------------------
    def every(self, ms, fn):
        """ms ミリ秒ごとに fn(ui) を呼ぶ。止めるための番号を返す"""
        return self._start(ms, fn, repeat=True)

    def after(self, ms, fn):
        """ms ミリ秒後に1回だけ fn(ui) を呼ぶ。止めるための番号を返す"""
        return self._start(ms, fn, repeat=False)

    def cancel(self, target):
        """タイマーを止める。every/after が返した番号か、関数を渡す
        （関数を渡すと、その関数のタイマーをすべて止める）"""
        for tid in [k for k, (fn, _) in self.timers.items() if target in (k, fn)]:
            self.root.after_cancel(self.timers.pop(tid)[1])

    def cancel_all(self):
        for tid in list(self.timers):
            self.cancel(tid)

    def _start(self, ms, fn, repeat):
        tid, self._next_tid = self._next_tid, self._next_tid + 1

        def run():
            if not repeat:
                self.timers.pop(tid, None)
            try:
                fn(self)
            except Exception as e:
                # 繰り返しのタイマーは止める（毎回ダイアログが出続けないように）
                self.timers.pop(tid, None)
                errors.report_error(self.root, f"タイマー（{errors.name_of(fn)}）", e)
                return
            if repeat and tid in self.timers:  # fn の中で cancel されたら続けない
                self.timers[tid][1] = self.root.after(ms, run)

        self.timers[tid] = [fn, self.root.after(ms, run)]
        return tid

    # --- 重い処理（別スレッド） ---------------------------------------------
    # Tk の部品は画面側のスレッドからしか触れないので、別スレッドからは
    # キューに依頼を積み、画面側で POLL_MS ごとに取り出して実行する。
    def run_in_thread(self, work, done=None):
        """work() を別スレッドで動かし、終わったら画面側で done(ui, 結果) を呼ぶ。
        work の中では ui.get / ui.set を使わない（必要な値は先に読んで渡す）。"""

        if self._stop.is_set():
            return None  # 閉じる途中には、新しい処理を始めない

        def body():
            try:
                result = work()
            except Exception as e:
                self.post(_report_from_thread, f"スレッド（{errors.name_of(work)}）", e)
                return
            finally:
                self._threads.discard(thread)
            if done:
                self.post(done, result)

        thread = threading.Thread(target=body, daemon=True)
        self._threads.add(thread)
        thread.start()
        return thread

    def post(self, fn, *args):
        """どのスレッドからでも呼べる。画面側で fn(ui, *args) を呼ぶ（進み具合の表示など）"""
        self._posted.put((fn, args))

    def _poll(self):
        while True:
            try:
                fn, args = self._posted.get_nowait()
            except queue.Empty:
                break
            self._call(fn, *args)
        self._poll_id = self.root.after(POLL_MS, self._poll)
