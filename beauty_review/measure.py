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

_MEASURE_PROMPT = (
    "この画像に描かれているものを、見えているとおりに数えて答えてください。"
    "推測や、キャラクターの設定についての知識は使わないでください。\n"
    "- tail_tips: 尾の末端を 1 本ずつ、画像の中の位置と一緒に挙げる。対象は次を含む。"
    "房状の尾（毛束）、分節尾（節が連なる尾）、編み束（編み込み状の束の尾）。"
    "先端が画像内で視認できるものだけを数える。髪の房・リボン・衣装の飾り・物の房飾りは尾に入れない。"
    "重なり・遮蔽・画面外で個体帰属が判別できない末端も、見えている限り tail_tips に挙げる。"
    "各要素は {\"position\": \"\", \"reason\": \"\"} とし、reason は任意。判別不能なら overlap / occlusion / offscreen などを書く。"
    "無ければ空配列\n"
    "- figure_count: 描かれているキャラクターの体数\n"
    "- numbers: 絵の中に描かれた数字（番号）を 1 つずつ、書かれている文字・位置・大きさと一緒に挙げる。"
    "同じ数字が 2 か所にあれば 2 件挙げる。無ければ空配列\n"
    '次の JSON だけを返してください: {"tail_tips": [{"position": "", "reason": ""}], "figure_count": 1, '
    '"numbers": [{"text": "", "position": "", "size": ""}]}'
)


_JOINT_PROMPT = (
    "\n合同の場合は members も返す。見分けられるキャラクターごとに画面上の位置（他の個体と区別できる記述）、"
    "本人に見える番号の文字（見えなければ空文字）、その個体に付くと判別できる尾の先端と各位置を挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": "", "reason": ""}]}]。'
    "帰属が判別できない尾は全体の tail_tips にだけ挙げる。"
    "個体間で取り違えず、取り違えが疑わしい場合は members へ無理に入れず全体 tail_tips に残す。"
)


def _measure_with_prompt(image: Path, vision: Vision, prompt: str, *, joint: bool = False) -> dict:
    try:
        measured = vision(prompt + (_JOINT_PROMPT if joint else ""), [("数える対象の画像", image)])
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
        return measured
    except Exception as err:
        return {"error": str(err)}


def measure(image: Path, vision: Vision, *, joint: bool = False) -> dict:
    return _measure_with_prompt(image, vision, _MEASURE_PROMPT, joint=joint)


def _measure_legacy(image: Path, vision: Vision, *, joint: bool = False) -> dict:
    return _measure_with_prompt(image, vision, _LEGACY_MEASURE_PROMPT, joint=joint)


def _member_key(member: dict, index: int) -> str:
    number = member.get("visible_number")
    if isinstance(number, str) and number.strip():
        return number.strip()
    position = member.get("position")
    if isinstance(position, str) and position.strip():
        return position.strip()
    return f"member#{index + 1}"


def _member_tail_counts(measured: dict) -> dict[str, int]:
    counts: dict[str, int] = {}
    for index, member in enumerate(measured.get("members", [])):
        if not isinstance(member, dict):
            continue
        tips = member.get("tail_tips")
        if not isinstance(tips, list):
            continue
        counts[_member_key(member, index)] = len(tips)
    return counts


def _measurement_metrics(measured: dict, expected_total: int, expected_member_counts: dict[str, int] | None = None) -> dict:
    if "error" in measured:
        return {"error": measured["error"]}
    observed_total = len(measured.get("tail_tips", [])) + sum(_member_tail_counts(measured).values())
    missed = max(expected_total - observed_total, 0)
    extra = max(observed_total - expected_total, 0)
    unassigned = len(measured.get("tail_tips", [])) if isinstance(measured.get("members"), list) else 0
    result = {
        "expected_total": expected_total,
        "observed_total": observed_total,
        "exact_count": observed_total == expected_total,
        "missed": missed,
        "extra": extra,
        "unassigned": unassigned,
    }
    if expected_member_counts is None:
        result["misattributed"] = 0
        result["exact_match"] = result["exact_count"] and unassigned == 0
        return result
    observed_member_counts = _member_tail_counts(measured)
    missing_by_member = {
        key: expected - observed_member_counts.get(key, 0)
        for key, expected in expected_member_counts.items()
        if expected > observed_member_counts.get(key, 0)
    }
    extra_by_member = {
        key: observed - expected_member_counts.get(key, 0)
        for key, observed in observed_member_counts.items()
        if observed > expected_member_counts.get(key, 0)
    }
    misattributed = min(sum(missing_by_member.values()), sum(extra_by_member.values()))
    result["expected_member_counts"] = expected_member_counts
    result["observed_member_counts"] = observed_member_counts
    result["member_missed"] = missing_by_member
    result["member_extra"] = extra_by_member
    result["misattributed"] = misattributed
    result["exact_match"] = result["exact_count"] and unassigned == 0 and not missing_by_member and not extra_by_member
    return result


def compare_measurement_prompts(samples: list[dict], vision: Vision, *, joint: bool = False) -> list[dict]:
    comparisons: list[dict] = []
    for sample in samples:
        image = sample["image"]
        expected_total = sample["expected_tail_tips"]
        expected_member_counts = sample.get("expected_member_counts")
        legacy = _measure_legacy(image, vision, joint=joint)
        current = measure(image, vision, joint=joint)
        comparisons.append({
            "image": str(image),
            "legacy": legacy,
            "current": current,
            "legacy_metrics": _measurement_metrics(legacy, expected_total, expected_member_counts),
            "current_metrics": _measurement_metrics(current, expected_total, expected_member_counts),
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
