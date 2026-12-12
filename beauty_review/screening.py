"""ハイブリッド運用：検品・設定照合は定額枠の Gemini チャットで行い、API は軽量な一次スクリーニングだけに使う。

API 接続・Context Caching の作成は各リポジトリが行う。設定資料と採点基準は `cacheable_context` で
毎回同じ文字列にしてキャッシュに載せ、画像は `shrink` で長辺 768px 以下にしてから送る。
"""
from __future__ import annotations

from pathlib import Path

from .laterality import Vision

SCREENING_MODEL = "gemini-3.5-flash-lite"
SCREENING_LONG_EDGE = 768
MAX_AUTO_RETRIES = 1

CHAT_REVIEW_TEMPLATE = """\
あなたはイラストの検品担当です。添付のキャラクター設定資料（テキストと参照画像）と生成画像群を照合してください。

# 設定資料
{settings}

# 画像ごとに確認すること
1. 設定との不一致（髪型・髪色・瞳・衣装・持ち物・尾や耳の本数と形）
2. 破綻（手指の本数、四肢の接続、左右の取り違え、文字や番号の崩れ）
3. 作風の不一致

# 出力
画像ごとに次の形式で答えてください。
- ファイル名: OK / NG
- NG の理由: 箇所と内容を簡潔に
- 修正プロンプト: NG の場合のみ、部分修正に使う指示文（直す箇所以外は変えないことを明記）
軽微な NG は、このチャット上で部分修正まで行ってください。
"""

SCREENING_PROMPT = """\
上の設定資料と採点基準に照らし、画像に明らかな設定違反または破綻があるかだけを判定する。
細部の好みは判定しない。JSON のみで答える: {"ok": true または false, "reason": "NG の場合のみ 40 字以内"}"""


def chat_review_prompt(settings: str) -> str:
    """チャットへ画像群と一緒に貼る標準レビュー用プロンプト。"""
    return CHAT_REVIEW_TEMPLATE.format(settings=settings.strip())


def cacheable_context(settings: str, criteria: str = "") -> str:
    """Context Caching に載せる固定部分。画像ごとに変わる内容を含めない。"""
    parts = ["# 設定資料", settings.strip()]
    if criteria.strip():
        parts += ["# 採点基準", criteria.strip()]
    return "\n".join(parts)


def shrink(image: str | Path, out: str | Path, long_edge: int = SCREENING_LONG_EDGE) -> Path:
    """長辺を long_edge 以下に縮小した複製を out に保存する。Pillow が必要。"""
    try:
        from PIL import Image
    except ImportError as err:
        raise ImportError("画像の縮小には Pillow が必要です。pip install 'beauty-review[screening]' で追加してください。") from err

    with Image.open(image) as source:
        copy = source.copy()
    copy.thumbnail((long_edge, long_edge))
    copy.save(out)
    return Path(out)


def screen(image: str | Path, vision: Vision) -> dict:
    """一次スクリーニング。設定資料はキャッシュ側にある前提で、画像と短い指示だけ送る。"""
    try:
        result = vision(SCREENING_PROMPT, [("検品対象の画像", str(image))])
    except Exception:
        result = None
    if not isinstance(result, dict) or not isinstance(result.get("ok"), bool):
        return {"ok": False, "reason": "判定不能", "error": True}
    return {"ok": result["ok"], "reason": "" if result["ok"] else str(result.get("reason", ""))[:40]}


def next_step(verdict: dict, attempts: int, max_retries: int = MAX_AUTO_RETRIES) -> str:
    """NG 後の扱い。自動再生成は max_retries 回までで、以降は手動承認（チャット検品）へ回す。"""
    if verdict.get("ok"):
        return "accept"
    if verdict.get("error") or attempts >= max_retries:
        return "manual"
    return "retry"
