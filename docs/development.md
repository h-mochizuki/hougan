# 開発

## ファイル構成

```
src/hougan/    本体
  cli.py         コマンド hougan（edit / run）の入り口
  core.py        レイアウトデータの扱い（読み書き・検査・ひな形づくり・伸びる列と行・倍率の計算）
  editor.py      エディタ
  runner.py      実行側の入り口（screen / ui / widgets / errors に分かれている。分担は runner.py の冒頭）
  embed.py       既存の tkinter アプリに画面を出す入り口
examples/      サンプル（sample.json とその動作 sample_handlers.py。settings / about はそこから開く画面。
               widgets.json はラジオ・数値入力・スライダーと追加のイベントの見本、
               grow.json はウィンドウを広げると伸びる画面と表の見本）
docs/          ドキュメント
tests/         テスト
tools/         環境設定用の補助スクリプト
```

## テストと静的チェック

```bash
uv run pytest          # テスト（画面が無い環境では、画面を使うテストはスキップ）
uv run ruff check .    # 静的チェック
uv run ruff format .   # コードの整形（README などの Markdown は対象外）
```

- テストでは 1 マスの倍率を 1 に固定している（`tests/conftest.py`）。画面の DPI によって結果が変わらないようにするため
- 環境変数 `HOUGAN_TEST_NEED_DISPLAY=1` を付けると、画面を作れないテストをスキップせず失敗にする

手元で別の版のテストをするときは、いつもの `.venv` を変えないよう、別の場所に環境を作ります。

```bash
UV_PROJECT_ENVIRONMENT=/tmp/venv311 uv run --managed-python --python 3.11 pytest
```

## CI

main への push と pull request では、GitHub Actions（`.github/workflows/ci.yml`）で次が自動で実行されます。

- 静的チェックと整形の確認（Linux の Python 3.15 で 1 回）
- テスト: Linux は Python 3.11〜3.15 のすべて（仮想の画面 Xvfb を使う）、Windows と macOS は 3.11 と 3.15
