from pathlib import Path

from .laterality import Vision


_MEASURE_PROMPT = (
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


_JOINT_PROMPT = (
    "\n合同の場合は members も返す。見分けられるキャラクターごとに画面上の位置（他の個体と区別できる記述）、"
    "本人に見える番号の文字（見えなければ空文字）、その個体に付くと判別できる尾の先端と各位置を挙げる。"
    ' 形式は "members": [{"position": "", "visible_number": "", "tail_tips": [{"position": ""}]}]。'
    "帰属が判別できない尾は全体の tail_tips にだけ挙げる。"
)


def measure(image: Path, vision: Vision, *, joint: bool = False) -> dict:
    try:
        measured = vision(_MEASURE_PROMPT + (_JOINT_PROMPT if joint else ""), [("数える対象の画像", image)])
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
