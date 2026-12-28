"""领域模型：Principal / Capability / Delegation / Chain / Request / Decision。

全部 frozen dataclass：数据不可变，审计才说得清「当时喂进去的就是这份」。

设计要点：
  * Capability 是「动作 + 资源 + 可选约束」三段式，而不是一个字符串。
    字符串能力（如 "fs:read:/work/**"）在比较、求交、衰减时都要重新解析，
    parse 一次后到处解析是最常见的静默 bug 来源；所以这里先解析成对象。
  * Delegation 的不可变字段（issuer/subject/caps/not_before/not_after/
    depth_left/budget/max_depth）连同 signature 一起被签名覆盖，
    改任何一个字段签名都对不上。
  * Request 是「某智能体想做什么」，带父链引用，求值器据此找链条。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .canonical import canonical_digest


# ---------------------------------------------------------------------------
# Principal：人 / 服务 / 智能体
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Principal:
    """签名主体。id 全局唯一（建议 `iss:xxx` / `usr:xxx` / `svc:xxx` / `agt:xxx`）。"""

    id: str
    kind: str = "agent"        # human | service | agent | system
    display: str = ""
    org: str = ""
    keys: Tuple[str, ...] = ()   # 该主体持有的密钥 id（轮换时可以有多个）
    tags: Tuple[str, ...] = ()
    pid_hash: str = ""           # 可选：主体身份内容指纹

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id, "kind": self.kind, "display": self.display,
            "org": self.org, "keys": list(self.keys),
            "tags": list(self.tags), "pid_hash": self.pid_hash,
        }

    def is_agent(self) -> bool:
        return self.kind == "agent"

    def is_human(self) -> bool:
        return self.kind == "human"


# ---------------------------------------------------------------------------
# Capability：能力 = 动词 + 资源模式 + 可选约束
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Capability:
    """一条能力声明。

    kind   : read | write | execute | delete | send | approve | invoke | admin
    target : 资源模式（库名 / 路径 / 域名 / 工具名 / 主题），可带 `*` `**`
    constraints : 附加约束（如 region=cn-north、max_rows=1000）

    `covers` 判断「本能力是否覆盖另一条能力」用于作用域收紧：
    只有 kind 相同或更强、target 更宽、约束更松才算覆盖。
    """

    kind: str
    target: str = "*"
    constraints: Tuple[Tuple[str, str], ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind, "target": self.target,
            "constraints": {k: v for k, v in self.constraints},
        }

    def to_str(self) -> str:
        """规范文本形态 `kind:target`（约束以 `?k=v` 附加）。"""
        base = "%s:%s" % (self.kind, self.target)
        if self.constraints:
            q = "&".join("%s=%s" % (k, v) for k, v in
                         sorted(self.constraints))
            base += "?" + q
        return base

    def __str__(self) -> str:
        return self.to_str()

    def digest(self) -> str:
        return canonical_digest(self.to_dict())

    # --- 语义辅助 ---

    def target_is_wildcard(self) -> bool:
        return "*" in self.target or "?" in self.target

    def normalized_kind(self) -> str:
        """别名归一：rw→write，r→read，exec→execute，del→delete。"""
        k = (self.kind or "").strip().lower()
        return {
            "r": "read", "w": "write", "rw": "write",
            "exec": "execute", "execution": "execute",
            "del": "delete", "remove": "delete",
            "post": "send", "publish": "send",
            "call": "invoke", "run": "invoke",
        }.get(k, k)


# ---------------------------------------------------------------------------
# Delegation：一张可验证的委派凭证
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Delegation:
    """一次委派：issuer 把 caps 的「一个子集」授予 subject。

    字段释义：
      id         本凭证的确定性 id（由内容摘要推导，同内容同 id）
      issuer     签发者 principal id
      subject    受体 principal id
      caps       授予的能力集合（必须是 issuer 能力的子集）
      not_before / not_after   有效期（ISO8601 字符串）
      max_depth  本凭证之后还能再往下委派几层（0 表示终止）
      depth_left 剩余深度（递减；与 max_depth 同用避免歧义）
      budget     剩余预算（token / 调用次数 / 金额）
      require_approval  这些能力必须人工批准（敏感能力「人门」）
      parent     父凭证 id（空表示根委派）
      signature  对 canonical(payload_without_sig) 的 HMAC-SHA256
      meta       附加信息
    """

    id: str
    issuer: str
    subject: str
    caps: Tuple[Capability, ...] = ()
    not_before: str = ""
    not_after: str = ""
    max_depth: int = 0
    depth_left: int = 0
    budget: Tuple[Tuple[str, str], ...] = ()   # 预算条目（如 ("tokens","10000")）
    require_approval: Tuple[str, ...] = ()     # 这些能力的能力族需要人工批准
    parent: str = ""
    signature: str = ""
    meta: Dict[str, Any] = field(default_factory=dict)

    # --- 序列化（签名覆盖除 signature 外的全部字段）---

    def payload(self) -> Dict[str, Any]:
        return {
            "id": self.id, "issuer": self.issuer, "subject": self.subject,
            "caps": [c.to_dict() for c in self.caps],
            "not_before": self.not_before, "not_after": self.not_after,
            "max_depth": self.max_depth, "depth_left": self.depth_left,
            "budget": [list(b) for b in self.budget],
            "require_approval": list(self.require_approval),
            "parent": self.parent,
            "meta": dict(self.meta),
        }

    def to_dict(self) -> Dict[str, Any]:
        d = self.payload()
        d["signature"] = self.signature
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Delegation":
        caps = tuple(Capability(
            kind=str(c.get("kind", "")),
            target=str(c.get("target", "*")),
            constraints=tuple(sorted((c.get("constraints") or {}).items())))
            for c in (data.get("caps") or []))
        budget = tuple((str(k), str(v))
                       for k, v in (data.get("budget") or {}).items()) \
            if isinstance(data.get("budget"), dict) else tuple(
                tuple(x) for x in (data.get("budget") or []))  # type: ignore
        return cls(
            id=str(data.get("id", "")),
            issuer=str(data.get("issuer", "")),
            subject=str(data.get("subject", "")),
            caps=caps,
            not_before=str(data.get("not_before", "")),
            not_after=str(data.get("not_after", "")),
            max_depth=int(data.get("max_depth", 0)),
            depth_left=int(data.get("depth_left", data.get("max_depth", 0))),
            budget=tuple((str(a), str(b)) for a, b in budget),
            require_approval=tuple(str(x) for x in
                                   (data.get("require_approval") or [])),
            parent=str(data.get("parent", "")),
            signature=str(data.get("signature", "")),
            meta=dict(data.get("meta") or {}),
        )

    def digest(self) -> str:
        """凭证内容摘要（不含 signature —— 签名不能覆盖自己）。"""
        return canonical_digest(self.payload())

    def with_signature(self, sig: str) -> "Delegation":
        return Delegation(
            id=self.id, issuer=self.issuer, subject=self.subject,
            caps=self.caps, not_before=self.not_before,
            not_after=self.not_after, max_depth=self.max_depth,
            depth_left=self.depth_left, budget=self.budget,
            require_approval=self.require_approval, parent=self.parent,
            signature=sig, meta=dict(self.meta),
        )


# ---------------------------------------------------------------------------
# Chain：从根到当前凭证的路径
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Chain:
    """一条委派链：root（无父） → ... → leaf。

    链条是**有序**的：index 0 是根，最后一个是被求值的凭证。
    不变式：chain[i].parent == chain[i-1].id ∧ chain[i].issuer == chain[i-1].subject。
    """

    delegations: Tuple[Delegation, ...] = ()
    root_principal: str = ""

    def __len__(self) -> int:
        return len(self.delegations)

    def __iter__(self):
        return iter(self.delegations)

    def leaf(self) -> Optional[Delegation]:
        return self.delegations[-1] if self.delegations else None

    def by_id(self, did: str) -> Optional[Delegation]:
        for d in self.delegations:
            if d.id == did:
                return d
        return None

    def ids(self) -> List[str]:
        return [d.id for d in self.delegations]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "root_principal": self.root_principal,
            "delegations": [d.to_dict() for d in self.delegations],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Chain":
        return cls(
            root_principal=str(data.get("root_principal", "")),
            delegations=tuple(Delegation.from_dict(x)
                              for x in (data.get("delegations") or [])),
        )

    def digest(self) -> str:
        return canonical_digest(self.to_dict())


# ---------------------------------------------------------------------------
# Request：一条待授权的动作请求
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Request:
    """「主体 actor 想对 target 做 kind 这件事」。

    actor 一般是链末端的 subject；chain 引用该角色的委派链。
    """

    actor: str
    kind: str
    target: str = ""
    args: Dict[str, Any] = field(default_factory=dict)
    chain_id: str = ""
    session: str = "default"
    ts: str = ""
    budget_cost: Tuple[Tuple[str, str], ...] = ()
    tags: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "actor": self.actor, "kind": self.kind, "target": self.target,
            "args": dict(self.args), "chain_id": self.chain_id,
            "session": self.session, "ts": self.ts,
            "budget_cost": {k: v for k, v in self.budget_cost},
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Request":
        bc = data.get("budget_cost") or {}
        items = tuple((str(k), str(v)) for k, v in bc.items()) \
            if isinstance(bc, dict) else tuple(tuple(x) for x in bc)
        return cls(
            actor=str(data.get("actor", "")),
            kind=str(data.get("kind", "")),
            target=str(data.get("target", "")),
            args=dict(data.get("args") or {}),
            chain_id=str(data.get("chain_id", "")),
            session=str(data.get("session", "default")),
            ts=str(data.get("ts", "")),
            budget_cost=items,
            tags=tuple(str(x) for x in (data.get("tags") or [])),
        )

    def digest(self) -> str:
        return canonical_digest(self.to_dict())


# ---------------------------------------------------------------------------
# Finding / Decision：求值输出
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Finding:
    """一条求值发现：规则/检查器命中的事实。"""

    rule_id: str
    kind: str                 # scope | expiry | signature | budget | approval | note
    detail: str
    verdict: str = "allow"    # 该发现诉求的结论（allow/ask/deny/error）
    weight: float = 0.0
    capability: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"rule_id": self.rule_id, "kind": self.kind,
                "detail": self.detail, "verdict": self.verdict,
                "weight": round(self.weight, 3),
                "capability": self.capability}


@dataclass(frozen=True)
class Decision:
    """授权结论：verdict + 原因 + 命中的发现 + 链摘要。"""

    verdict: str = "allow"
    reasons: Tuple[str, ...] = ()
    findings: Tuple[Finding, ...] = ()
    chain_digest: str = ""
    rule_ids: Tuple[str, ...] = ()
    approval_required: Tuple[str, ...] = ()
    budget_after: Tuple[Tuple[str, str], ...] = ()
    digest: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict, "reasons": list(self.reasons),
            "findings": [f.to_dict() for f in self.findings],
            "chain_digest": self.chain_digest,
            "rule_ids": list(self.rule_ids),
            "approval_required": list(self.approval_required),
            "budget_after": {k: v for k, v in self.budget_after},
            "digest": self.digest,
        }

    def allowed(self) -> bool:
        return self.verdict == "allow"

    def needs_approval(self) -> bool:
        return self.verdict == "ask"
