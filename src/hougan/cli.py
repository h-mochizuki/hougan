"""コマンド hougan の入り口

  hougan --version                               版を表示する
  hougan edit [layout.json] [--old]              エディタでレイアウトを作る・直す
                                                 （--old: 前のエディタ。しばらく残す）
  hougan run layout.json [--handlers xxx.py] [--scale 1.5]
                                                 レイアウトを画面として動かす
  hougan new フォルダ [--from サンプル]          新しい画面（と handlers）を作る
  hougan examples                                サンプルの一覧を出す
  hougan examples run 名前                       サンプルを動かす
  hougan examples copy フォルダ [名前 ...]       サンプルを手元にコピーする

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
    sub = ap.add_subparsers(dest="command", required=True, metavar="{edit,run,new,examples}")

    edit = sub.add_parser("edit", help="エディタでレイアウトを作る・直す")
    edit.add_argument("layout", nargs="?", help="レイアウト（JSON）ファイル。省略すると新規")
    edit.add_argument(
        "--old",
        action="store_true",
        help="前のエディタで開く（hougan で作り直したエディタが標準。前のものもしばらく残す）",
    )
    # 標準になる前の試しの指定。今は何もしない（前からの書き方でも動くように残す）
    edit.add_argument("--new", action="store_true", help=argparse.SUPPRESS)

    run = sub.add_parser("run", help="レイアウトを画面として動かす")
    run.add_argument("layout", help="レイアウト（JSON）ファイル")
    run.add_argument("--handlers", help="handlers ファイル（省略時は <レイアウト名>_handlers.py）")
    run.add_argument(
        "--scale",
        type=_scale,
        help="1 マスの大きさの倍率（例: 1.5）。省略時は環境変数 HOUGAN_SCALE か画面の DPI から自動",
    )

    new = sub.add_parser(
        "new",
        help="新しい画面を作る",
        description="フォルダを作り、<フォルダ名>.json（画面）と"
        " <フォルダ名>_handlers.py（動作）を置く",
    )
    new.add_argument("folder", help="作るフォルダ（無いフォルダか、空のフォルダ）")
    new.add_argument(
        "--from",
        dest="source",
        metavar="サンプル",
        help="このサンプルを元にする（例: apps/calc。名前は hougan examples で出せる）",
    )

    ex = sub.add_parser(
        "examples",
        help="サンプルの一覧を出す・動かす・コピーする",
        description="何も付けなければ、サンプルの一覧を出す",
    )
    ex_sub = ex.add_subparsers(dest="action", metavar="{run,copy}")
    ex_run = ex_sub.add_parser("run", help="サンプルを動かす（一時フォルダにコピーして動かす）")
    ex_run.add_argument("name", help="サンプルの名前（例: calc か apps/calc）")
    ex_run.add_argument("--scale", type=_scale, help="1 マスの大きさの倍率（例: 1.5）")
    ex_copy = ex_sub.add_parser(
        "copy",
        help="サンプルを手元にコピーする",
        description="<フォルダ>/<分類>/<名前>/ にコピーする。名前を省くと全部。"
        "もうあるものは上書きしない",
    )
    ex_copy.add_argument("dest", help="コピー先のフォルダ")
    ex_copy.add_argument("names", nargs="*", help="サンプルの名前（例: calc apps/memo）")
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

        if args.old:
            editor.open_editor(args.layout)
        else:
            editor.open_new_editor(args.layout)
    elif args.command in ("new", "examples"):
        from hougan import samples

        try:
            if args.command == "new":
                run_new(args)
            else:
                run_examples(args)
        except samples.SampleError as e:
            sys.exit(f"hougan {args.command}: {e}")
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


def run_new(args):
    from hougan import samples

    layout = samples.new_project(args.folder, args.source)
    print(f"{layout.parent} を作りました。")
    print(f"  画面を作る:  hougan edit {layout}")
    print(f"  動かす:      hougan run {layout}")


def run_examples(args):
    import shutil
    import tempfile

    from hougan import runner, samples

    if args.action is None:
        print(samples.format_list())
    elif args.action == "copy":
        for folder in samples.copy_examples(args.dest, args.names):
            print(f"コピーしました: {folder}")
    else:
        # インストール先を書き換えないよう（ToDo 帳はデータを保存する）、
        # 一時フォルダにコピーして動かす
        rel, _ = samples.find_example(args.name)
        tmp = tempfile.mkdtemp(prefix="hougan-")
        try:
            [folder] = samples.copy_examples(tmp, [rel])
            runner.run(str(folder / f"{folder.name}.json"), scale=args.scale)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
