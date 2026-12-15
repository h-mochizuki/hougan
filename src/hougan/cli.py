"""コマンド hougan の入り口

  hougan --version                               版を表示する
  hougan edit [layout.json]                      エディタでレイアウトを作る・直す
  hougan run layout.json [--handlers xxx.py] [--scale 1.5]
                                                 レイアウトを画面として動かす

python -m hougan ... でも同じ。
"""

import argparse
import sys


def _scale(text):
    from hougan import core

    try:
        scale = core.parse_scale(text)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"倍率は 0 より大きく 10 以下の数か auto にしてください: {text}"
        ) from None
    return scale


def build_parser():
    ap = argparse.ArgumentParser(
        prog="hougan",
        description="方眼GUI: 方眼紙に部品を並べて画面を作り、Python で動作をつけて動かす",
    )
    from hougan import __version__

    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True, metavar="{edit,run}")

    edit = sub.add_parser("edit", help="エディタでレイアウトを作る・直す")
    edit.add_argument("layout", nargs="?", help="レイアウト（JSON）ファイル。省略すると新規")

    run = sub.add_parser("run", help="レイアウトを画面として動かす")
    run.add_argument("layout", help="レイアウト（JSON）ファイル")
    run.add_argument("--handlers", help="handlers ファイル（省略時は <レイアウト名>_handlers.py）")
    run.add_argument(
        "--scale",
        type=_scale,
        help="1 マスの大きさの倍率（例: 1.5）。省略時は環境変数 HOUGAN_SCALE か画面の DPI から自動",
    )
    return ap


def use_utf8_output():
    """標準出力・標準エラーが UTF-8 でなければ UTF-8 にする。
    Windows の Python 3.14 以前は、出力をパイプやファイルに向けると cp1252 などになり、
    日本語のヘルプや警告を書けずに落ちるため（Python 3.15 からは UTF-8 が既定）"""
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if encoding != "utf8" and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def main(argv=None):
    use_utf8_output()
    args = build_parser().parse_args(argv)
    # 使う側だけ読み込む（tkinter の準備などを、要らないコマンドでしないため）
    if args.command == "edit":
        from hougan import editor

        editor.open_editor(args.layout)
    else:
        import json

        from hougan import runner

        try:
            runner.run(args.layout, args.handlers, scale=args.scale)
        except FileNotFoundError as e:
            sys.exit(f"hougan run: ファイルが見つかりません: {e.filename}")
        except json.JSONDecodeError as e:
            sys.exit(
                f"hougan run: {args.layout} を JSON として読めません（{e.lineno} 行目: {e.msg}）"
            )
