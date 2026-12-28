"""异常层级：每一类失败都有代码与可读的原因。

为什么每类失败都要独立成类而不是抛 ValueError：
  授权失败的原因决定「接下来怎么做」——
    ScopeError      → 拒绝，告诉调用方缺哪个能力
    SignatureError  → 拒绝，签名校验失败（篡改或密钥不对）
    ChainError      → 拒绝，链条本身不成立（断裂/重放/顺序错）
    BudgetError     → 拒绝，额度用尽
    TimeError       → 拒绝，凭证不在有效期内
    PolicyError     → ERROR，策略文件写坏了（不是「确认拒绝」）
  把所有失败都当 ValueError，调用方只能一刀切当成 ERROR，运维看不到区别。
"""

from __future__ import annotations


class DelegatiumError(Exception):
    """所有异常的共同基类。"""

    code = "DG-GENERIC"

    def __init__(self, message: str = "", code: str = "") -> None:
        super().__init__(message)
        if code:
            self.code = code
        self.message = message

    def __str__(self) -> str:
        return "[%s] %s" % (self.code, self.message) if self.message \
            else self.code


class CapabilityError(DelegatiumError):
    code = "DG-CAPABILITY"


class ScopeError(DelegatiumError):
    """请求的能力超出委派作用域（试图放大权限）。"""

    code = "DG-SCOPE"


class SignatureError(DelegatiumError):
    """签名校验失败。"""

    code = "DG-SIGNATURE"


class ChainError(DelegatiumError):
    """委派链结构不成立（断链 / 重放 / 顺序错 / 深度超限）。"""

    code = "DG-CHAIN"


class PolicyError(DelegatiumError):
    """策略文件/规则写坏（属于求值异常，不是「确认拒绝」）。"""

    code = "DG-POLICY"


class BudgetError(DelegatiumError):
    """预算/额度超限。"""

    code = "DG-BUDGET"


class ApprovalError(DelegatiumError):
    """需要人工批准而没有批准。"""

    code = "DG-APPROVAL"


class TimeError(DelegatiumError):
    """凭证时间窗口非法（未生效 / 已过期 / 时区反了）。"""

    code = "DG-TIME"


class ExpiredError(TimeError):
    code = "DG-EXPIRED"
