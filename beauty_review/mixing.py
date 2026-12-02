"""Shared prompt and response validation for joint identity inspection."""


def mixing_prompt(listed: str, count: int, *, has_colour_basis: bool) -> str:
    palette = (
        "- 2 枚目以降は各キャラクターの単体レンダー（配色の基準）。1 枚目の検査対象で、髪・肌・瞳・耳・尾・"
        "衣装・首輪・番号の色相が対応する基準と明らかに違う場合は、mixed に"
        "「配色: <名前> の <部位> が <検査対象での色>（基準は <色>）」と入れる。\n"
        "- 明るさ・彩度・陰影・光・素材・形状の違い、基準に無い部位、閉眼や遮蔽で見えない部位は指摘しない。\n"
        if has_colour_basis else ""
    )
    return (
        f"この画像には、次の {count} 体のキャラクターが 1 体ずつ描かれているはずです。\n"
        f"[キャラクターと識別要素]\n{listed}\n\n"
        "[検査のしかた]\n"
        "- あるキャラクターの番号・名前の表記・ラベル・タグ・首輪・紋章・髪飾り・固有の衣装や装飾が、"
        "別のキャラクターや画面に一部だけ登場する別人にも描かれていれば、"
        "mixed に「<描かれている側の名前> に <持ち主の名前> の <要素>」の形で入れる。\n"
        f"- 対象のキャラクターが {count} 体でなければ、mixed に"
        f"「体数: <何体いるか>。{count} 体を描く」と入れる。背景の人物は対象の体数に含めない。\n"
        "- 設定のうえで両方が持つ特徴（同じ種族の耳、同じ色の髪など）や、依頼された形状の違いは入れない。\n"
        + palette
        + '次の JSON を返してください。問題が無ければ空配列: {"mixed": []}'
    )


def mixed_issues(answer: object) -> list[str]:
    found = answer.get("mixed") if isinstance(answer, dict) else None
    if not isinstance(found, list) or not all(isinstance(item, str) for item in found):
        raise ValueError("取り違えの検査の答えに mixed（文字列の配列）がありません")
    return [item for item in found if item]
