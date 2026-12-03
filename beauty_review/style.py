"""清書に渡すラフの作風を、公式画像と比べて採点する。

2026-12-02 の本番を GPT で見比べたところ、清書は公式画像ではなく参照のラフの線と塗りを写していた
（ラフの採点と清書の採点が一致）。ラフを一律に白黒にすると作風の崩れは止まるが、描き込みの手がかりも
消える。そこで、公式に近いラフだけを色付きで渡し、離れたラフは白黒にして形と構図だけを借りる。

候補は 1 回の呼び出しでまとめて採点する。1 枚ずつ採点すると、Gemini と GPT Image のラフがどれも 3 点になり
差が付かなかった（2026-12-03）。並べて比べたときは 2〜4 点に分かれた（2026-12-02）。

点は人物の描き方だけで付ける。背景や、依頼で指定した材質（箱の木目、牌の表面など）を作風の差に数えると、人物が公式に
近いラフまで減点された（2026-12-03 の Codex の検証）。点は候補の選択に使わず、色付きで渡すかどうかの判定にだけ使う。
選択で作風の点を優先すると、同じ人物が二体いるラフが繰り上がった（同じ検証）。
"""

from pathlib import Path

from .laterality import Vision

#: この点以上のラフは色付きで清書に渡す（2026-12-02 の採点では、作風が崩れたラフが 2、公式に近いラフが 4）。
#: 3 は境界で、清書の点と一対一には対応しなかった（2026-12-03）。同じラフで色付き・白黒・選別を比べるまで据え置く
STYLE_PASS = 3


def borderline(result: dict, threshold: int = STYLE_PASS) -> bool:
    """基準ちょうどの点。色付きで渡すが、清書には線と塗りを公式画像に合わせるよう念を押す。"""
    return result.get("score") == threshold


def style_prompt(count: int) -> str:
    return (
        f"最初の {count} 枚は、清書の参照に使うラフの候補（候補1〜{count}）です。それ以降は、同じキャラクターの公式画像です。\n"
        "候補ごとに、作風が公式画像にどれだけ近いかを 1〜5 の整数で採点してください（5 が同じ作風）。"
        "候補どうしも見比べ、作風の差が点に表れるように付けます。\n"
        "点は人物（キャラクター本人と身に着けた装飾）の描き方だけで付けます。\n"
        "[比べる観点] 人物の主線の色・太さ・強弱、塗り（セル影か、グラデーションや光沢か）、影の段数、目と顔の描き方、"
        "装飾と部位ごとの配色の彩度と色相、人物に写真のような質感や粒状感があるか。\n"
        "[点に入れない観点] 形・ポーズ・構図・体の比率（ラフは依頼で形を変えている）。背景と、依頼で指定した物の材質"
        "（木目・金属・布などの描き込み）。これらの差は differences に書くだけにします。\n"
        "differences の各項目は「人物:」「装飾の色:」「背景・材質:」のいずれかで始めます。\n"
        '次の JSON だけを返してください: {"candidates": [{"index": 1, "score": 1, "differences": ["人物: 公式との作風の違い"]}]}'
    )


def style_match(images: list[Path], official: list[Path], vision: Vision) -> list[dict]:
    """候補ごとに ``{"score": 1〜5, "differences": [...]}`` を返す（``images`` と同じ順）。

    公式画像が無いか、答えが読めなければ、全候補が ``{"error": ...}`` になる。
    """
    if not images:
        return []
    try:
        if not official:
            raise ValueError("比べる公式画像がありません")
        answer = vision(style_prompt(len(images)), [
            *((f"候補{index}", path) for index, path in enumerate(images, start=1)),
            *(("公式画像", path) for path in official),
        ])
        rows = answer.get("candidates") if isinstance(answer, dict) else None
        if not isinstance(rows, list):
            raise ValueError("candidates が配列ではありません")
        found: dict[int, dict] = {}
        for row in rows:
            index, score = (row.get("index"), row.get("score")) if isinstance(row, dict) else (None, None)
            differences = row.get("differences", []) if isinstance(row, dict) else None
            if type(index) is not int or type(score) is not int or not 1 <= score <= 5:
                raise ValueError("候補の index か score（1〜5 の整数）が読めません")
            if index in found:
                raise ValueError("採点された候補の番号が重複しています")
            if not isinstance(differences, list) or not all(isinstance(item, str) for item in differences):
                raise ValueError("differences が文字列の配列ではありません")
            found[index] = {"score": score, "differences": [item for item in differences if item]}
        if sorted(found) != list(range(1, len(images) + 1)):
            raise ValueError("採点された候補の番号がそろっていません")
        return [found[index] for index in range(1, len(images) + 1)]
    except Exception as err:
        return [{"error": str(err)} for _ in images]


def keeps_colour(result: dict, threshold: int = STYLE_PASS) -> bool:
    """ラフを色付きのまま清書に渡すか。採点できなかったラフは、削減前と同じく色付きで渡す。"""
    return "error" in result or result["score"] >= threshold
