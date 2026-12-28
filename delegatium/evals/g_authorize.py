"""自检组：授权求值（4 种结论都能出现）。"""

from __future__ import annotations

from ..authorize.decision import authorize
from ..chain.issuer import issue_child, issue_root
from ..chain.signing import KeyRing, derive_key
from ..chain.validator import validate_chain
from ..contract.models import Chain, Request
from ..policy.evaluator import Evaluator
from ..policy.rules import rules_from_list
from .registry import CheckResult, group

_NOW = "2026-12-10T00:00:00Z"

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


def _kr() -> KeyRing:
    kr = KeyRing()
    for p in ("usr:alice", "agt:p", "agt:e"):
        kr.add(p, "k1", derive_key(p))
    return kr


def _chain(kr: KeyRing) -> Chain:
    root = issue_root(issuer="usr:alice", subject="agt:p",
                      caps=["read:fs:/work/**", "write:db:orders"],
                      not_before="2026-12-01T00:00:00Z",
                      not_after="2026-12-31T00:00:00Z", max_depth=2,
                      budget=[("calls", "100")],
                      require_approval=["write:db"], keyring=kr)
    child = issue_child(parent=root, subject="agt:e",
                        caps=["read:fs:/work/reports/**"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        budget=[("calls", "20")], keyring=kr)
    return Chain(delegations=(root, child), root_principal="usr:alice")


@group("authorize", "授权求值检查")
def group_authorize():
    res = []
    kr = _kr()
    ev = Evaluator(_BUILTIN)
    ch = _chain(kr)

    # ALLOW
    d = authorize(Request(actor="agt:e", kind="read",
                          target="fs:/work/reports/a.csv"),
                  ch, ev, kr, now=_NOW)
    res.append(CheckResult("authorize/allow", d.verdict == "allow",
                           "链有效 + 作用域内 → allow"))

    # DENY（越权）
    d = authorize(Request(actor="agt:e", kind="write",
                          target="db:orders"), ch, ev, kr, now=_NOW)
    res.append(CheckResult("authorize/scope-deny", d.verdict == "deny",
                           "越权 → deny"))

    # DENY（过期）
    d = authorize(Request(actor="agt:e", kind="read",
                          target="fs:/work/reports/a.csv"),
                  ch, ev, kr, now="2026-12-20T00:00:00Z")
    res.append(CheckResult("authorize/expiry-deny", d.verdict == "deny",
                           "过期 → deny"))

    # ASK（人工批准）
    root = ch.delegations[0]
    leaf = issue_child(parent=root, subject="agt:e", caps=["write:db:orders"],
                       not_before="2026-12-01T00:00:00Z",
                       not_after="2026-12-15T00:00:00Z", max_depth=0,
                       budget=[("calls", "5")], keyring=kr)
    ch2 = Chain(delegations=(root, leaf), root_principal="usr:alice")
    d = authorize(Request(actor="agt:e", kind="write", target="db:orders"),
                  ch2, ev, kr, now=_NOW)
    res.append(CheckResult("authorize/approval-ask", d.verdict == "ask",
                           "敏感能力 → ask"))

    # 策略写坏（verdict 非法）→ rules_from_list 应直接抛 PolicyError
    from ..contract.errors import PolicyError
    try:
        rules_from_list([{"id": "BAD", "when": {"kind": "note"},
                          "verdict": "nonsense"}])
        caught = False
    except PolicyError:
        caught = True
    res.append(CheckResult("authorize/bad-policy-rejected", caught,
                           "策略 verdict 非法 → PolicyError（加载期拦截）"))

    # 未命中任何规则 → 默认 deny（fail-closed）
    ev_default = Evaluator(rules_from_list([
        {"id": "ONLY-APPROVAL", "when": {"kind": "approval"},
         "verdict": "ask", "priority": 10}]))
    d = authorize(Request(actor="agt:e", kind="read",
                          target="fs:/work/reports/a.csv"),
                  ch, ev_default, kr, now=_NOW)
    res.append(CheckResult("authorize/default-deny", d.verdict == "deny",
                           "未命中规则 → 默认 deny（fail-closed）"))
    return res
