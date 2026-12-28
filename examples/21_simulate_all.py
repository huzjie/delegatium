#!/usr/bin/env python3
"""示例 21：6 个内置场景一次跑完

跑法：python examples/21_simulate_all.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


import os

from delegatium.chain.signing import KeyRing, derive_key
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
from delegatium.runtime.pipeline import DelegationPipeline
from delegatium.runtime.simulate import SCENARIOS, run_simulation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kr = KeyRing()
for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
    kr.add(p, "k1", derive_key(p))
rules, _ = load_rules(os.path.join(ROOT, "configs", "presets", "standard.json"))
pipe = DelegationPipeline(Evaluator(rules), kr)
for (sid, name, exp), d in zip(SCENARIOS, run_simulation(pipe)):
    print("%s %-16s expect=%-5s got=%-5s %s"
          % (sid, name, exp, d.verdict,
             "OK" if d.verdict == exp else "MISMATCH"))
