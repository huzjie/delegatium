#!/usr/bin/env python3
"""示例 09：篡改凭证字段 → 签名校验失败

跑法：python examples/09_tamper_detected.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.chain.validator import validate_chain
from delegatium.contract.models import Chain, Delegation

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
r = issue_root(issuer="usr:alice", subject="agt:planner",
               caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
               not_after="2026-12-31T00:00:00Z", max_depth=1, keyring=kr)
bad = Delegation(id=r.id, issuer=r.issuer, subject=r.subject, caps=r.caps,
                 not_before=r.not_before, not_after=r.not_after,
                 max_depth=r.max_depth, depth_left=r.depth_left,
                 budget=r.budget, require_approval=r.require_approval,
                 parent=r.parent, signature=r.signature,
                 meta=dict(r.meta, tampered=True))
rep = validate_chain(Chain(delegations=(bad,), root_principal="usr:alice"),
                     kr, now="2026-12-10T00:00:00Z")
print("ok:", rep.ok)
for f in rep.findings:
    print("  [%s] %s" % (f.kind, f.detail))
