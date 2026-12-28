"""自检组：管线（一键跑完 6 场景 + 账本完整）。"""

from __future__ import annotations

from ..chain.signing import KeyRing, derive_key
from ..policy.evaluator import Evaluator
from ..policy.rules import rules_from_list
from ..runtime.pipeline import DelegationPipeline
from ..runtime.simulate import SCENARIOS, run_simulation
from .registry import CheckResult, group

_BUILTIN = rules_from_list([
    {"id": "D-CHAIN", "when": {"kind": ["chain", "signature"]},
     "verdict": "deny", "priority": 100},
    {"id": "D-TIME", "when": {"kind": "expiry"}, "verdict": "deny",
     "priority": 95},
    {"id": "D-SCOPE", "when": {"kind": "scope"}, "verdict": "deny",
     "priority": 90},
    {"id": "D-BUDGET", "when": {"kind": "budget"}, "verdict": "deny",
     "priority": 85},
    {"id": "D-APPROVAL", "when": {"kind": "approval"}, "verdict": "ask",
     "priority": 80},
    {"id": "D-NOTE", "when": {"kind": "note"}, "verdict": "allow",
     "priority": 10},
])


@group("pipeline", "管线自检")
def group_pipeline():
    res = []
    kr = KeyRing()
    for p in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
        kr.add(p, "k1", derive_key(p))
    pipe = DelegationPipeline(Evaluator(_BUILTIN), kr)
    decs = run_simulation(pipe)
    res.append(CheckResult("pipeline/six-scenarios", len(decs) == 6,
                           "6 个场景跑通"))

    ok = all(d.verdict == exp for (_sid, _n, exp), d in
             zip(SCENARIOS, decs))
    res.append(CheckResult("pipeline/verdicts-match", ok,
                           "场景结论与预期一致"))

    v = pipe.verify()
    res.append(CheckResult("pipeline/ledger-valid", v["ok"],
                           "管线账本完整 (%d 条)" % v.get("entries", 0)))
    return res
