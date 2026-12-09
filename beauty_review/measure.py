from pathlib import Path

from .laterality import Vision


# 変更前の計測文（f897a76）。新旧比較のためだけに残す
_LEGACY_MEASURE_PROMPT = (
    "この画像に描かれているものを、見えているとおりに数えて答えてください。"
    "推測や、キャラクターの設定についての知識は使わないでください。\n"
    # 位置の例文を書くと、例文をそのまま写した答えになる（2026-11-26 の 57 の真球で「背もたれの右端」、
    # 書き換えた「右端の中ほど」も、8 本見える尾を「1 本（右端の中ほど）」と答えた）。例は書かない
    "- tail_tips: 動物の尾の先端を 1 本ずつ、画像の中のどこにあるかと一緒に挙げる。位置は 1 本ごとに、ほかと区別できる書き方にする（同じ書き方を繰り返さない）。先端が見えているもの"
    "だけ。尾は、根元から先端へ細くなる毛の束。髪の房・リボン・衣装の飾り・物の房飾りは尾に入れない。無ければ空配列\n"
    "- figure_count: 描かれているキャラクターの体数\n"
    "- numbers: 絵の中に描かれた数字（番号）を 1 つずつ、書かれている文字・位置・大きさと一緒に挙げる。"
    "同じ数字が 2 か所にあれば 2 件挙げる。無ければ空配列\n"
    '次の JSON だけを返してください: {"tail_tips": [{"position": ""}], "figure_count": 1, '
    '"numbers": [{"text": "", "position": "", "size": ""}]}'
)


_TAIL_LINE = (
    "- tail_tips: 動物の尾の先端を 1 本ずつ、画像の中のどこにあるかと一緒に挙げる。位置は 1 本ごとに、ほかと区別できる書き方にする（同じ書き方を繰り返さない）。先端が見えているもの"
    "だけ。尾は体の後ろから伸びる部位で、形は次のどれでもよい: 根元から先へ細くなる毛の房、節やくびれで区切られた分節尾、"
    "編んだ束や三つ編みのような編み束。1 本の根元から分かれる尾は、見える末端ごとに 1 件と数える。shape には"
    " \"房\"・\"分節\"・\"編み\"・\"不明\" のどれかを書く。"
    "髪の房・リボン・衣装の飾り・物の房飾りは尾に入れない。重なりや画面の端で先端が隠れ、尾の先かどうか判別できないものは"
    " tail_tips に入れず unclear_tails に位置と理由（\"重なり\"・\"画面外\"・\"その他\"）を挙げる。無ければ空配列\n"
)


_MEASURE_PROMPT = (
    "この画像に描かれているものを、見えているとおりに数えて答えてください。"
    "推測や、キャラクターの設定についての知識は使わないでください。\n"
    # 位置の例文を書くと、例文をそのまま写した答えになる（2026-11-26 の 57 の真球）。例は書かない
    + _TAIL_LINE
    + "- figure_count: 描かれているキャラクターの体数\n"
    "- numbers: 絵の中に描かれた数字（番号）を 1 つずつ、書かれている文字・位置・大きさと一緒に挙げる。"
    "同じ数字が 2 か所にあれば 2 件挙げる。無ければ空配列\n"
    '次の JSON だけを返してください: {"tail_tips": [{"position": "", "shape": ""}], '
    '"unclear_tails": [{"position": "", "reason": ""}], "figure_count": 1, '
    '"numbers": [{"text": "", "position": "", "size": ""}]}'
)


_JOINT_PROMPT = (
    "\n合同の場合は members も返す。見分けられるキャラクターごとに画面上の位置（他の個体と区別できる記述）、"
    "本人に見える番号の文字（見えなければ空文字）、その個体に付くと判別できる尾の先端と各位置を挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": ""}]}]。'
    "帰属が判別できない尾は全体の tail_tips にだけ挙げ、unattributed_tails にも位置と理由"
    "（\"重なり\"・\"画面外\"・\"その他\"）を挙げる。無ければ空配列。"
)


_LEGACY_JOINT_PROMPT = (
    "\n合同の場合は members も返す。見分けられるキャラクターごとに画面上の位置（他の個体と区別できる記述）、"
    "本人に見える番号の文字（見えなければ空文字）、その個体に付くと判別できる尾の先端と各位置を挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": ""}]}]。'
    "帰属が判別できない尾は全体の tail_tips にだけ挙げる。"
)

PROMPTS = {"legacy": (_LEGACY_MEASURE_PROMPT, _LEGACY_JOINT_PROMPT), "current": (_MEASURE_PROMPT, _JOINT_PROMPT)}


def measure(image: Path, vision: Vision, *, joint: bool = False, prompt: str = "current") -> dict:
    """見えている尾の先端・体数・番号を数える。尾数は観察値で、原典の本数は渡さない（照合は compare_tails）。"""
    try:
        base, joint_part = PROMPTS[prompt]
        measured = vision(base + (joint_part if joint else ""), [("数える対象の画像", image)])
        if not isinstance(measured, dict):
            raise ValueError("数えた結果が JSON オブジェクトではありません")
        figures = measured.get("figure_count")
        if not (isinstance(measured.get("tail_tips"), list) and isinstance(measured.get("numbers"), list)
                and type(figures) is int and figures >= 0):
            raise ValueError("数えた結果の項目が欠けているか型が違います")
        if joint:
            members = measured.get("members")
            if not isinstance(members, list) or not all(
                isinstance(member, dict) and isinstance(member.get("position"), str)
                and member["position"].strip() and isinstance(member.get("tail_tips"), list)
                for member in members
            ):
                raise ValueError("合同の数え上げに個体ごとの位置と尾の先端がありません")
        for key in ("unclear_tails", "unattributed_tails"):
            if not isinstance(measured.get(key, []), list):
                raise ValueError(f"{key} が配列ではありません")
        return measured
    except Exception as err:
        return {"error": str(err)}


def joint_tail_counts(measured: dict) -> list[str]:
    rows = []
    for member in measured.get("members", []):
        tips = member["tail_tips"]
        label = member["position"]
        if member.get("visible_number"):
            label += f"（見えている番号 {member['visible_number']}）"
        positions = "、".join(str(tip.get("position") or "不明") for tip in tips if isinstance(tip, dict))
        rows.append(f"{label}: 見える尾の先端 {len(tips)} 本" + (f"（{positions}）" if positions else ""))
    return rows


def _key(text) -> str:
    return str(text or "").strip()


def compare_tails(measured: dict, labels: dict[str, int]) -> dict:
    """目視ラベル（個体の番号 → 見える尾先の本数、単体は "" を鍵にする）と観察値を照合する。

    個体ごとに exact・missed（見落とし）・extra（余分）を出し、全体で帰属不明・判別不能の本数と、
    ある個体の余分と別の個体の見落としが打ち消し合う本数（取り違え）を分けて数える。
    取り違えと帰属不明を除いた見落としは、遮蔽か見落としとして missed_unexplained に残す。
    """
    if "error" in measured:
        return {"error": measured["error"]}
    members = measured.get("members")
    counts: dict[str, int] = {}
    if members is None:
        counts[""] = len(measured.get("tail_tips", []))
    else:
        for member in members:
            name = _key(member.get("visible_number"))
            counts[name] = counts.get(name, 0) + len(member.get("tail_tips", []))
    rows = {}
    for name, expected in labels.items():
        seen = counts.get(_key(name), 0)
        rows[name] = {"expected": expected, "measured": seen, "exact": seen == expected,
                      "missed": max(0, expected - seen), "extra": max(0, seen - expected)}
    unlabelled = sum(n for name, n in counts.items() if name not in {_key(k) for k in labels})
    missed = sum(r["missed"] for r in rows.values())
    extra = sum(r["extra"] for r in rows.values()) + unlabelled
    swapped = min(missed, sum(r["extra"] for r in rows.values()))
    unattributed = len(measured.get("unattributed_tails", [])) if members is not None else 0
    unclear = len(measured.get("unclear_tails", []))
    explained = min(missed - swapped, unattributed)
    return {"members": rows, "exact": sum(r["exact"] for r in rows.values()), "total": len(rows),
            "missed": missed, "extra": extra, "unlabelled_extra": unlabelled, "swapped": swapped,
            "unattributed": unattributed, "unclear": unclear,
            "missed_unexplained": missed - swapped - explained}


def compare_prompts(cases: list[tuple[Path, dict[str, int], bool]], vision: Vision) -> dict:
    """同じ画像・Vision で変更前後の計測文を走らせ、目視ラベルとの照合を並べる。"""
    result = {}
    for prompt in PROMPTS:
        rows = []
        for image, labels, joint in cases:
            rows.append({"image": str(image), **compare_tails(measure(image, vision, joint=joint, prompt=prompt), labels)})
        result[prompt] = rows
    return result
