#!/usr/bin/env python3
"""示例 08：链验证（六关：结构/签名/衰减/有效期）

跑法：python examples/08_validate_chain.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.chain.validator import validate_chain
from delegatium.contract.models import Chain

kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")

for now in ("2026-12-10T00:00:00Z", "2026-12-20T00:00:00Z"):
    rep = validate_chain(ch, kr, now=now)
    print("now=%s ok=%s problems=%s" % (now, rep.ok, rep.problems()))
