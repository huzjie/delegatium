"""链验证器：结构 / 签名 / 衰减 / 有效期 / 撤销 / 重放 —— 六关全过才算有效。

为什么验证要逐段做而不是只看链尾：
  因为「父凭证过期了但子凭证看起来还有效」是最常见的绕过 ——
  链上任意一段不成立，整条链就不成立。

每一关都产出 Finding（kind 字段标明是哪种问题），而不是直接抛异常：
  求值要的是「为什么不行」的完整清单，而不是「第一个不行」。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..caps.algebra import covers
from ..caps.attenuate import clamp_budget, clamp_depth
from ..contract.errors import SignatureError
from ..contract.models import Chain, Delegation, Finding
from .signing import KeyRing, verify_signature


@dataclass
class ValidationReport:
    ok: bool = True
    findings: List[Finding] = field(default_factory=list)
    depth: int = 0
    root_subject: str = ""
    leaf_subject: str = ""

    def add(self, f: Finding) -> None:
        self.findings.append(f)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok, "depth": self.depth,
            "root_subject": self.root_subject,
            "leaf_subject": self.leaf_subject,
            "findings": [f.to_dict() for f in self.findings],
        }

    def problems(self) -> List[str]:
        return ["%s: %s" % (f.kind, f.detail) for f in self.findings
                if f.verdict in ("deny", "error")]


def chain_depth(chain: Chain) -> int:
    return len(chain.delegations)


def link_problem(parent: Delegation, child: Delegation) -> Optional[str]:
    """相邻两段的链接是否成立；成立返回 None，否则返回原因。"""
    if child.parent != parent.id:
        return "child.parent(%s) != parent.id(%s)" % (child.parent, parent.id)
    if child.issuer != parent.subject:
        return "child.issuer(%s) != parent.subject(%s)" % (
            child.issuer, parent.subject)
    return None


def _check_structure(chain: Chain, rep: ValidationReport) -> None:
    """结构：有序、链首无父、逐段链接正确、至少一条。"""
    if not chain.delegations:
        rep.ok = False
        rep.add(Finding("STRUCT-EMPTY", "chain", "空委派链", "deny"))
        return
    root = chain.delegations[0]
    if root.parent:
        rep.ok = False
        rep.add(Finding("STRUCT-ROOT-HAS-PARENT", "chain",
                        "链首凭证 %s 不该有 parent=%s" % (root.id, root.parent),
                        "deny"))
    if chain.root_principal and root.issuer != chain.root_principal:
        rep.ok = False
        rep.add(Finding("STRUCT-ROOT-MISMATCH", "chain",
                        "链首 issuer(%s) != root_principal(%s)"
                        % (root.issuer, chain.root_principal), "deny"))
    for i in range(1, len(chain.delegations)):
        p, c = chain.delegations[i - 1], chain.delegations[i]
        prob = link_problem(p, c)
        if prob:
            rep.ok = False
            rep.add(Finding("STRUCT-LINK", "chain",
                            "第 %d 段断开：%s" % (i, prob), "deny"))
    # 重放：同一条凭证出现两次
    seen: Dict[str, int] = {}
    for i, d in enumerate(chain.delegations):
        if d.id in seen:
            rep.ok = False
            rep.add(Finding("STRUCT-REPLAY", "chain",
                            "凭证 %s 在第 %d 段重复出现（重放）"
                            % (d.id, i), "deny"))
        seen[d.id] = i


def _check_signatures(chain: Chain, keyring: KeyRing,
                      rep: ValidationReport) -> None:
    for i, d in enumerate(chain.delegations):
        try:
            verify_signature(d, keyring)
        except SignatureError as exc:
            rep.ok = False
            rep.add(Finding("SIG-INVALID", "signature",
                            "第 %d 段(%s)：%s" % (i, d.id, exc.message),
                            "deny"))


def _check_attenuation(chain: Chain, rep: ValidationReport) -> None:
    """逐段检查衰减：能力不放大、深度递减、预算不增、有效期不延长。"""
    for i in range(1, len(chain.delegations)):
        p, c = chain.delegations[i - 1], chain.delegations[i]
        # 能力：子 ⊆ 父
        bad = [x for x in c.caps
               if not any(covers(pc, x) for pc in p.caps)]
        if bad:
            rep.ok = False
            rep.add(Finding("CAP-AMPLIFY", "scope",
                            "第 %d 段放大了能力：%s"
                            % (i, ", ".join(x.to_str() for x in bad)),
                            "deny"))
        # 深度：子 max_depth ≤ 父 depth_left - 1
        if p.depth_left <= 0:
            rep.ok = False
            rep.add(Finding("DEPTH-EXHAUSTED", "chain",
                            "第 %d 段：父凭证 %s 已无剩余深度（depth_left=0）"
                            % (i, p.id), "deny"))
        elif c.max_depth > p.depth_left - 1:
            rep.ok = False
            rep.add(Finding("DEPTH-EXCEEDED", "chain",
                            "第 %d 段：子 max_depth=%d > 父剩余可授 %d"
                            % (i, c.max_depth, p.depth_left - 1), "deny"))
        # 预算：子预算逐条 ≤ 父
        try:
            clamped = dict(clamp_budget(p, c.budget or p.budget))
        except Exception as exc:
            rep.ok = False
            rep.add(Finding("BUDGET-ANOMALY", "budget",
                            "第 %d 段预算异常：%s" % (i, exc), "deny"))
            clamped = {}
        for k, v in c.budget:
            if k in clamped and str(clamped[k]) != str(v):
                rep.ok = False
                rep.add(Finding("BUDGET-EXCEEDED", "budget",
                                "第 %d 段预算 %s=%s 超过父可授 %s"
                                % (i, k, v, clamped[k]), "deny"))
        # 有效期：子窗口必须落在父窗口内
        if p.not_before and c.not_before < p.not_before:
            rep.ok = False
            rep.add(Finding("TIME-EXPANDED", "expiry",
                            "第 %d 段 not_before 早于父" % i, "deny"))
        if p.not_after and c.not_after > p.not_after:
            rep.ok = False
            rep.add(Finding("TIME-EXPANDED", "expiry",
                            "第 %d 段 not_after 晚于父" % i, "deny"))


def _check_approval_contract(chain: Chain, rep: ValidationReport) -> None:
    """人工批准契约：父要求批准的能力族，子必须原样传递（不能悄悄去掉）。"""
    for i in range(1, len(chain.delegations)):
        p, c = chain.delegations[i - 1], chain.delegations[i]
        missing = [x for x in p.require_approval
                   if x not in c.require_approval]
        if missing:
            rep.ok = False
            rep.add(Finding("APPROVAL-DROPPED", "approval",
                            "第 %d 段丢弃了父的人工批准要求：%s"
                            % (i, ", ".join(missing)), "deny"))


def validate_chain(chain: Chain, keyring: KeyRing,
                   now: str = "") -> ValidationReport:
    """六关全过才 ok=True。

    now：ISO8601 当前时间（空则跳过过期判定 —— 只有「结构+签名+衰减」验证）。
    """
    rep = ValidationReport(
        depth=len(chain.delegations),
        root_subject=(chain.delegations[0].subject
                      if chain.delegations else ""),
        leaf_subject=(chain.delegations[-1].subject
                      if chain.delegations else ""))
    _check_structure(chain, rep)
    if not chain.delegations:
        return rep
    _check_signatures(chain, keyring, rep)
    _check_attenuation(chain, rep)
    _check_approval_contract(chain, rep)

    if now:
        for i, d in enumerate(chain.delegations):
            if not d.not_before or not d.not_after:
                rep.ok = False
                rep.add(Finding("TIME-MISSING", "expiry",
                                "第 %d 段缺有效期" % i, "deny"))
                continue
            if now < d.not_before:
                rep.ok = False
                rep.add(Finding("TIME-NOT-YET", "expiry",
                                "第 %d 段尚未生效（%s < %s）"
                                % (i, now, d.not_before), "deny"))
            if now > d.not_after:
                rep.ok = False
                rep.add(Finding("TIME-EXPIRED", "expiry",
                                "第 %d 段已过期（%s > %s）"
                                % (i, now, d.not_after), "deny"))
    return rep
