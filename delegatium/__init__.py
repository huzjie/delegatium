"""delegatium —— Agent 身份委派链编译器。

把「这个智能体能不能代表我、还能代表我到什么程度」从提示词里挪出来，
编译成一条**可验证、可衰减、可审计**的委派链：

    root（人/服务）
      └─ deleg_1（作用域收紧、有效期更短）
            └─ deleg_2（再收紧、再缩短）
                  └─ 智能体行为

一次委派是一张**可验证凭证**（VC 风格 payload + HMAC-SHA256 签名），
证据链上写清楚 签发者 → 受体、能力子集（不可放大）、期限、
委托深度、预算、必须人工批准的敏感能力。

零第三方依赖（纯 Python 标准库）· Python 3.9+。
"""

from __future__ import annotations

__version__ = "1.0.0"
__title__ = "delegatium"
__description__ = "Agent identity delegation-chain compiler"
__author__ = "delegatium contributors"
