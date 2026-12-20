# 開発

## ファイル構成

```
src/hougan/    本体
  cli.py         コマンド hougan（edit / run）の入り口
  core.py        レイアウトデータの扱い（読み書き・検査・ひな形づくり・伸びる列と行・倍率の計算）
  widget_types.py  部品の種類の登録表（組み込みの部品の宣言。core の WIDGET_TYPES などはここから作る。
                 作る関数は widgets/build.py の make_<種類>、ui.get / ui.set は widgets/value.py。
                 部品の種類を足すときは、宣言を 1 つ書いてこの 2 つに関数を足す。
                 設計は docs/design-extensions.md）
  editor/        エディタ
    grid.py        方眼の色などの決まり（描くのは ui/editor_draw.py）
    model.py       編集の決まりごと（元に戻す・ドラッグ中の枠・入力の検査など。tkinter 不要）
    move_handlers.py  パネルを別のファイルに分けるとき、中の部品の動作を移す（tkinter 不要）
    ui/            hougan で作ったエディタ（hougan edit の標準。画面 editor.json、動作 editor_handlers.py
                   （起動とメニュー。方眼のマウスとキーは editor_grid_handlers.py、ほかは editor_side.py・editor_menu_*.py・
                   editor_common.py に分け、editor_handlers.py で import して並べる。分担はその冒頭）、
                   編集の状態 editor_state.py（役割ごとに editor_mouse.py などに分けてある。分担は
                   editor_state.py の冒頭）、方眼を描く editor_draw.py、ダイアログ
                   menu_dialog・check_dialog）。方眼・左の部品の一覧・右の欄は、パネルに埋め込んだ別のファイル
                   （パーツ）: editor_grid・editor_palette・editor_props・editor_columns・editor_inner・
                   editor_panel。
                   パーツの handlers は、決める処理（editor_side.py の <パーツの種類>_<名前>）を呼ぶだけ。
                   ui.emit は使わず、editor_common.host でエディタの画面を見つけて直接呼ぶ。アプリが自分のエディタを組むための入口は editor/kit.py。
                   ファイルどうしは hougan.editor.ui.<名前> で読み合う
                   （handlers のフォルダからの名前 editor_common などでは読まない）。
                   エディタの画面そのものを直すときは
                   uv run hougan edit src/hougan/editor/ui/editor.json
  runner.py      実行側の入り口（screen / ui / widgets / errors に分かれている。分担は runner.py の冒頭）
  embed.py       既存の tkinter アプリに画面を出す入り口
examples/      サンプル。目的ごとの分類に分け、<分類>/<名前>/<名前>.json とその動作 <名前>_handlers.py を置く
               （一覧と見る順は examples/README.md）
docs/          ドキュメント
tests/         テスト
tools/         補助スクリプト（WSLg の日本語入力の設定、リリースページの本文づくり、画面の画像を撮る・その記録）
```

## テストと静的チェック

```bash
uv run pytest -n auto -m "not window"  # テスト（ウィンドウを出さないもの。CPU の数だけ並べて流す）
uv run pytest -m window                # ウィンドウを出すテスト（並べずに流す）
uv run ruff check .                    # 静的チェック
uv run ruff format .                   # コードの整形（README などの Markdown は対象外）
```

- 画面が無い環境では、画面を使うテストはスキップする
- 印 `window` は、ウィンドウを画面に出す・フォーカスを取る・本物のクリップボードを使うテストに付ける。
  並べて流すと、ほかのテストとフォーカスやクリップボードを取り合うので、CI でも並べずに流している。
  新しくそういうテストを足すときは `@pytest.mark.window` を付ける。付け忘れ・付けすぎは
  `tests/test_window_marks.py` が見つける（`deiconify`・`focus_force`・`copy_text` などを呼ぶかで見分ける）

- テストでは 1 マスの倍率を 1 に固定している（`tests/conftest.py`）。画面の DPI によって結果が変わらないようにするため
- 環境変数 `HOUGAN_TEST_NEED_DISPLAY=1` を付けると、画面を作れないテストをスキップせず失敗にする

テストの中にはウィンドウを開くものがあります。Linux（WSL を含む）では、仮想の画面 Xvfb が入っていれば、
テストの始めに自動で起動してそちらに出すので、今の画面にはウィンドウが出ません。
Xvfb は次で入れます（入っていなければ、ウィンドウが一瞬ずつ画面に出ます）。

```bash
sudo apt install xvfb
```

- どの画面を使ったかは、`uv run pytest` の最初の行（`-q` を付けないとき）に出る
- テスト中のウィンドウを見て確かめたいときは、環境変数 `HOUGAN_TEST_SHOW=1` を付ける
- Windows と macOS では Xvfb を使わないので、ウィンドウが画面に出る

手元で別の版のテストをするときは、いつもの `.venv` を変えないよう、別の場所に環境を作ります。

```bash
UV_PROJECT_ENVIRONMENT=/tmp/venv311 uv run --managed-python --python 3.11 pytest -n auto -m "not window"
```

## 画面の画像

README・チュートリアル・サンプルの一覧に載せている画面の画像（`docs/images/`）は、`tools/screenshots.py` で撮ります。
サンプルの画面やエディタの見た目を変えたら撮り直して、画像も一緒にコミットします。

```bash
sudo apt-get install -y xvfb fonts-noto-cjk    # 仮想の画面と日本語のフォント（Ubuntu・WSL2）
xvfb-run -a -s "-screen 0 1600x1200x24 -dpi 96" \
    uv run --with pillow python tools/screenshots.py          # 全部撮る
xvfb-run -a -s "-screen 0 1600x1200x24 -dpi 96" \
    uv run --with pillow python tools/screenshots.py calc todo  # 名前を並べると、それだけ
```

- 画面は仮想の画面（Xvfb）に出るので、手元の画面には何も出ません。Pillow は撮るときだけ使い、開発の依存には入れていません
- サンプルは一時フォルダにコピーして開き、入力したりボタンを押したりして、見せたい様子にしてから撮ります。
  どんな様子にするかは、`tools/screenshots.py` のサンプルの名前と同じ関数に書いてあります
- 1 マスの倍率は 1、DPI は 96 に固めているので、同じ画面なら何度撮っても同じ画像になります
- Xvfb にはウィンドウのタイトルバーが無いので、タイトルバーと枠は Pillow で描き足しています

### 撮り直し忘れを防ぐ

撮るたびに、どのサンプルの中身から撮ったか（中身の指紋）を `docs/images/sources.json` に書きます（`tools/image_sources.py`）。
`tests/test_docs.py` が今のサンプルの指紋と比べ、サンプルを変えたのに撮り直していなければ、撮り直すコマンドを出して失敗します。

- 指紋は、見た目に関係しない変更では変わりません。JSON は並びと書式、handlers はコメント・docstring・書式を除いて比べます
- handlers の処理を変えたときは、見た目が変わらなくても知らせます。そのときは、撮り直さずに記録だけ直します
  （Xvfb も Pillow も要りません）

  ```bash
  uv run python tools/image_sources.py calc    # 名前を省くと全部
  ```

- hougan 本体（部品の見た目など）を変えたときは知らせません。見た目が変わる変更なら、全部撮り直してください

## 変更履歴

変更を main に入れるときは、`CHANGELOG.md` の「未リリース」の節に「追加」「修正」「その他」に分けて書き足します。
利用する人から見て変わること（できるようになったこと・直った不具合）を書き、テストだけの変更などは書かなくてかまいません。

## CI

main への push と pull request では、GitHub Actions（`.github/workflows/ci.yml`）で次が自動で実行されます。

- 静的チェックと整形の確認（Linux の Python 3.15 で 1 回）
- テスト: Linux は Python 3.11〜3.15 のすべて（仮想の画面 Xvfb を使う）、Windows と macOS は 3.11 と 3.15

手元に無い OS（Windows・macOS）で、main に入れる前に作業中のブランチを確かめたいときは、
ブランチを push してから手動で動かします（終わったら、GitHub のブランチは消す）。

```bash
git push origin <ブランチ>
gh workflow run ci.yml --ref <ブランチ>
gh run list --workflow ci.yml --branch <ブランチ>   # 結果を見る
git push origin --delete <ブランチ>                  # 終わったら
```

`v` で始まるタグを push したときは、`.github/workflows/release.yml` がリリースページを作ります（下の「リリース」）。

## 使っているものの更新（Dependabot）

`.github/dependabot.yml` により、Dependabot が毎週月曜に次の新しい版を確かめ、あれば更新の pull request を出します。

- GitHub Actions（`actions/checkout`・`astral-sh/setup-uv` など）
- 開発用のパッケージ（pytest・pytest-xdist・ruff。`uv.lock` を書き換える）

pull request には CI が走るので、通っていれば中身（変更点のリンク）を見てマージします。
ruff の新しい版で静的チェックや整形の決まりが変わり、CI が失敗したときは、手元で `uv run ruff check --fix .` と
`uv run ruff format .` をしてから、その pull request のブランチに直しを足します。

## リリース

版番号は `MAJOR.MINOR.PATCH` です。0.x の間は、機能を足したら MINOR（0.2.0 → 0.3.0）、
直しただけなら PATCH（0.2.0 → 0.2.1）を上げます。以下は 0.3.0 を出す例です。

1. **版番号を書き換える**: `pyproject.toml` の `version` を書き換えて、`uv lock` を実行する
   （`uv.lock` にも版番号が入っている。忘れると CI の `uv sync --locked` が失敗する）
2. **変更履歴を書く**: `CHANGELOG.md` の「未リリース」の見出しを `## 0.3.0（日付）` に変え、その上に空の「未リリース」の節を足す。
   書き漏れが無いかは、前の版からの変更（`git log --oneline v0.2.0..HEAD`）と見比べて確かめる
3. **確かめる**: `uv run pytest`。`tests/test_release.py` が、`pyproject.toml`・`uv.lock`・`CHANGELOG.md` の版がそろっているか、
   `hougan --version` が同じ版を出すか、`CHANGELOG.md` の先頭が「未リリース」の節かを確かめる
4. **main に入れる**: コミットして main に push し、CI が通るのを待つ
5. **タグを付ける**: 注釈付きタグを付けて push する

   ```bash
   git tag -a v0.3.0 -m "v0.3.0: 主な変更を一言で"
   git push origin v0.3.0
   ```

6. **リリースページを確かめる**: タグを push すると、GitHub Actions の「Release」（`.github/workflows/release.yml`）が
   次を自動で行う。終わったら、GitHub のリリースページを開いて本文と添付のファイルを確かめる
   - タグと `pyproject.toml` の版が同じか確かめる（違えば止まる）
   - `uv build` で wheel（`hougan-0.3.0-py3-none-any.whl`）と sdist（`hougan-0.3.0.tar.gz`）を作り、
     wheel を新しい環境に入れて `hougan --version` が同じ版を出すか、`hougan examples` でサンプルが入っているかを確かめる
   - `CHANGELOG.md` のその版の節にインストールの案内を足した本文で、リリースページを作り、2 つのファイルを付ける。
     本文のドキュメントへのリンク（`docs/...`）は、そのタグの GitHub の URL に書き換わる

   本文は `tools/release_notes.py` が作る。手元で `uv run python tools/release_notes.py 0.3.0` とすると、
   タグを付ける前に中身を見られる。
   Release が失敗したときや、既にあるタグにファイルを付け直したいときは、GitHub の Actions の画面で
   「Release」を選び、「Run workflow」にタグ（`v0.3.0`）を入れて動かす
   （リリースページが既にあれば、ファイルを付け直し、本文も作り直す）

7. **案内を更新する**: [インストール](install.md) にある版（`@v0.2.1` や `tags/v0.2.1.zip`、`v0.2.1`）を新しい版にする
   （`grep -n "v0\.2\.1" docs/install.md` で探せる）

タグを付けたあとに見つけた小さな直し（説明の補足など）は、タグを付け直さず、次の版に含めます。
