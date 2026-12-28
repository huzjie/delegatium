"""策略规则的加载与校验。

规则文件（configs/presets/<name>.json）形状：

    {
      "version": "1.0",
      "name": "standard",
      "description": "...",
      "rules": [
        {"id": "R-SCOPE", "when": {"kind": "scope", "min_risk": 0.5},
         "verdict": "deny", "priority": 100, "reason": "..."}
      ]
    }

四条硬约定（缺一条就报 PolicyError，而不是静默跳过）：
  1. 规则必须有 id 与 verdict（verdict ∈ allow/ask/deny/error）
  2. when 里的条件键必须在白名单 KNOWN_CONDITIONS 里 —— 拼错条件键
     会让规则永不命中（你以为策略生效了其实是个摆设）
  3. priority 是纯数字
  4. 规则 id 不能重复
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ..contract.errors import PolicyError

KNOWN_CONDITIONS = (
    "any",            # 无条件（命中一切）
    "kind",           # 发现类型（scope/expiry/signature/budget/approval/chain）
    "min_weight",     # 发现权重 ≥ N
    "capability",     # 涉及的能力（子串）
    "capability_kind",  # 能力动词（read/write/...）
    "target",         # 资源目标（段级通配）
    "issuer",         # 链上签发者
    "subject",        # 链上受体
    "depth",          # 链深度（≥）
    "actor",          # 请求主体
    "request_kind",   # 请求动词
    "session",        # 会话 id
    "tag",            # 请求标签（子串）
    "chain_has",      # 链上出现过某能力（覆盖）
    "action_kind",    # 动作类型：authorize / delegate
)

VERDICTS = ("allow", "ask", "deny", "error")


@dataclass(frozen=True)
class PolicyRule:
    id: str
    when: Dict[str, Any] = field(default_factory=dict)
    verdict: str = "allow"
    priority: int = 0
    reason: str = ""
    description: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "when": dict(self.when),
                "verdict": self.verdict, "priority": self.priority,
                "reason": self.reason, "description": self.description}


def rules_from_list(items: Iterable[Dict[str, Any]]) -> Tuple[PolicyRule, ...]:
    out: List[PolicyRule] = []
    seen: set = set()
    for raw in items:
        if not isinstance(raw, dict):
            raise PolicyError("规则必须是对象：%r" % (raw,))
        rid = str(raw.get("id", "")).strip()
        if not rid:
            raise PolicyError("规则缺 id")
        if rid in seen:
            raise PolicyError("规则 id 重复：%s" % rid)
        seen.add(rid)
        verdict = str(raw.get("verdict", "")).strip().lower()
        if verdict not in VERDICTS:
            raise PolicyError("规则 %s 的 verdict 非法：%r" % (rid, verdict))
        when = raw.get("when") or {}
        if not isinstance(when, dict):
            raise PolicyError("规则 %s 的 when 必须是对象" % rid)
        for k in when:
            if k not in KNOWN_CONDITIONS:
                raise PolicyError(
                    "规则 %s 用了未知条件键 %r（白名单：%s）"
                    % (rid, k, ", ".join(KNOWN_CONDITIONS)))
        pr = raw.get("priority", 0)
        try:
            pr = int(pr)
        except (TypeError, ValueError):
            raise PolicyError("规则 %s 的 priority 不是数字：%r" % (rid, pr))
        out.append(PolicyRule(
            id=rid, when=dict(when), verdict=verdict, priority=pr,
            reason=str(raw.get("reason", "")),
            description=str(raw.get("description", ""))))
    if not out:
        raise PolicyError("规则为空")
    return tuple(out)


def load_preset(path: str) -> Tuple[Tuple[PolicyRule, ...], Dict[str, Any]]:
    """读一份预设文件 → (rules, header)。"""
    if not os.path.isfile(path):
        raise PolicyError("预设文件不存在：%s" % path)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise PolicyError("预设 %s 不是合法 JSON：%s" % (path, exc))
    if not isinstance(data, dict):
        raise PolicyError("预设 %s 顶层必须是对象" % path)
    rules = rules_from_list(data.get("rules") or [])
    header = {"name": data.get("name", ""),
              "version": data.get("version", ""),
              "description": data.get("description", "")}
    return rules, header


def load_rules(path: str) -> Tuple[Tuple[PolicyRule, ...], str]:
    """读预设 → (rules, digest)。digest 用于审计「当时用的是哪版策略」。"""
    from ..contract.canonical import canonical_digest
    rules, header = load_preset(path)
    return rules, canonical_digest({"header": header,
                                    "rules": [r.to_dict() for r in rules]})
