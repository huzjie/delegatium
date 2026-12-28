#!/usr/bin/env python3
"""示例 10：撤销（整条链失效）

跑法：python examples/10_revocation.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.revocation import RevocationList
from delegatium.chain.signing import KeyRing, derive_key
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
rl = RevocationList()
rl.revoke(child.id, "credential leaked", "2026-12-10T00:00:00Z")
hits = rl.revoked_in_chain(ch)
print("revoked entries:", [(e.delegation_id, e.reason) for e in hits])
print("chain is now unusable:", bool(hits))
