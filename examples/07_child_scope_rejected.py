#!/usr/bin/env python3
"""示例 07：子委派放大能力 → ScopeError

跑法：python examples/07_child_scope_rejected.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.errors import ScopeError

kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**"], not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2, keyring=kr)
try:
    issue_child(parent=root, subject="agt:executor",
                caps=["write:db:orders"], not_before="2026-12-01T00:00:00Z",
                not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
    print("BUG: widen accepted")
except ScopeError as exc:
    print("rejected:", exc)
