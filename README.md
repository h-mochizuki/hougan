# 方眼GUI（gridgui）

方眼紙に部品を置いてGUIを作るエディタと、作ったGUIを動かす実行側です。Python標準ライブラリ(tkinter)だけで動きます。

## 準備
- Windows: python.org の Python を入れる（tkinter 同梱）
- Linux / WSL2:  `sudo apt update && sudo apt install -y python3 python3-tk`
  - WSL2 は Windows 11（または WSLg 対応の Windows 10）なら、そのままウィンドウが出ます
  - 日本語が文字化け（□ 表示）する場合は、日本語フォントを入れる: `sudo apt install -y fonts-noto-cjk`

## 使い方
```
python3 editor.py sample.json     # エディタ（ファイル名は省略可）
python3 runner.py sample.json     # 実行だけする（エディタの F5 でも同じ）
```
Windows では `python` または `py` を使ってください。

### エディタの操作
1. 左の一覧から部品を選び、方眼をクリック（最小サイズで配置）かドラッグ（大きさ指定）
2. 「▶ 選択・移動」で、部品をドラッグ移動／右下の赤い■で大きさ変更／矢印キーで1マス移動
3. 右の欄で id・文字・位置・大きさを数字で直せる（最小サイズ未満・重なり・範囲外は拒否）
4. パネル／タブはダブルクリックで中身を編集（「↑ 上の階層へ」で戻る）。中身の大きさが枠より大きいと、実行時にスクロールバーが出る
5. Ctrl+Z 元に戻す / Delete 削除 / Ctrl+S 保存 / F5 実行

### 動作をつける
`<レイアウト名>_handlers.py`（または handlers.py）に `def on_<部品id>(ui):` を書くと、ボタン等の操作で呼ばれます。
`ui.get("id")` / `ui.set("id", 値)` / `ui.set_items("id", [...])`。例は sample_handlers.py。

## 部品と最小サイズ（横×縦マス）
ラベル1×1 / ボタン2×1 / 入力欄3×1 / 表示欄3×1 / チェック2×1 / 選択肢3×1 / リスト3×3 / 複数行入力4×3 / 進捗バー3×1 / パネル3×3 / タブ4×4
