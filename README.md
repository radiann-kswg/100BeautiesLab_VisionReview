# 100BeautiesLab_VisionReview

GeneratorsAI と ShapeChangerAI が使う画像検査の共通 Python パッケージ。合同の識別要素検査、左右修正の比較、清書の採否、画像に見える個数の計測、清書に渡すラフの作風の採点（`style`）を置く。各リポジトリから Vision 関数を渡す。API 接続、作品データ、形状ごとの検査条件、実行ログは各リポジトリが管理する。

尾の計測では房状・分節・編み束の末端を扱い、遮蔽などで先端か判別できない箇所は `unclear_tails` に記録する。
合同の個体別結果は全体の `tail_tips` の内訳。`compare_measurement_prompts` は、固定した旧版と現行の計測文を同じ画像・Vision で比較する。
個体別の評価では各応答の画面位置を目視ラベルに対応づけ、個体別の不足・余分を記録する。
比較用サンプルの `expected_tail_tips` には、画像を目視して確認できた尾の先端の総数を整数で指定する（遮蔽などで判別できない先端は含めない）。

開発時は `python -m pip install -e .` でインストールし、`python -m unittest discover -s tests` で確認する。利用側の依存は公開コミットの SHA に固定する。

合同の検査、左右の処理、清書の採否、数え上げは GeneratorsAI および ShapeChangerAI の既存実装に基づく。著作権は RadianN_kswg（ラジアン / 柏木主税）に帰属。ライセンスは [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/)。
