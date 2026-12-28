#!/usr/bin/env python3
"""示例 24：端到端：签发 → 验证 → 授权 → 记账 → 报告

跑法：python examples/24_full_run.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


import os

from delegatium.chain.issuer import issue_child, issue_root
from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Chain, Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.report.render_md import render_md
from delegatium.runtime.pipeline import DelegationPipeline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)

root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**", "write:db:orders"],
                  not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z", max_depth=2,
                  budget=[("calls", "10")], require_approval=["write:db"],
                  keyring=kr)
child = issue_child(parent=root, subject="agt:executor",
                    caps=["read:fs:/work/reports/*"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0,
                    budget=[("calls", "5")], keyring=kr)
ch = Chain(delegations=(root, child), root_principal="usr:alice")
pipe.register_chain(ch)

decisions = []
for kind, target in (("read", "fs:/work/reports/q4.csv"),
                     ("write", "db:orders"),
                     ("read", "fs:/work/other/x.csv")):
    d = pipe.handle(Request(actor="agt:executor", kind=kind, target=target,
                            session="demo"), chain=ch,
                    now="2026-12-10T00:00:00Z")
    decisions.append(d)
print(render_md(decisions))
print("ledger ok:", pipe.verify()["ok"], "objects:", len(pipe.store))
