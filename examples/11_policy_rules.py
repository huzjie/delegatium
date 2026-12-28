#!/usr/bin/env python3
"""示例 11：声明式策略规则（JSON 数据）

跑法：python examples/11_policy_rules.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.policy.evaluator import Evaluator, build_context
from delegatium.policy.rules import rules_from_list

rules = rules_from_list([
    {"id": "R-SCOPE", "when": {"kind": "scope"}, "verdict": "deny",
     "priority": 90, "reason": "越权"},
    {"id": "R-APPROVAL", "when": {"kind": "approval"}, "verdict": "ask",
     "priority": 80, "reason": "需批准"},
    {"id": "R-NOTE", "when": {"kind": "note"}, "verdict": "allow",
     "priority": 10, "reason": "通过"},
])
ev = Evaluator(rules)
for kind in ("scope", "approval", "note", "other"):
    verdict, hits = ev.decide(build_context(kind=kind))
    print("kind=%-9s verdict=%-5s rules=%s"
          % (kind, verdict, [h.rule_id for h in hits]))
