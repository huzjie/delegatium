"""授权求值：请求 → 链验证 → 作用域 → 策略 → 决策。

一次授权的完整判定链：

  Request(actor, kind, target)
    │
    ├─ 1. 链验证（structure / signature / attenuation / expiry / revocation）
    ├─ 2. 作用域：请求的能力是否被链末端凭证覆盖
    ├─ 3. 人工批准契约：命中 require_approval 的能力族 → 需要批准
    ├─ 4. 预算：请求的 budget_cost + 已用 ≤ 链预算
    ├─ 5. 策略表：when 条件命中 → verdict
    └─ 6. 合并：ERROR > DENY > ASK > ALLOW

「链验证失败」直接返回 DENY（不是 ERROR）—— 链本身不成立是「明确拒绝」，
不是「求值器坏了」。ERROR 只留给策略文件/求值器异常。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ..caps.algebra import covers, parse_capability
from ..chain.revocation import RevocationList
from ..chain.signing import KeyRing
from ..chain.validator import validate_chain
from ..contract.canonical import canonical_digest
from ..contract.errors import PolicyError, ScopeError
from ..contract.models import Capability, Chain, Decision, Finding, Request
from ..contract.verdict import Verdict, combine
from ..policy.evaluator import Evaluator, build_context, RuleHit


@dataclass
class _EvalState:
    findings: List[Finding] = field(default_factory=list)
    reasons: List[str] = field(default_factory=list)
    rule_ids: List[str] = field(default_factory=list)
    approval_required: List[str] = field(default_factory=list)

    def add(self, f: Finding) -> None:
        self.findings.append(f)
        if f.detail:
            self.reasons.append(f.detail)
        if f.rule_id:
            self.rule_ids.append(f.rule_id)


def _request_capability(req: Request) -> Capability:
    """从请求里解析出「请求的能力」。"""
    if req.kind:
        return Capability(kind=req.kind, target=req.target or "*")
    return parse_capability({"kind": req.kind or "invoke",
                             "target": req.target or "*"})


def _chain_caps(chain: Chain) -> List[Capability]:
    out: List[Capability] = []
    for d in chain.delegations:
        out.extend(d.caps)
    return out


def _capability_family(cap: Capability) -> str:
    """能力族：动词 + 目标第一段（如 `write:db`）。"""
    tgt = (cap.target or "*").split("/")[0].split(":")[0]
    return "%s:%s" % (cap.normalized_kind(), tgt)


def _needs_approval(cap: Capability, chain: Chain) -> List[str]:
    """命中的 require_approval 条目（沿链取并集）。"""
    fam = _capability_family(cap)
    cstr = cap.to_str()
    hits: List[str] = []
    for d in chain.delegations:
        for entry in d.require_approval:
            if entry in (fam, cap.normalized_kind(), cstr,
                         cap.target) or cstr.startswith(entry):
                hits.append("%s@%s" % (entry, d.id))
    return hits


def authorize(req: Request, chain: Optional[Chain], evaluator: Evaluator,
              keyring: KeyRing, *, now: str = "",
              revoked: Optional[RevocationList] = None,
              budget_used: Optional[Dict[str, float]] = None,
              chain_digest: str = "") -> Decision:
    """求出一条授权决策（纯函数；不写账本）。"""
    st = _EvalState()

    # ---- 0. 无链 ----
    if chain is None or not chain.delegations:
        st.add(Finding("CHAIN-MISSING", "chain",
                       "请求 %s 没有可用的委派链" % req.actor, "deny"))
        return _finish(Verdict.DENY, st, chain_digest or "")

    # ---- 1. 链验证 ----
    rep = validate_chain(chain, keyring, now=now)
    for f in rep.findings:
        st.add(f)

    # ---- 1b. 撤销 ----
    if revoked is not None:
        for e in revoked.revoked_in_chain(chain):
            st.add(Finding("CHAIN-REVOKED", "chain",
                           "凭证 %s 已被撤销：%s（%s）"
                           % (e.delegation_id, e.reason or "-", e.ts),
                           "deny"))

    # ---- 2. 作用域 ----
    leaf = chain.leaf()
    want = _request_capability(req)
    st_leaf = leaf
    if st_leaf is None or not any(covers(c, want) for c in st_leaf.caps):
        st.add(Finding("SCOPE-DENY", "scope",
                       "请求能力 %s 不在链末端凭证 %s 的授权范围内"
                       % (want.to_str(), st_leaf.id if st_leaf else "-"),
                       "deny", capability=want.to_str()))
    else:
        st.add(Finding("SCOPE-OK", "note",
                       "能力 %s 在授权范围内" % want.to_str(), "allow",
                       capability=want.to_str()))

    # ---- 3. 人工批准契约 ----
    need = _needs_approval(want, chain)
    if need:
        st.approval_required.extend(need)
        st.add(Finding("APPROVAL-NEEDED", "approval",
                       "能力 %s 需要人工批准（%s）"
                       % (want.to_str(), ", ".join(need)), "ask",
                       capability=want.to_str()))

    # ---- 4. 预算 ----
    used = dict(budget_used or {})
    for k, v in req.budget_cost:
        try:
            cv = float(v)
        except ValueError:
            st.add(Finding("BUDGET-MALFORMED", "budget",
                           "请求预算条目 %s=%s 不是数字" % (k, v), "deny"))
            continue
        cap_val = 0.0
        for d in chain.delegations:
            for bk, bv in d.budget:
                if bk == k:
                    try:
                        cap_val = min(cap_val, float(bv)) if cap_val else \
                            float(bv)
                    except ValueError:
                        pass
        total = used.get(k, 0.0) + cv
        if cap_val and total > cap_val:
            st.add(Finding("BUDGET-EXCEEDED", "budget",
                           "预算 %s 超限：%g + %g > %g"
                           % (k, used.get(k, 0.0), cv, cap_val), "deny"))

    # ---- 5. 策略表 ----
    chain_caps = [c.to_str() for c in _chain_caps(chain)]
    hits: List[RuleHit] = []
    # 每个具体的 finding 都过一遍策略表：规则按 kind=scope 命中「越权」
    # 那条 finding，而不是按笼统的 kind=request（否则规则永远命中不了）。
    for f in st.findings:
        if f.verdict == "allow" and f.kind == "note":
            pass  # 正面结论也要过策略表（allow 规则按 kind=note 命中）
        ctx = build_context(
            action_kind="authorize", kind=f.kind, weight=f.weight or 0.7,
            capability=f.capability or want.to_str(),
            capability_kind=want.normalized_kind(), target=req.target,
            issuer=(leaf.issuer if leaf else ""),
            subject=(leaf.subject if leaf else ""),
            depth=len(chain.delegations), actor=req.actor,
            request_kind=req.kind, session=req.session,
            tags=list(req.tags), chain_caps=chain_caps)
        try:
            for h in evaluator.evaluate(ctx):
                # 同一条规则命中了多个 finding 时不重复记（只记一次）
                if h.rule_id in st.rule_ids:
                    continue
                hits.append(h)
                st.add(Finding("RULE:" + h.rule_id, "policy",
                               h.reason or h.rule_id, h.verdict))
                st.rule_ids.append(h.rule_id)
        except PolicyError as exc:
            st.add(Finding("POLICY-ERROR", "policy", str(exc), "error"))

    # 同时把链验证的 findings 也交给策略表（规则可按 kind=signature 等命中）
    for f in rep.findings:
        if f.verdict not in ("deny", "error"):
            continue
        ctx2 = build_context(
            action_kind="authorize", kind=f.kind, weight=f.weight or 0.8,
            capability=f.capability or want.to_str(),
            capability_kind=want.normalized_kind(), target=req.target,
            issuer=(leaf.issuer if leaf else ""),
            subject=(leaf.subject if leaf else ""),
            depth=len(chain.delegations), actor=req.actor,
            request_kind=req.kind, session=req.session,
            tags=list(req.tags), chain_caps=chain_caps)
        try:
            for h in evaluator.evaluate(ctx2):
                st.add(Finding("RULE:" + h.rule_id, "policy",
                               h.reason or h.rule_id, h.verdict))
                st.rule_ids.append(h.rule_id)
        except PolicyError as exc:
            st.add(Finding("POLICY-ERROR", "policy", str(exc), "error"))

    # ---- 6. 合并 ----
    # 只把「压力性结论」（ask/deny/error）送进 combine；allow 是「通过」信号，
    # 不是结论。规则表没有任何规则命中时走 default_verdict（默认 deny）。
    verdict = combine(Verdict(f.verdict) for f in st.findings
                      if f.verdict in ("ask", "deny", "error"))
    if verdict == Verdict.ALLOW and not any(h.verdict == "allow"
                                            for h in hits):
        verdict = Verdict(evaluator.default_verdict)
    return _finish(verdict, st, chain_digest or chain.digest())


def _finish(verdict: Verdict, st: _EvalState, chain_digest: str) -> Decision:
    d = Decision(
        verdict=verdict.value,
        reasons=tuple(dict.fromkeys(st.reasons)),
        findings=tuple(st.findings),
        chain_digest=chain_digest,
        rule_ids=tuple(dict.fromkeys(st.rule_ids)),
        approval_required=tuple(dict.fromkeys(st.approval_required)))
    payload = d.to_dict()
    payload.pop("digest", None)
    return Decision(
        verdict=d.verdict, reasons=d.reasons, findings=d.findings,
        chain_digest=d.chain_digest, rule_ids=d.rule_ids,
        approval_required=d.approval_required, digest=canonical_digest(payload))


# ---------------------------------------------------------------------------
# Authorizer：带状态的门面（链存储 / 预算账本 / 撤销表都挂在这）
# ---------------------------------------------------------------------------

class Authorizer:
    """基于策略表与链存储的授权门面。

    它持有：
      * keyring（验签用）
      * chains（chain_id → Chain）
      * revoked（撤销列表）
      * budget（BudgetLedger：已用预算）
      * evaluator（策略表）
    """

    def __init__(self, evaluator: Evaluator, keyring: KeyRing,
                 revoked: Optional[RevocationList] = None) -> None:
        self.evaluator = evaluator
        self.keyring = keyring
        self.revoked = revoked or RevocationList()
        self._chains: Dict[str, Chain] = {}
        self._budget: Dict[str, Dict[str, float]] = {}

    def add_chain(self, chain: Chain) -> str:
        cid = chain.digest()
        self._chains[cid] = chain
        return cid

    def chain(self, chain_id: str) -> Optional[Chain]:
        return self._chains.get(chain_id)

    def budget_used(self, chain_id: str) -> Dict[str, float]:
        return dict(self._budget.get(chain_id, {}))

    def authorize(self, req: Request, now: str = "",
                  chain: Optional[Chain] = None) -> Decision:
        ch = chain if chain is not None else self.chain(req.chain_id)
        # chain 为空时无法定位链，用 chain_id 当键；否则按链摘要聚合
        key = ch.digest() if ch is not None else req.chain_id
        used = self._budget.get(key, {})
        dec = authorize(req, ch, self.evaluator, self.keyring, now=now,
                        revoked=self.revoked, budget_used=used,
                        chain_digest=(ch.digest() if ch else ""))
        if dec.verdict == "allow" and ch is not None:
            cid = ch.digest()
            b = self._budget.setdefault(cid, {})
            for k, v in req.budget_cost:
                try:
                    b[k] = b.get(k, 0.0) + float(v)
                except ValueError:
                    pass
        return dec

    def consume_budget(self, chain_digest: str, k: str, v: float) -> None:
        b = self._budget.setdefault(chain_digest, {})
        b[k] = b.get(k, 0.0) + float(v)


def decision_to_dict(d: Decision) -> Dict[str, Any]:
    return d.to_dict()
