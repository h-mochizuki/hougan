# hougan の開発ルール

## 変更の進め方

- 「コミットして main にマージして push して」と依頼されたら、作業ブランチにコミットし、`main` へ `--ff-only` でマージして push する。PR は作らない。終わったら作業ブランチを削除する。
- `examples/` は、ユーザーがエディタで試して保存していることがある。自分が変えていない差分は、コミットに含めない。
- 利用する人から見て変わることは、`CHANGELOG.md` の「未リリース」の節に書く。
- コミットメッセージと文書は日本語で書く。公開リポジトリなので、個人の環境だけの設定や手順は書かない。

## 設計の方針

- 依存パッケージを増やさない（tkinter だけで動かす）。
- 動画や帳票などの機能は hougan に足さず、hougan を使う別のアプリで作る。hougan には、そのための拡張ポイントだけを用意する。

## テスト

```bash
uv run pytest -n auto -m "not window"
xvfb-run -a -s "-screen 0 1600x1200x24" uv run pytest -m window
uv run ruff check .
uv run ruff format --check .
```

- ユーザーの画面にウィンドウやダイアログを出さない。画面を使う確認は `xvfb-run` の中で行う。
- テストで本物のダイアログやモーダルを開かない（閉じられるのを待って止まる）。差し替え方は `tests/test_parts.py` と `tests/test_editor_ui.py` に合わせる。
- テストの画像は `examples/` のものを使い、`PhotoImage.write` で PNG を作らない（Windows の CI で落ちることがある）。
- 画像のファイルは、`file=` で Tk に渡さず、`hougan.widgets.load_photo` で読む。
- CI は Python 3.11〜3.15 と、Linux・Windows・macOS で動く。`ast.dump` のように版で変わる出力を、記録や比較に使わない。

## 参照先

| 知りたいこと | 文書 |
|---|---|
| ファイル構成、テスト、画面の画像、CI、リリース | [docs/development.md](docs/development.md) |
| 拡張ポイントの設計と決めたこと | [docs/design-extensions.md](docs/design-extensions.md) |
