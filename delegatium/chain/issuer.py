"""签发器：root / child 委派的构造 + 衰减校验 + 签名。

签发是「唯一能放大权限的地方」—— 所以这里的每一步都是防守：
  1. 子能力必须 ⊆ 父能力（caps.covers）
  2. 子深度 ≤ 父剩余深度 - 1
  3. 子预算 ≤ 父剩余预算（逐条目 min）
  4. 子有效期必须落在父的有效期窗口内（不能比父活得更久）
  5. 签发后立即重新分配 depth_left（= max_depth）并签名
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..caps.algebra import covers, parse_capabilities
from ..caps.attenuate import clamp_budget, clamp_depth
from ..contract.canonical import short_id
from ..contract.errors import ChainError, ScopeError, TimeError
from ..contract.models import Capability, Delegation
from .signing import KeyRing, sign_delegation


def new_id(issuer: str, subject: str, caps: Iterable[Capability],
           not_before: str, not_after: str, parent: str = "",
           salt: str = "") -> str:
    """确定性 id：同内容同 id；salt 用于区分内容相同的两次签发。"""
    body = {
        "issuer": issuer, "subject": subject,
        "caps": [c.to_dict() for c in caps],
        "not_before": not_before, "not_after": not_after,
        "parent": parent, "salt": salt,
    }
    return "dlg_" + short_id(body, 16)


def _cap_list(raw) -> Tuple[Capability, ...]:
    if raw is None:
        return ()
    if isinstance(raw, Capability):
        return (raw,)
    return parse_capabilities(raw)


def _check_time_window(parent: Optional[Delegation],
                       not_before: str, not_after: str) -> None:
    """子凭证的有效期必须落在父的有效期窗口内（父活着的时候子才能活着）。"""
    if not not_before or not not_after:
        raise TimeError("凭证必须有 not_before 与 not_after")
    if not_before >= not_after:
        raise TimeError("not_before(%s) 必须早于 not_after(%s)"
                        % (not_before, not_after))
    if parent is None:
        return
    if parent.not_before and not_before < parent.not_before:
        raise TimeError("子凭证的 not_before(%s) 早于父(%s)"
                        % (not_before, parent.not_before))
    if parent.not_after and not_after > parent.not_after:
        raise TimeError("子凭证的 not_after(%s) 晚于父(%s)"
                        % (not_after, parent.not_after))


def _check_scope(parent: Optional[Delegation],
                 caps: Tuple[Capability, ...]) -> None:
    if parent is None:
        return
    bad = [c for c in caps if not any(covers(p, c) for p in parent.caps)]
    if bad:
        raise ScopeError("子委派放大了能力：%s"
                         % ", ".join(c.to_str() for c in bad))


def issue_root(*, issuer: str, subject: str, caps: Sequence,
               not_before: str, not_after: str, max_depth: int = 1,
               budget: Iterable[Tuple[str, str]] = (),
               require_approval: Iterable[str] = (),
               keyring: KeyRing, key_id: str = "",
               meta: Optional[Dict[str, Any]] = None,
               salt: str = "") -> Delegation:
    """签发根委派（无父）。"""
    cap_tuple = _cap_list(caps)
    _check_time_window(None, not_before, not_after)
    if max_depth < 0:
        raise ValueError("max_depth 不能为负：%r" % max_depth)
    did = new_id(issuer, subject, cap_tuple, not_before, not_after,
                 parent="", salt=salt)
    d = Delegation(
        id=did, issuer=issuer, subject=subject, caps=cap_tuple,
        not_before=not_before, not_after=not_after,
        max_depth=int(max_depth), depth_left=int(max_depth),
        budget=tuple((str(k), str(v)) for k, v in budget),
        require_approval=tuple(str(x) for x in require_approval),
        parent="", meta=dict(meta or {}))
    secret = _secret_for(keyring, issuer, key_id)
    return sign_delegation(d, secret)


def issue_child(*, parent: Delegation, subject: str, caps: Sequence,
                not_before: str, not_after: str, max_depth: int = 0,
                budget: Iterable[Tuple[str, str]] = (),
                require_approval: Optional[Iterable[str]] = None,
                keyring: KeyRing, key_id: str = "",
                meta: Optional[Dict[str, Any]] = None,
                salt: str = "") -> Delegation:
    """签发子委派：先做三项衰减校验，再签名。

    require_approval 不传时继承父的（敏感能力契约沿链传递）。
    """
    cap_tuple = _cap_list(caps)
    _check_scope(parent, cap_tuple)
    _check_time_window(parent, not_before, not_after)

    max_d = clamp_depth(parent, max_depth)
    # 子预算：显式给了就 clamp 到父剩余额度内；没给就继承父的
    req_budget = [tuple(x) for x in budget] if budget else []
    bud = clamp_budget(parent, req_budget) if req_budget \
        else tuple(parent.budget)

    req_appr = (tuple(str(x) for x in require_approval)
                if require_approval is not None
                else tuple(parent.require_approval))

    did = new_id(parent.issuer, subject, cap_tuple, not_before, not_after,
                 parent=parent.id, salt=salt)
    d = Delegation(
        id=did, issuer=parent.subject, subject=subject, caps=cap_tuple,
        not_before=not_before, not_after=not_after,
        max_depth=max_d, depth_left=max_d, budget=bud,
        require_approval=req_appr, parent=parent.id,
        meta=dict(meta or {}))
    secret = _secret_for(keyring, parent.subject, key_id)
    return sign_delegation(d, secret)


def _secret_for(keyring: KeyRing, principal: str, key_id: str = "") -> str:
    """取签发密钥：指定 key_id 用指定的，否则用当前签发 key。"""
    if key_id:
        s = keyring.secret_for(principal, key_id)
        if s is None:
            raise ChainError("主体 %s 没有密钥 %s" % (principal, key_id))
        return s
    cur = keyring.current(principal)
    if cur is None:
        raise ChainError("主体 %s 在 keyring 里没有密钥，无法签发" % principal)
    return cur[1]
