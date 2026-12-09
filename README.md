# 100BeautiesLab_VisionReview

GeneratorsAI と ShapeChangerAI が使う画像検査の共通 Python パッケージ。合同の識別要素検査、左右修正の比較、清書の採否、画像に見える個数の計測、清書に渡すラフの作風の採点（`style`）を置く。各リポジトリから Vision 関数を渡す。API 接続、作品データ、形状ごとの検査条件、実行ログは各リポジトリが管理する。

計測（`measure`）の尾は房状・分節尾・編み束を見える末端ごとに観察値として数え、判別できない先端は `unclear_tails`、合同で帰属が判別できない先端は `unattributed_tails` に分ける。原典の本数は計測文に渡さない。目視ラベルとの照合は `compare_tails`、変更前後の計測文の比較は `compare_prompts`（同じ画像と Vision で `legacy` と `current` を走らせる）で行い、完全一致・見落とし・余分・取り違え・帰属不明を記録する。尾数を清書の自動採否に使うかは比較結果を見て判断する。

開発時は `python -m pip install -e .` でインストールし、`python -m unittest discover -s tests` で確認する。利用側の依存は公開コミットの SHA に固定する。

合同の検査、左右の処理、清書の採否、数え上げは GeneratorsAI および ShapeChangerAI の既存実装に基づく。著作権は RadianN_kswg（ラジアン / 柏木主税）に帰属。ライセンスは [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。
