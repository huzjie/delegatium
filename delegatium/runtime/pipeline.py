"""管线：授权 + 账本 + 对象库 + 关联 —— 一次调用走完所有层。

管线是**唯一**把请求变成「结论 + 可审计记录」的地方：

  Request ─→ Authorize ─→ Decision
                 │
                 ├─→ HashChainLedger.append(kind="authorize", ...)
                 ├─→ ObjectStore.put(decision.to_dict())
                 └─→ Correlator.add(req, decision)

为什么把「授权」和「记账」绑在一个类里：
  分开做很容易漏记 —— 漏记的那次授权在事后无法复现。
  绑在一起，只要走管线就有账。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..audit.correlate import Correlator
from ..audit.hashchain import HashChainLedger
from ..audit.objstore import ObjectStore
from ..authorize.decision import Authorizer, authorize as _authorize
from ..chain.revocation import RevocationList
from ..chain.signing import KeyRing
from ..contract.models import Chain, Decision, Request
from ..policy.evaluator import Evaluator
from ..policy.rules import load_rules


@dataclass
class PipelineResult:
    """一次管线执行的结果。"""

    decision: Decision
    ledger_entry: Dict[str, Any] = field(default_factory=dict)
    object_key: str = ""
    chain_digest: str = ""


class DelegationPipeline:
    """授权 + 审计的完整管线。"""

    def __init__(self, evaluator: Evaluator, keyring: KeyRing,
                 ledger: Optional[HashChainLedger] = None,
                 store: Optional[ObjectStore] = None,
                 revoked: Optional[RevocationList] = None) -> None:
        self.evaluator = evaluator
        self.keyring = keyring
        self.ledger = ledger or HashChainLedger()
        self.store = store or ObjectStore()
        self.revoked = revoked or RevocationList()
        self.correlator = Correlator()
        self.authz = Authorizer(evaluator, keyring, self.revoked)
        self._chains: Dict[str, Chain] = {}

    # --- 链注册 ---

    def register_chain(self, chain: Chain) -> str:
        cid = chain.digest()
        self._chains[cid] = chain
        self.authz.add_chain(chain)
        return cid

    def chain(self, chain_id: str) -> Optional[Chain]:
        return self._chains.get(chain_id)

    # --- 核心：授权并记账 ---

    def handle(self, req: Request, chain: Optional[Chain] = None,
               now: str = "") -> Decision:
        if chain is None and req.chain_id:
            chain = self._chains.get(req.chain_id)
        used = {}
        if chain is not None:
            used = self.authz.budget_used(chain.digest())
        dec = _authorize(req, chain, self.evaluator, self.keyring,
                         now=now, revoked=self.revoked,
                         budget_used=used,
                         chain_digest=(chain.digest() if chain else ""))
        # 记账
        entry = self.ledger.append(
            kind="authorize", subject=req.actor,
            digest=dec.digest, verdict=dec.verdict, ts=now)
        key = self.store.put(dec.to_dict())
        self.correlator.add(req, dec)
        # 预算扣减（只有 ALLOW 才扣）
        if dec.verdict == "allow" and chain is not None:
            for k, v in req.budget_cost:
                try:
                    self.authz.consume_budget(chain.digest(), k, float(v))
                except ValueError:
                    pass
        self._last = PipelineResult(decision=dec,
                                    ledger_entry=entry.to_dict(),
                                    object_key=key,
                                    chain_digest=dec.chain_digest)
        return dec

    def result(self) -> Optional[PipelineResult]:
        return getattr(self, "_last", None)

    # --- 签发委派也记账 ---

    def record_delegation(self, d, ts: str = "") -> str:
        entry = self.ledger.append(
            kind="delegate", subject=d.subject, digest=d.digest(),
            verdict="allow", ts=ts)
        self.store.put(d.to_dict())
        return entry.entry_hash

    def record_revocation(self, delegation_id: str, why: str = "",
                          ts: str = "") -> str:
        self.revoked.revoke(delegation_id, why, ts)
        entry = self.ledger.append(
            kind="revoke", subject=delegation_id, digest=delegation_id,
            verdict="deny", ts=ts)
        return entry.entry_hash

    def verify(self) -> Dict[str, Any]:
        return self.ledger.verify()


def build_pipeline(preset_path: str, keyring: Optional[KeyRing] = None
                   ) -> DelegationPipeline:
    rules, _digest = load_rules(preset_path)
    ev = Evaluator(rules)
    return DelegationPipeline(ev, keyring or KeyRing())
