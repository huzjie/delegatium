#!/usr/bin/env python3
"""示例 20：管线：授权 + 记账 + 对象库

跑法：python examples/20_pipeline_run.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


import os

from delegatium.chain.signing import KeyRing, derive_key
from delegatium.contract.models import Request
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.runtime.pipeline import DelegationPipeline
from delegatium.runtime.simulate import NOW, build_demo_chain

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)
ch = build_demo_chain(kr)
dec = pipe.handle(Request(actor="agt:executor", kind="read",
                          target="fs:/work/reports/q4.csv",
                          session="s1"), chain=ch, now=NOW)
res = pipe.result()
print("verdict:", dec.verdict)
print("ledger entries:", len(pipe.ledger), "ledger ok:", pipe.verify()["ok"])
print("object key:", res.object_key, "chain:", res.chain_digest)
