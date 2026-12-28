#!/usr/bin/env python3
"""示例 05：签发根委派（人 → 规划 agent）

跑法：python examples/05_issuer_root.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_root
from delegatium.chain.signing import KeyRing, derive_key

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**", "write:db:orders"],
                  not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "100")], keyring=kr)
print("id      :", root.id)
print("issuer  :", root.issuer, "->", root.subject)
print("caps    :", [c.to_str() for c in root.caps])
print("signature[:16]:", root.signature[:16])
