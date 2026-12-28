"""自检组：委派链（签发 / 验签 / 验证 / 撤销）。"""

from __future__ import annotations

from ..chain.issuer import issue_child, issue_root
from ..chain.revocation import RevocationList
from ..chain.signing import KeyRing, derive_key
from ..chain.validator import validate_chain
from ..contract.errors import ScopeError, TimeError
from ..contract.models import Chain, Delegation
from .registry import CheckResult, group

_NOW = "2026-12-10T00:00:00Z"


def _ring() -> KeyRing:
    kr = KeyRing()
    for p in ("usr:alice", "agt:p", "agt:e"):
        kr.add(p, "k1", derive_key(p))
    return kr


@group("chain", "委派链检查")
def group_chain():
    res = []
    kr = _ring()
    root = issue_root(issuer="usr:alice", subject="agt:p",
                      caps=["read:fs:/work/**"],
                      not_before="2026-12-01T00:00:00Z",
                      not_after="2026-12-31T00:00:00Z",
                      max_depth=2, budget=[("calls", "100")], keyring=kr)
    chain = Chain(delegations=(root,), root_principal="usr:alice")
    rep = validate_chain(chain, kr, now=_NOW)
    res.append(CheckResult("chain/valid-root", rep.ok, "根链验证通过"))

    # 篡改字段 → 签名失败
    bad = Delegation(
        id=root.id, issuer=root.issuer, subject=root.subject,
        caps=root.caps, not_before=root.not_before,
        not_after=root.not_after, max_depth=root.max_depth,
        depth_left=root.depth_left, budget=root.budget,
        require_approval=root.require_approval, parent=root.parent,
        signature=root.signature, meta=dict(root.meta, tampered=True))
    rep2 = validate_chain(Chain(delegations=(bad,),
                                root_principal="usr:alice"), kr, now=_NOW)
    res.append(CheckResult("chain/tamper-detected",
                           not rep2.ok and any(f.kind == "signature"
                                               for f in rep2.findings),
                           "篡改字段 → 签名校验失败"))

    # 子委派能力放大必须被拒
    try:
        issue_child(parent=root, subject="agt:e",
                    caps=["write:db:orders"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2026-12-15T00:00:00Z", max_depth=0, keyring=kr)
        blocked = False
    except ScopeError:
        blocked = True
    res.append(CheckResult("chain/widen-rejected", blocked,
                           "子委派放大 → ScopeError"))

    # 子有效期超过父 → TimeError
    try:
        issue_child(parent=root, subject="agt:e",
                    caps=["read:fs:/work/a.csv"],
                    not_before="2026-12-01T00:00:00Z",
                    not_after="2027-01-15T00:00:00Z", max_depth=0, keyring=kr)
        blocked = False
    except TimeError:
        blocked = True
    res.append(CheckResult("chain/time-expanded-rejected", blocked,
                           "子有效期超出父 → TimeError"))

    # 撤销 → 链失效
    child = issue_child(parent=root, subject="agt:e",
                        caps=["read:fs:/work/a.csv"],
                        not_before="2026-12-01T00:00:00Z",
                        not_after="2026-12-15T00:00:00Z", max_depth=0,
                        keyring=kr)
    ch2 = Chain(delegations=(root, child), root_principal="usr:alice")
    rl = RevocationList()
    rl.revoke(child.id, "compromised", _NOW)
    res.append(CheckResult("chain/revoked-detected",
                           bool(rl.revoked_in_chain(ch2)),
                           "撤销后链被标记失效"))
    return res
