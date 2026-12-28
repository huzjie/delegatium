#!/usr/bin/env python3
"""示例 14：越权请求 → deny

跑法：python examples/14_authorize_scope_deny.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


import os

from delegatium.authorize.decision import authorize
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
KR = KeyRing()
for _p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    KR.add(_p, "k1", derive_key(_p))

root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=KR)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "20")], keyring=KR)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
d = authorize(Request(actor="agt:executor", kind="write",
                      target="db:orders"),
              ch, Evaluator(RULES), KR, now="2026-12-10T00:00:00Z")
print("verdict:", d.verdict)
print("rule_ids:", d.rule_ids)
print("reason:", d.reasons[0])
