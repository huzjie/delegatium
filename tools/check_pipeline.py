#!/usr/bin/env python3
"""门禁：管线与 CLI 的基本可运行性（冒烟）。"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from delegatium.chain.signing import KeyRing, derive_key  # noqa: E402
from delegatium.policy.evaluator import Evaluator  # noqa: E402
from delegatium.policy.rules import load_rules  # noqa: E402
from delegatium.runtime.pipeline import DelegationPipeline  # noqa: E402
from delegatium.runtime.simulate import SCENARIOS, run_simulation  # noqa: E402


def main():
    kr = KeyRing()
    for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
        kr.add(p, "k1", derive_key(p))
    rules, _ = load_rules(os.path.join(
        ROOT, "configs", "presets", "standard.json"))
    pipe = DelegationPipeline(Evaluator(rules), kr)
    decs = run_simulation(pipe)
    if len(decs) != 6:
        print("FAIL: 模拟应得 6 条裁决，实得 %d" % len(decs))
        return 1
    for (sid, _name, exp), d in zip(SCENARIOS, decs):
        if d.verdict != exp:
            print("FAIL: 场景 %s 期望 %s 实得 %s" % (sid, exp, d.verdict))
            return 1
    led = pipe.verify()
    if not led["ok"]:
        print("FAIL: 账本校验失败 %s" % led["errors"])
        return 1
    print("PASS: 管线冒烟（6 场景，账本完整 %d 条）" % led.get("entries", 0))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
