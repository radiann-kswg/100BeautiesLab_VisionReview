from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field


@dataclass
class FinalReview:
    reasons: list[str] = field(default_factory=list)
    details: list[str] = field(default_factory=list)
    counts: Counter[tuple[str, str]] = field(default_factory=Counter)
    complete: bool = True
    side_reasons: list[str] = field(default_factory=list)

    def add(self, subject: str, category: str, issue: str) -> None:
        self.reasons.append(f"{subject}: {issue}" if subject else issue)
        self.counts[subject, category] += 1
        if category == "左右反転":
            self.side_reasons.append(self.reasons[-1])

    def improves(self, original: FinalReview) -> bool:
        # 57 の真球では、手足の指摘が減ったやり直しで両袖に番号が増えた。
        return (self.complete and len(self.reasons) < len(original.reasons)
                and self.counts <= original.counts)
