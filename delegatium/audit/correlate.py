"""关联分析：按会话聚合授权结果，回答「这个会话在干什么」。

用途：
  * 同一会话里出现多次 DENY/ASK → 说明有 agent 在试错 / 试探
  * 同一 chain_digest 被多个 actor 使用 → 链被共享（可疑）
  * 同一会话跨不同 subject → 身份漂移
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..contract.models import Decision, Request


@dataclass
class SessionSummary:
    session: str = ""
    total: int = 0
    allowed: int = 0
    denied: int = 0
    asked: int = 0
    errored: int = 0
    actors: Tuple[str, ...] = ()
    chains: Tuple[str, ...] = ()
    deny_reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session": self.session, "total": self.total,
            "allowed": self.allowed, "denied": self.denied,
            "asked": self.asked, "errored": self.errored,
            "actors": list(self.actors), "chains": list(self.chains),
            "deny_reasons": list(self.deny_reasons),
        }

    def suspicious(self) -> bool:
        """可疑：多次拒绝 / 多身份 / 多链。"""
        return (self.denied >= 3 or len(self.actors) > 1
                or len(self.chains) > 1)


class Correlator:
    def __init__(self) -> None:
        self._by_session: Dict[str, Dict[str, Any]] = {}

    def add(self, req: Request, dec: Decision) -> None:
        s = self._by_session.setdefault(req.session, {
            "total": 0, "allowed": 0, "denied": 0, "asked": 0,
            "errored": 0, "actors": set(), "chains": set(),
            "deny_reasons": []})
        s["total"] += 1
        v = dec.verdict
        if v == "allow":
            s["allowed"] += 1
        elif v == "deny":
            s["denied"] += 1
            s["deny_reasons"].append(dec.reasons[0] if dec.reasons else "")
        elif v == "ask":
            s["asked"] += 1
        else:
            s["errored"] += 1
        if req.actor:
            s["actors"].add(req.actor)
        if dec.chain_digest:
            s["chains"].add(dec.chain_digest)

    def summary(self, session: str) -> Optional[SessionSummary]:
        s = self._by_session.get(session)
        if s is None:
            return None
        return SessionSummary(
            session=session, total=s["total"], allowed=s["allowed"],
            denied=s["denied"], asked=s["asked"], errored=s["errored"],
            actors=tuple(sorted(s["actors"])),
            chains=tuple(sorted(s["chains"])),
            deny_reasons=list(s["deny_reasons"]))

    def sessions(self) -> List[str]:
        return sorted(self._by_session)

    def summaries(self) -> List[SessionSummary]:
        return [self.summary(x) for x in self.sessions()]
