from pathlib import Path

from .laterality import Vision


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


_LEGACY_JOINT_PROMPT = (
    "\n合同の場合は members も返す。見分けられるキャラクターごとに画面上の位置（他の個体と区別できる記述）、"
    "本人に見える番号の文字（見えなければ空文字）、その個体に付くと判別できる尾の先端と各位置を挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": ""}]}]。'
    "帰属が判別できない尾は全体の tail_tips にだけ挙げる。"
)


_MEASURE_PROMPT = (
    "画像に見えるものを数えてください。キャラクターの設定や期待本数は使わないでください。\n"
    "- tail_tips: 画像内で確認できる尾の末端を、位置とともに1つずつ全て挙げる。"
    "房状・分節・編み束を含め、途中の節の突起、髪、リボン、衣装飾り、物の房飾りを末端に数えない。"
    "同じ末端を複数回挙げない。無ければ空配列。\n"
    "- unclear_tails: 遮蔽や画面外のため先端かどうか判別できない箇所を、位置と理由とともに挙げる。"
    "ここに挙げた箇所は tail_tips に数えない。無ければ空配列。\n"
    "- figure_count: 描かれているキャラクターの体数\n"
    "- numbers: 描かれた番号を、見える文字・位置・大きさとともに1か所ずつ挙げる。無ければ空配列。\n"
    '次の JSON だけを返してください: {"tail_tips": [{"position": ""}], '
    '"unclear_tails": [{"position": "", "reason": ""}], "figure_count": 1, '
    '"numbers": [{"text": "", "position": "", "size": ""}]}'
)


_JOINT_PROMPT = (
    "\n合同の場合は members も返す。画像中で各個体を識別できる位置を書き、"
    "本人の番号は見える文字だけを記録する。どの個体に付くか確認できる末端は、"
    "全体の tail_tips と同じ位置の記述で、該当する1体の tail_tips にも挙げる。"
    "帰属が不明な末端は全体の tail_tips にだけ挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": ""}]}]。'
)


def _measure_with_prompt(image: Path, vision: Vision, prompt: str, *, joint: bool) -> dict:
    try:
        measured = vision(prompt, [("数える対象の画像", image)])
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
        if not isinstance(measured.get("unclear_tails", []), list):
            raise ValueError("unclear_tails が配列ではありません")
        return measured
    except Exception as err:
        return {"error": str(err)}


def measure(image: Path, vision: Vision, *, joint: bool = False) -> dict:
    return _measure_with_prompt(
        image, vision, _MEASURE_PROMPT + (_JOINT_PROMPT if joint else ""), joint=joint
    )


def _tip_position(tip: object) -> str:
    position = tip.get("position") if isinstance(tip, dict) else None
    return position.strip() if isinstance(position, str) else ""


def _tail_metrics(measured: dict, sample: dict, version: str, *, joint: bool) -> dict:
    if "error" in measured:
        return {"error": measured["error"]}
    observed = len(measured["tail_tips"])
    expected = sample["expected_tail_tips"]
    members = measured["members"] if joint else []
    unassigned = 0
    inconsistent = False
    if joint:
        global_positions = {_tip_position(tip) for tip in measured["tail_tips"]}
        global_positions.discard("")
        reported_assignments = [_tip_position(tip) for member in members for tip in member["tail_tips"]]
        assigned_positions = global_positions.intersection(reported_assignments)
        unassigned = observed - len(assigned_positions)
        inconsistent = (len(global_positions) != observed
                        or len(assigned_positions) != len(reported_assignments))
    result = {
        "expected_total": expected,
        "observed_total": observed,
        "exact_count": observed == expected,
        "missed": max(0, expected - observed),
        "extra": max(0, observed - expected),
        "unassigned": unassigned,
        "unclear": len(measured["unclear_tails"]) if "unclear_tails" in measured else None,
        "inconsistent_member_total": inconsistent,
    }
    expected_members = sample.get("expected_member_counts")
    if expected_members is None:
        return result

    # 比較用の目視ラベルにより、応答の画面位置を個体へ対応づける。見える番号では同定しない。
    positions = sample.get("member_positions", {}).get(version, {})
    observed_members = {}
    for member in members:
        key = positions.get(member["position"])
        if key not in expected_members or key in observed_members:
            result["member_comparison_unverified"] = True
            return result
        observed_members[key] = len(member["tail_tips"])
    if observed_members.keys() != expected_members.keys():
        result["member_comparison_unverified"] = True
        return result
    result["member_missed"] = {key: expected_members[key] - count
                               for key, count in observed_members.items() if count < expected_members[key]}
    result["member_extra"] = {key: count - expected_members[key]
                              for key, count in observed_members.items() if count > expected_members[key]}
    result["exact_match"] = (result["exact_count"] and not result["unassigned"]
                             and not result["inconsistent_member_total"]
                             and not result["member_missed"] and not result["member_extra"])
    return result


def compare_measurement_prompts(samples: list[dict], vision: Vision, *, joint: bool = False) -> list[dict]:
    """同じ画像・モデルで計測文を比較する。期待本数と目視の位置対応は集計だけに使う。"""
    for sample in samples:
        expected = sample.get("expected_tail_tips")
        if type(expected) is not int or expected < 0:
            raise ValueError("expected_tail_tips に 0 以上の整数を指定してください")

    comparisons = []
    for sample in samples:
        image = sample["image"]
        legacy = _measure_with_prompt(
            image, vision, _LEGACY_MEASURE_PROMPT + (_LEGACY_JOINT_PROMPT if joint else ""), joint=joint
        )
        current = measure(image, vision, joint=joint)
        comparisons.append({
            "image": str(image),
            "legacy": legacy,
            "current": current,
            "legacy_metrics": _tail_metrics(legacy, sample, "legacy", joint=joint),
            "current_metrics": _tail_metrics(current, sample, "current", joint=joint),
        })
    return comparisons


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
