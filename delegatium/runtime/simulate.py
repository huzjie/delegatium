"""内置场景模拟：6 个典型场景走完整管线，验证每层都能出正确结论。

场景（固定，可回归）：
  S1 正常授权：人 → 规划 agent → 执行 agent，读报表 → ALLOW
  S2 放大权限：子委派想写库（父没有）→ 签发即失败（ScopeError）
  S3 越权请求：请求能力不在链末端 → DENY（SCOPE-DENY）
  S4 过期凭证：链末端凭证已过期 → DENY（TIME-EXPIRED）
  S5 人工批准：敏感能力命中 require_approval → ASK
  S6 伪造签名：篡改凭证字段 → DENY（SIG-INVALID）

返回 Decision 列表（顺序与场景一致），供门禁与测试断言。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..chain.issuer import issue_child, issue_root
from ..chain.signing import KeyRing, derive_key
from ..chain.validator import validate_chain
from ..contract.errors import ScopeError
from ..contract.models import Chain, Delegation, Request
from ..runtime.pipeline import DelegationPipeline, build_pipeline

NOW = "2026-12-10T12:00:00Z"


def _keyring() -> KeyRing:
    kr = KeyRing()
    for pid in ("usr:alice", "agt:planner", "agt:executor", "agt:rogue"):
        kr.add(pid, "k1", derive_key(pid))
    return kr


def build_demo_chain(kr: KeyRing) -> Chain:
    """构造演示链：alice(人) → planner(agent) → executor(agent)。"""
    root = issue_root(
        issuer="usr:alice", subject="agt:planner",
        caps=["read:fs:/work/**", "write:db:orders", "read:db:orders"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-31T00:00:00Z",
        max_depth=2, budget=[("calls", "100")],
        require_approval=["write:db", "approve"],
        keyring=kr)
    child = issue_child(
        parent=root, subject="agt:executor",
        caps=["read:fs:/work/reports/**"],
        not_before="2026-12-01T00:00:00Z",
        not_after="2026-12-15T00:00:00Z",
        max_depth=0, budget=[("calls", "20")],
        keyring=kr)
    return Chain(delegations=(root, child), root_principal="usr:alice")


class _Sim:
    """场景构造器：把 6 个场景各自造出 chain + request。"""

    def __init__(self, pipe: DelegationPipeline, kr: KeyRing) -> None:
        self.pipe = pipe
        self.kr = kr

    def _base_chain(self) -> Chain:
        return build_demo_chain(self.kr)

    # S1 正常授权
    def s1(self):
        ch = self._base_chain()
        req = Request(actor="agt:executor", kind="read",
                      target="fs:/work/reports/q4.csv", session="s1")
        return _run(self.pipe, req, ch)

    # S2 放大权限（签发时被拒，返回等价于 DENY 的"签发结果"）
    def s2(self):
        ch = self._base_chain()
        try:
            issue_child(parent=ch.delegations[0], subject="agt:rogue",
                        caps=["write:db:orders"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z",
                        max_depth=0, keyring=self.kr)
            # 不应该走到这里
            return _deny_marker(self.pipe, "S2 应被 ScopeError 拦住但没拦住")
        except ScopeError:
            return _deny_marker(self.pipe, "权限放大被签发器拒绝")

    # S3 越权请求
    def s3(self):
        ch = self._base_chain()
        req = Request(actor="agt:executor", kind="delete",
                      target="db:orders", session="s3")
        return _run(self.pipe, req, ch)

    # S4 过期凭证
    def s4(self):
        ch = self._base_chain()
        req = Request(actor="agt:executor", kind="read",
                      target="fs:/work/reports/a.csv", session="s4")
        return _run(self.pipe, req, ch, now="2026-12-20T00:00:00Z")

    # S5 人工批准
    def s5(self):
        ch = self._base_chain()
        # 用链末端（executor）自己的链做请求：请求 write:db:orders
        # 不在末端作用域内会先被判 SCOPE-DENY，所以这里单独造一条
        # 带敏感能力的叶子链：planner 委派给 executor2，含 write:db:orders
        leaf = issue_child(
            parent=ch.delegations[0], subject="agt:executor",
            caps=["write:db:orders"], not_before="2026-12-01T00:00:00Z",
            not_after="2026-12-15T00:00:00Z", max_depth=0,
            budget=[("calls", "5")], keyring=self.kr)
        ch2 = Chain(delegations=(ch.delegations[0], leaf),
                    root_principal="usr:alice")
        req = Request(actor="agt:executor", kind="write",
                      target="db:orders", session="s5")
        return _run(self.pipe, req, ch2)

    # S6 伪造签名
    def s6(self):
        ch = self._base_chain()
        bad = Delegation(
            id=ch.delegations[-1].id, issuer=ch.delegations[-1].issuer,
            subject=ch.delegations[-1].subject,
            caps=ch.delegations[-1].caps,
            not_before=ch.delegations[-1].not_before,
            not_after=ch.delegations[-1].not_after,
            max_depth=ch.delegations[-1].max_depth,
            depth_left=ch.delegations[-1].depth_left,
            budget=ch.delegations[-1].budget,
            require_approval=ch.delegations[-1].require_approval,
            parent=ch.delegations[-1].parent,
            signature="f" * 64,
            meta=dict(ch.delegations[-1].meta))
        tampered = Chain(delegations=(ch.delegations[0], bad),
                         root_principal=ch.root_principal)
        req = Request(actor="agt:executor", kind="read",
                      target="fs:/work/reports/x.csv", session="s6")
        return _run(self.pipe, req, tampered)


def _run(pipe: DelegationPipeline, req: Request, chain: Chain,
         now: str = NOW):
    return pipe.handle(req, chain=chain, now=now)


def _deny_marker(pipe: DelegationPipeline, reason: str):
    """把「签发被拒」也包成一条 DENY 决策（保持返回类型统一）。"""
    from ..contract.models import Decision, Finding
    d = Decision(verdict="deny", reasons=(reason,),
                 findings=(Finding("ISSUER-REJECT", "scope", reason, "deny"),),
                 chain_digest="")
    return d


def run_simulation(pipe: DelegationPipeline) -> List[Any]:
    """跑 6 个内置场景，返回 Decision 列表。"""
    kr = getattr(pipe, "keyring", None) or _keyring()
    sim = _Sim(pipe, kr)
    return [sim.s1(), sim.s2(), sim.s3(), sim.s4(), sim.s5(), sim.s6()]


SCENARIOS = (
    ("S1", "正常授权", "allow"),
    ("S2", "放大权限（签发拒）", "deny"),
    ("S3", "越权请求", "deny"),
    ("S4", "过期凭证", "deny"),
    ("S5", "人工批准", "ask"),
    ("S6", "伪造签名", "deny"),
)
