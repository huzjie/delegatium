#!/usr/bin/env python3
"""示例 06：签发子委派（深度/预算自动收紧）

跑法：python examples/06_issuer_child.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=5,
                    budget=[("calls", "500")], keyring=kr)
print("child max_depth =", child.max_depth, "(requested 5, parent depth_left 2)")
print("child budget    =", dict(child.budget), "(requested 500, clamped 100)")
