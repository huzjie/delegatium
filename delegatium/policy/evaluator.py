"""策略求值器：规则 × 上下文 → 命中列表 → 合并结论。

求值顺序固定：
  1. 按 priority 降序排规则（高的先命中）
  2. 对每条规则：when 里**所有**条件键都成立才算命中（AND 语义）
  3. 命中就收集 RuleHit；verdict 用 combine 合并
  4. 没有命中 → 用 default_verdict（默认 deny，fail-closed）

为什么默认 deny：
  授权系统的未知情况必须按「不允许」处理。默认 allow 的话，
  规则文件漏写、被截断、被清空，都会变成「全放行」—— 最惨的事故。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..contract.errors import PolicyError
from ..contract.verdict import Verdict, combine
from .conditions import evaluate_condition
from .rules import PolicyRule


@dataclass(frozen=True)
class RuleHit:
    rule_id: str
    verdict: str
    priority: int
    reason: str = ""
    conditions: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "verdict": self.verdict,
                "priority": self.priority, "reason": self.reason,
                "conditions": dict(self.conditions)}


class Evaluator:
    def __init__(self, rules: Tuple[PolicyRule, ...],
                 default_verdict: str = "deny") -> None:
        self.rules = tuple(sorted(rules, key=lambda r: -r.priority))
        self.default_verdict = default_verdict

    def evaluate(self, ctx: Dict[str, Any]) -> List[RuleHit]:
        hits: List[RuleHit] = []
        for r in self.rules:
            if self._matches(r, ctx):
                hits.append(RuleHit(
                    rule_id=r.id, verdict=r.verdict, priority=r.priority,
                    reason=r.reason or r.description,
                    conditions=dict(r.when)))
        return hits

    def _matches(self, r: PolicyRule, ctx: Dict[str, Any]) -> bool:
        when = r.when or {}
        if not when:
            return False
        for k, expected in when.items():
            try:
                if not evaluate_condition(k, expected, ctx):
                    return False
            except KeyError as exc:
                raise PolicyError("规则 %s：%s" % (r.id, exc))
        return True

    def decide(self, ctx: Dict[str, Any]) -> Tuple[str, List[RuleHit]]:
        hits = self.evaluate(ctx)
        if not hits:
            return self.default_verdict, []
        verdict = combine(Verdict(h.verdict) for h in hits)
        return verdict.value, hits

    def check_consistency(self) -> List[str]:
        """自检：规则自洽（verdict 合法 / 条件键在白名单 / priority 可排序）。"""
        problems: List[str] = []
        ids = set()
        for r in self.rules:
            if r.id in ids:
                problems.append("规则 id 重复：%s" % r.id)
            ids.add(r.id)
            if r.verdict not in ("allow", "ask", "deny", "error"):
                problems.append("规则 %s verdict 非法：%s" % (r.id, r.verdict))
            for k in (r.when or {}):
                if k not in ("any", "kind", "min_weight", "capability",
                            "capability_kind", "target", "issuer", "subject",
                            "depth", "actor", "request_kind", "session",
                            "tag", "chain_has", "action_kind"):
                    problems.append("规则 %s 条件键未知：%s" % (r.id, k))
            if not isinstance(r.priority, int):
                problems.append("规则 %s priority 不是整数" % r.id)
        if not self.rules:
            problems.append("规则为空")
        return problems


def build_context(*, action_kind: str = "authorize", kind: str = "",
                  weight: float = 0.0, capability: str = "",
                  capability_kind: str = "", target: str = "",
                  issuer: str = "", subject: str = "", depth: int = 0,
                  actor: str = "", request_kind: str = "", session: str = "",
                  tags: Optional[List[str]] = None,
                  chain_caps: Optional[List[str]] = None
                  ) -> Dict[str, Any]:
    """构造求值上下文（固定 15 个键，条件求值只读这些）。"""
    return {
        "action_kind": action_kind, "kind": kind, "weight": weight,
        "capability": capability, "capability_kind": capability_kind,
        "target": target, "issuer": issuer, "subject": subject,
        "depth": depth, "actor": actor, "request_kind": request_kind,
        "session": session, "tags": list(tags or []),
        "chain_caps": list(chain_caps or []),
    }
