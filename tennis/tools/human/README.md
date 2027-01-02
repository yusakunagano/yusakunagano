# 選手の体と服（models/human.js）の作り方

試合で使う体・服・手は、MakeHuman の人体データから作った3Dデータ。MakeHuman の基本メッシュ・変形データ・骨格は CC0（権利放棄）で公開されている。

必要なもの：Python 3.11、`bpy`、`numpy`、`scipy`、`Pillow`、MakeHuman（mpfb2）の `3dobjs`、`targets`、`rigs`、`mesh_metadata`。

このフォルダで、データの場所と作業用フォルダを環境変数で渡して順に実行する。

1. `python3 dress.py male`、`python3 dress.py female` … 体型を合わせ、布のシミュレーションで服を着せる
2. `python3 post.py male`、`python3 post.py female` … 服の下に隠れる肌を除き、骨への重みを付けて小さくまとめる
3. `python3 hand.py` … ラケットを握る手を作る
4. `python3 bundle.py` … 3つをまとめて `models/human.js` に書き出す

5. `python3 crowd.py` … 観客の絵（座る・拍手・立つなど8姿勢、頭8種）を描いて `models/crowd.js` に書き出す
6. `python3 staff.py` … 主審・線審・ボールパーソンを `models/staff.js` に書き出す

5と6は1が済んでいれば単独で実行できる。

環境変数：`MPFB2`（MakeHuman データ）、`WORK`（途中のファイル）。

| ファイル | 内容 |
| --- | --- |
| human.py、joints.py、fit.py | 基本の人体、関節の位置、選手の体型への調整 |
| cloth.py、dress.py | 型紙と布の計算、シャツ・パンツ・スカート |
| post.py、hand.py、bundle.py | 仕上げ、手、書き出し |
| crowd.py、staff.py | 観客の絵、コートのまわりの人 |
| look.py | 確認用の画像 |

## 選手の頭（models/face.js）

`MPFB2=<mpfb2>/src/mpfb/data python3 head.py` が、MakeHuman（CC0）の頭の形と表情の変形を選手ごとに書き出します。
顔立ちの調整は `head.py` の `LOOK`、髪型は `graphics/face.js` の `HAIR_CUTS` にあります。
