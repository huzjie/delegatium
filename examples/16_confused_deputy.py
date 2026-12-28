#!/usr/bin/env python3
"""示例 16：混淆代理检测（actor 不在链上）

跑法：python examples/16_confused_deputy.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.authorize.confused import detect_confused_deputy
from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
for actor in ("agt:executor", "agt:rogue"):
    rep = detect_confused_deputy(Request(actor=actor, kind="read",
                                         target="x"), ch)
    print("%-12s suspicious=%.2f %s"
          % (actor, rep.suspicious, rep.reasons[:1]))
