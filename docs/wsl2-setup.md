# WSL2（Ubuntu）で Tkinter アプリを動かすための環境設定

方眼GUI を WSL2 + WSLg で動かすときに必要だった設定のまとめ。
確認した環境: Ubuntu 24.04 (noble) / WSL2 / uv の Python 3.15 + Tk 9.0.5 / ロケール C.UTF-8

## 1. Python と tkinter（uv）

uv で Python を入れる。uv の Python（python-build-standalone 版）は Tcl/Tk と tkinter を同梱している。

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh    # または brew install uv
uv python install                                    # 最新安定版の Python を入れる
uv run python -c "import tkinter; print(tkinter.TkVersion)"   # 9.0 などと出れば OK
```

- アプリは `uv run gridgui-editor examples/sample.json` のように起動する
- WSLg（Windows 11、または WSLg 対応の Windows 10）なら、追加設定なしでウィンドウが表示される
- 日本語入力を使うには 3-6 の `XLOCALEDIR` の設定が必須（uv の Python 固有）

## 2. 日本語フォント（文字化け対策）

症状: 日本語が □（豆腐）で表示される。原因: 日本語の字形を持つフォントが入っていない。

```bash
sudo apt install -y fonts-noto-cjk
fc-list :lang=ja | head     # Noto Sans/Serif CJK JP が出れば OK
```

- Tk の既定フォント（DejaVu Sans）に無い文字は自動で Noto CJK が使われるので、コード側の変更は不要

## 3. 日本語入力（fcitx5 + Mozc）

症状: 入力欄で日本語に切り替えられない。原因: WSLg には Windows の IME が届かないため、Linux 側に日本語入力ソフトが要る。

### 3-1. インストール

```bash
sudo apt install -y fcitx5-mozc
```

### 3-2. 入力方式に Mozc を登録

ロケールが C.UTF-8 だと Mozc が自動では登録されないので、`~/.config/fcitx5/profile` を作る
（`fcitx5-configtool` で追加しても同じ。configtool は fcitx5 が動いていないと起動しない）。

```ini
[Groups/0]
# Group Name
Name=Default
# Layout
Default Layout=jp
# Default Input Method
DefaultIM=mozc

[Groups/0/Items/0]
# Name
Name=keyboard-jp
# Layout
Layout=

[Groups/0/Items/1]
# Name
Name=mozc
# Layout
Layout=

[GroupOrder]
0=Default
```

- `Default Layout=jp` / `keyboard-jp` は日本語（JIS）配列のキーボード用。英語配列なら `us` / `keyboard-us` にする

### 3-3. Tk の XIM 用フォント別名を登録（WSLg 固有の回避策）

Tkinter は XIM（X11 の古い入力方式）しか使えない。Tk（8.6 / 9.0 とも）は XIM の準備時に X11 のコアフォント
`-*-*-*-R-Normal--14-130-75-75-*-*` を要求するが、WSLg の X サーバーには内蔵フォント数種類しか無いため
フォントセットの作成に失敗し、入力コンテキストが作られない（エラーは出ず、単に日本語に切り替わらない）。

対策として、内蔵フォントへの別名を X サーバーのフォントパスに登録する。
リポジトリの `tools/wslg_xim_font.py` がこれを行う（`~/.local/share/wslg-xim-font/` に別名定義を作り、
`/mnt/wslg/distro/...` 経由で X サーバーに追加。登録済みなら何もしない）。

- WSLg の X サーバーからは、ディストリビューションのファイルが `/mnt/wslg/distro` 以下に見える
- 登録は WSLg の再起動（`wsl --shutdown` など）で消えるので、シェル起動時に毎回実行する
- リポジトリの場所に依存させたくなければ、`~/.local/bin/` などにコピーして使う

### 3-4. シェル初期設定（~/.bashrc_mine などに書く）

```bash
# 日本語入力（fcitx5 + Mozc）: WSLg の GUI アプリで使う
export XMODIFIERS=@im=fcitx      # Tkinter（XIM）はこれを見て fcitx5 につなぐ
export GTK_IM_MODULE=fcitx
export QT_IM_MODULE=fcitx
# WSLg では wayland を無効にしないと、起動直後に fcitx5 が終了する
if ! pgrep -x fcitx5 >/dev/null; then fcitx5 -d --disable=wayland,waylandim >/dev/null 2>&1; fi
# Tk が XIM を使うのに必要なフォント別名を登録（3-3）
python3 ~/workspace/gridgui/tools/wslg_xim_font.py 2>/dev/null
# uv の Python で XIM を使えるようにする（3-6）
export XLOCALEDIR=/usr/share/X11/locale
```

### 3-5. 使い方

- 環境変数が効いたターミナル（新しく開くか `source` 後）からアプリを起動する
- 入力欄で **Ctrl+Space** で日本語入力の ON/OFF
- 変換候補の窓は入力欄から離れた位置に出ることがある（Tk の XIM 対応の仕様）。確定した文字は正しく入る

### 3-6. uv の Python で XIM を有効にする（XLOCALEDIR）

症状: fcitx5 が動いていて 3-3 も済んでいるのに、`uv run python` で起動したアプリで日本語に切り替わらない。

原因: uv が使う Python（python-build-standalone 版）は Tcl/Tk と libX11 を同梱しており、
libX11 が参照するロケール定義のパスがビルド環境のもの（`/tools/deps/share/X11/locale`）のまま埋め込まれている。
このパスは手元に存在しないため、libX11 が現在のロケールを「非対応」と判断し、Tk が入力方式（XIM）を無効にする
（`tk useinputmethods` が 0 になる）。fcitx5 側には接続すら来ない。

対策: 環境変数 `XLOCALEDIR` でシステムのロケール定義を指す（3-4 に記載済み）。

```bash
export XLOCALEDIR=/usr/share/X11/locale
```

- システムの libX11 にとってはもともとの既定値なので、常に設定しておいて害はない
- uv に限らず、python-build-standalone 版の Python を使うツール（rye など）でも同じ症状になる
- 確認方法: `uv run python -c "import tkinter as t; print(t.Tk().tk.call('tk','useinputmethods'))"` が `1` なら OK

## 4. うまくいかないとき

| 症状 | 確認すること |
|---|---|
| 日本語が □ になる | `fc-list :lang=ja` が空なら 2 をやり直す |
| Ctrl+Space で切り替わらない | `pgrep -ax fcitx5` で動いているか。止まっていれば `fcitx5 --disable=wayland,waylandim --verbose=*=4` を前景で動かしてログを見る |
| fcitx5 は動いているが切り替わらない | `echo $XMODIFIERS` が `@im=fcitx` か。3-3 のスクリプトを実行したか（WSLg 再起動後は再実行が必要） |
| fcitx5 も 3-3 も問題ないのに切り替わらない | `echo $XLOCALEDIR` が `/usr/share/X11/locale` か（3-6） |
| `fcitx5-configtool` が起動しない | fcitx5 が動いていない（上の 2 行目） |
| 記号の位置がキーボードの刻印とずれる | 3-2 の配列（jp / us）を見直す |

## 補足: この時点での実際の設定状況

- 3-1〜3-4、3-6 の設定は `~/.bashrc_mine/lib/40-wslg/41-enable-ja-input.sh` に移した（`~/.bashrc` からは削除済み）
  - fcitx5-mozc が無ければ apt でインストールし、`~/.config/fcitx5/profile` が無ければ 3-2 の内容で作る
  - 3-4 の環境変数（`XLOCALEDIR` を含む）の設定、fcitx5 の起動、フォント別名の登録をシェル起動時に行う
  - フォント別名の登録は、同じディレクトリにコピーした `wslg-xim-font.py`（`tools/wslg_xim_font.py` と同じ内容）を
    `/usr/bin/python3` で実行している
  - 有効/無効と配列（jp / us）は `~/.bashrc_mine/config/app-settings.conf` の `enable_ja_input` /
    `ja_input_keyboard_layout` で切り替える
    - ただし `ja_input_keyboard_layout` は `~/.config/fcitx5/profile` を新しく作るときだけ使われる
      （既にあれば手で調整した内容を守るため変更しない）。後から配列を変えるときは、
      `~/.config/fcitx5/profile` を消してから新しいシェルを開く（または `fcitx5-configtool` で直接変える）
- uv は `~/.bashrc_mine/lib/10-common/16-enable-uv.sh` で brew からインストールし、最新安定版の Python を入れている
- `~/.config/fcitx5/profile` は 3-2 の内容で作成済み
