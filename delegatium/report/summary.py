"""摘要：把一组决策聚合为可读的 SummaryReport。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List

from ..contract.models import Decision


@dataclass
class SummaryReport:
    total: int = 0
    allowed: int = 0
    denied: int = 0
    asked: int = 0
    errored: int = 0
    top_reasons: List[str] = field(default_factory=list)
    verdicts: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"total": self.total, "allowed": self.allowed,
                "denied": self.denied, "asked": self.asked,
                "errored": self.errored,
                "top_reasons": list(self.top_reasons),
                "verdicts": dict(self.verdicts)}

    @property
    def deny_rate(self) -> float:
        return (self.denied / self.total) if self.total else 0.0


def summarize(decisions: Iterable[Decision]) -> SummaryReport:
    rep = SummaryReport()
    counts: Dict[str, int] = {}
    reasons: Dict[str, int] = {}
    for d in decisions:
        rep.total += 1
        counts[d.verdict] = counts.get(d.verdict, 0) + 1
        if d.verdict == "allow":
            rep.allowed += 1
        elif d.verdict == "deny":
            rep.denied += 1
        elif d.verdict == "ask":
            rep.asked += 1
        else:
            rep.errored += 1
        for r in d.reasons:
            reasons[r] = reasons.get(r, 0) + 1
    rep.verdicts = counts
    rep.top_reasons = [r for r, _ in sorted(reasons.items(),
                                            key=lambda kv: -kv[1])[:10]]
    return rep
