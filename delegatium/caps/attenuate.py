"""衰减规则：委派深度、预算、有效期 —— 越往下只能越短、越小、越窄。

衰减不是一个开关，而是三条独立的单调约束：
  depth   子委派的 max_depth ≤ 父的 depth_left - 1
  budget  子委派的预算 ≤ 父的剩余预算（按条目取 min）
  caps    子委派的能力 ⊆ 父能力（由 caps.algebra.covers 判定）

「单调」的含义：签发链上任意一条都满足上述约束后，整条链天然满足 ——
所以验证时只需逐段检查局部约束，不必做全局回溯。
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

from ..contract.errors import BudgetError, CapabilityError, ScopeError
from ..contract.models import Capability, Delegation
from .algebra import covers


def clamp_depth(parent: Optional[Delegation], requested: int) -> int:
    """子委派允许的最大深度：不能超过父的剩余深度减一；根委派用 requested。"""
    requested = int(requested)
    if requested < 0:
        raise ValueError("max_depth 不能为负：%r" % requested)
    if parent is None:
        return requested
    remain = int(parent.depth_left) - 1
    if remain < 0:
        raise CapabilityError("父委派已无剩余委派深度（depth_left=0）")
    return min(requested, remain)


def clamp_budget(parent: Optional[Delegation],
                 requested: Iterable[Tuple[str, str]]
                 ) -> Tuple[Tuple[str, str], ...]:
    """预算衰减：子预算逐条 ≤ 父的剩余预算（同条目取 min）。"""
    req = dict((str(k), str(v)) for k, v in requested)
    if parent is None:
        return tuple(sorted(req.items()))
    pbud = dict(parent.budget)
    out: List[Tuple[str, str]] = []
    for k, v in req.items():
        if k not in pbud:
            raise BudgetError("子预算条目 %r 在父委派中不存在" % k)
        try:
            pv = float(pbud[k])
            cv = float(v)
        except ValueError as exc:
            raise BudgetError("预算值必须是数字：%s=%s (%s)"
                              % (k, v, exc))
        out.append((k, "%g" % min(pv, cv)))
    return tuple(sorted(out))


def decay_budget(parent: Optional[Delegation],
                 ratio: float = 1.0) -> Tuple[Tuple[str, str], ...]:
    """按比例衰减预算（默认不额外衰减，只做 clamp）。"""
    if parent is None:
        return ()
    if not (0 < ratio <= 1):
        raise ValueError("ratio 必须在 (0,1]：%r" % ratio)
    out = []
    for k, v in parent.budget:
        try:
            fv = float(v) * ratio
        except ValueError:
            continue
        out.append((k, "%g" % fv))
    return tuple(sorted(out))


def merge_budget(a: Iterable[Tuple[str, str]],
                 b: Iterable[Tuple[str, str]]
                 ) -> Tuple[Tuple[str, str], ...]:
    """两条预算取并集（同键取小）。"""
    d = dict(a)
    for k, v in b:
        if k in d:
            try:
                d[k] = "%g" % min(float(d[k]), float(v))
            except ValueError:
                d[k] = min(d[k], v)
        else:
            d[k] = v
    return tuple(sorted(d.items()))


def budget_get(budget: Iterable[Tuple[str, str]], key: str,
               default: float = 0.0) -> float:
    for k, v in budget:
        if k == key:
            try:
                return float(v)
            except ValueError:
                return default
    return default


def budget_set(budget: Iterable[Tuple[str, str]], key: str,
               value: float) -> Tuple[Tuple[str, str], ...]:
    d = {k: v for k, v in budget}
    d[key] = "%g" % value
    return tuple(sorted(d.items()))


def attenuate_policy(parent: Optional[Delegation],
                     child: Delegation) -> Tuple[Delegation, List[str]]:
    """对一条拟签发子委派做三项衰减校验（不修改入参）。

    返回 (规范化后的子委派, 纠正说明列表)。
    纠正说明记录「哪些地方被自动收紧了」—— 签发器据此给出警告，
    但**不会**悄悄接受一个放大的子委派。
    """
    notes: List[str] = []
    if parent is None:
        return child, notes

    # 1) caps：子能力必须被父覆盖
    bad = [c for c in child.caps
           if not any(covers(p, c) for p in parent.caps)]
    if bad:
        raise ScopeError("子委派放大了能力：%s"
                         % ", ".join(c.to_str() for c in bad))

    # 2) depth
    max_d = clamp_depth(parent, child.max_depth)
    if max_d != child.max_depth:
        notes.append("max_depth 从 %d 收紧到 %d"
                     % (child.max_depth, max_d))

    # 3) budget
    bud = clamp_budget(parent, child.budget)
    if dict(bud) != dict(child.budget):
        notes.append("budget 被收紧到 %s"
                     % ",".join("%s=%s" % kv for kv in bud))

    out = Delegation(
        id=child.id, issuer=child.issuer, subject=child.subject,
        caps=child.caps, not_before=child.not_before,
        not_after=child.not_after, max_depth=max_d,
        depth_left=min(child.depth_left, max_d),
        budget=bud, require_approval=child.require_approval,
        parent=child.parent, signature=child.signature,
        meta=dict(child.meta))
    return out, notes
