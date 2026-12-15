"""grow.json 用の動作（伸びる列・行の見本）。

この画面は「伸びる列」が 6、「伸びる行」が 4 なので、ウインドウを広げると
  - 絞り込みの入力欄・一覧・下の表示欄が伸びる（列 6 / 行 4 をまたいでいる）
  - 右の「クリア」「閉じる」は右へ、下の表示欄と「閉じる」は下へずれる
エディタで開くと、伸びる列は薄い青、伸びる行は薄い緑で塗られている。
"""

PREFECTURES = (
    "北海道,青森県,岩手県,宮城県,秋田県,山形県,福島県,茨城県,栃木県,群馬県,埼玉県,千葉県,"
    "東京都,神奈川県,新潟県,富山県,石川県,福井県,山梨県,長野県,岐阜県,静岡県,愛知県,三重県,"
    "滋賀県,京都府,大阪府,兵庫県,奈良県,和歌山県,鳥取県,島根県,岡山県,広島県,山口県,徳島県,"
    "香川県,愛媛県,高知県,福岡県,佐賀県,長崎県,熊本県,大分県,宮崎県,鹿児島県,沖縄県"
).split(",")


def matching(word):
    """word を含む都道府県（word が空なら全部）"""
    return [p for p in PREFECTURES if word in p]


def refresh(ui):
    found = matching(ui.get("q").strip())
    ui.set_items("items", found)
    ui.set("status", f"{len(found)} 件（ウインドウの端をドラッグして広げられます）")


def startup(ui):
    refresh(ui)


def on_q_change(ui):
    refresh(ui)


def on_clear(ui):
    ui.set("q", "")  # ui.set では on_q_change は呼ばれないので、自分で並べ直す
    refresh(ui)


def on_items(ui):
    ui.set("status", f"{ui.get('items')} を選びました")


def on_close(ui):
    ui.close()
