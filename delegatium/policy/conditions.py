"""条件求值：每条规则 when 里的键 → 布尔。

条件求值是**纯函数**（不读写任何状态），所以可以用固定上下文单测。
未知条件键不会走到这里 —— rules 加载时已按白名单拒绝（PolicyError）。

上下文 Context（dict）的键见 policy.evaluator.build_context。
"""

from __future__ import annotations

from typing import Any, Dict

from ..contract.patterns import match_segments

KNOWN_CONDITIONS = (
    "any", "kind", "min_weight", "capability", "capability_kind",
    "target", "issuer", "subject", "depth", "actor", "request_kind",
    "session", "tag", "chain_has", "action_kind",
)


def _as_bool_str(v: Any) -> str:
    return "" if v is None else str(v)


def evaluate_condition(key: str, expected: Any, ctx: Dict[str, Any]) -> bool:
    """求值单个条件键；未知键抛 KeyError（rules 层已拦，这里防御性抛）。"""
    if key == "any":
        return bool(expected)
    if key == "kind":
        # 规则的 kind 可以是字符串，也可以是一个列表（任一命中）
        kinds = [expected] if isinstance(expected, str) else list(expected)
        return _as_bool_str(ctx.get("kind")) in [
            _as_bool_str(k) for k in kinds]
    if key == "min_weight":
        try:
            return float(ctx.get("weight", 0.0)) >= float(expected)
        except (TypeError, ValueError):
            return False
    if key == "capability":
        cap = ctx.get("capability") or ""
        if isinstance(expected, (list, tuple)):
            return any(str(e).lower() in str(cap).lower() for e in expected)
        return str(expected).lower() in str(cap).lower()
    if key == "capability_kind":
        ck = str(ctx.get("capability_kind") or "").lower()
        if isinstance(expected, (list, tuple)):
            return ck in [str(e).lower() for e in expected]
        return ck == str(expected).lower()
    if key == "target":
        tgt = str(ctx.get("target") or "")
        if isinstance(expected, (list, tuple)):
            return any(match_segments(str(p), tgt) for p in expected)
        return match_segments(str(expected), tgt)
    if key == "issuer":
        return _as_bool_str(ctx.get("issuer")) == _as_bool_str(expected)
    if key == "subject":
        return _as_bool_str(ctx.get("subject")) == _as_bool_str(expected)
    if key == "depth":
        try:
            return int(ctx.get("depth", 0)) >= int(expected)
        except (TypeError, ValueError):
            return False
    if key == "actor":
        return _as_bool_str(ctx.get("actor")) == _as_bool_str(expected)
    if key == "request_kind":
        rk = str(ctx.get("request_kind") or "").lower()
        if isinstance(expected, (list, tuple)):
            return rk in [str(e).lower() for e in expected]
        return rk == str(expected).lower()
    if key == "session":
        return _as_bool_str(ctx.get("session")) == _as_bool_str(expected)
    if key == "tag":
        tags = ctx.get("tags") or []
        return any(str(expected) == str(t) for t in tags)
    if key == "chain_has":
        # 链上是否出现过某能力（被某条凭证覆盖）
        chain_caps = ctx.get("chain_caps") or []
        want = str(expected)
        return any(want == str(c) for c in chain_caps)
    if key == "action_kind":
        return _as_bool_str(ctx.get("action_kind")) == _as_bool_str(expected)
    raise KeyError("未知条件键：%r" % key)
