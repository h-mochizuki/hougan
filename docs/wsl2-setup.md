# WSL2（Ubuntu）で Tkinter アプリを動かすための環境設定

方眼GUI を WSL2 + WSLg で動かすときに必要だった設定のまとめ。
確認した環境: Ubuntu 24.04 (noble) / WSL2 / Python 3 + Tk 8.6.14 / ロケール C.UTF-8

## 1. Python と tkinter

```bash
sudo apt update && sudo apt install -y python3 python3-tk
```

- WSLg（Windows 11、または WSLg 対応の Windows 10）なら、追加設定なしでウィンドウが表示される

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

Tkinter は XIM（X11 の古い入力方式）しか使えない。Tk は XIM の準備時に X11 のコアフォント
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
```

### 3-5. 使い方

- 環境変数が効いたターミナル（新しく開くか `source` 後）からアプリを起動する
- 入力欄で **Ctrl+Space** で日本語入力の ON/OFF
- 変換候補の窓は入力欄から離れた位置に出ることがある（Tk の XIM 対応の仕様）。確定した文字は正しく入る

## 4. うまくいかないとき

| 症状 | 確認すること |
|---|---|
| 日本語が □ になる | `fc-list :lang=ja` が空なら 2 をやり直す |
| Ctrl+Space で切り替わらない | `pgrep -ax fcitx5` で動いているか。止まっていれば `fcitx5 --disable=wayland,waylandim --verbose=*=4` を前景で動かしてログを見る |
| fcitx5 は動いているが切り替わらない | `echo $XMODIFIERS` が `@im=fcitx` か。3-3 のスクリプトを実行したか（WSLg 再起動後は再実行が必要） |
| `fcitx5-configtool` が起動しない | fcitx5 が動いていない（上の 2 行目） |
| 記号の位置がキーボードの刻印とずれる | 3-2 の配列（jp / us）を見直す |

## 補足: この時点での実際の設定状況

- `~/.bashrc` の末尾に 3-4 と同等の設定を追記済み（フォント別名は `~/.local/bin/wslg-xim-font` を呼んでいる）。
  `~/.bashrc_mine` に移す場合は、二重にならないよう `~/.bashrc` 側の該当ブロックを消す
- `~/.config/fcitx5/profile` は 3-2 の内容で作成済み
