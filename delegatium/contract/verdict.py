"""决策结论：ALLOW / ASK / DENY / ERROR。

四个值各有明确语义 ——
  ALLOW  正常放行
  ASK    需要人工批准（敏感能力的「人门」）
  DENY   明确拒绝
  ERROR  求值异常（策略写坏），单独可见，不伪装成 DENY

合并律：ERROR > DENY > ASK > ALLOW。

为什么 ERROR 单独成值：
  把求值异常并进 DENY，运维只会看到「拒绝了一堆」，永远发现不了策略坏了。
  ERROR 永远是「事故面」，要么立刻修策略，要么按 fail-closed 处理。

为什么 ASK 不是 DENY：
  「需要一次人工点头」和「这件事不允许」是两种结果。把 ASK 压成 DENY，
  就等于把审批流程从系统里抹掉，而不是把它变成一层可控的门。
"""

from __future__ import annotations

from enum import Enum
from typing import Iterable


class Verdict(str, Enum):
    ALLOW = "allow"
    ASK = "ask"           # 需要人工批准
    DENY = "deny"
    ERROR = "error"

    def __str__(self) -> str:
        return self.value


_ORDER = {
    Verdict.ALLOW: 0,
    Verdict.ASK: 1,
    Verdict.DENY: 2,
    Verdict.ERROR: 3,
}


def rank(v: Verdict) -> int:
    return _ORDER[v]


def combine(verdicts: Iterable[Verdict]) -> Verdict:
    """取最强结论（ERROR 永远赢）。"""
    best = Verdict.ALLOW
    for v in verdicts:
        if _ORDER[v] > _ORDER[best]:
            best = v
    return best


def is_blocking(v: Verdict) -> bool:
    """是否阻断动作（DENY / ERROR 才算硬阻断，ASK 是等待）。"""
    return v in (Verdict.DENY, Verdict.ERROR)


def is_fail_closed(v: Verdict) -> bool:
    """没有人工批准时是否应阻断：DENY / ERROR / ASK 都阻断。"""
    return v in (Verdict.DENY, Verdict.ERROR, Verdict.ASK)
