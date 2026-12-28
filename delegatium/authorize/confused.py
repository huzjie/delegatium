"""混淆代理（confused deputy）检测。

问题模型：一个「低权限」的智能体拿着一条**高权限链条**的凭证，
去调另一个「高权限」的服务；服务看的是凭证，而不是「谁在调用」。
这就是 OAuth 里那个经典问题：资源服务器没法区分「代理本人」和「代表用户的代理」。

三条可判定特征（全部基于链本身，不需要额外状态）：
  1. 链末端 subject 与请求 actor 不一致（有人拿着别人的链来用）
  2. actor 的主体类型是 agent，但链根（root_principal）是 human/service
     —— 人把权限委派给了 agent，agent 又让「另一个 agent」代做
  3. 链上出现了两处「issue→subject」角色反转的跨主体名（同一名义上的
     subject 在中段既是 issuer 又是 subject 的同名不同人）

本模块输出 ConfusedDeputyReport.suspicious（0..1 风险分），
由调用方决定是 DENY 还是 ASK。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..contract.models import Chain, Request


@dataclass
class ConfusedDeputyReport:
    suspicious: float = 0.0
    reasons: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"suspicious": round(self.suspicious, 3),
                "reasons": list(self.reasons)}

    def is_suspicious(self, threshold: float = 0.5) -> bool:
        return self.suspicious >= threshold


def detect_confused_deputy(req: Request, chain: Optional[Chain]) -> ConfusedDeputyReport:
    """返回混淆代理风险报告。"""
    rep = ConfusedDeputyReport()
    if chain is None or not chain.delegations:
        return rep

    leaf = chain.leaf()
    root = chain.delegations[0]

    # 1) 请求的 actor 不是链末端 subject
    if leaf and req.actor and leaf.subject != req.actor:
        if leaf.subject and leaf.subject != req.actor:
            rep.suspicious = max(rep.suspicious, 0.75)
            rep.reasons.append(
                "请求 actor=%s 与链末端 subject=%s 不一致（拿了别人的链）"
                % (req.actor, leaf.subject))

    # 2) 链根是人，但末端是 agent，且 actor 是另一个 agent
    if root.issuer != leaf.subject and req.actor and req.actor != root.issuer:
        # 身份名义链：root(人) → ... → leaf(agent) → actor(agent)
        # 代理链本身合法；可疑点在「actor 不是链上任何一段的 subject」
        subjects = {d.subject for d in chain.delegations}
        if req.actor not in subjects:
            rep.suspicious = max(rep.suspicious, 0.6)
            rep.reasons.append(
                "actor=%s 不是链上任何一段的 subject（名字对不上）"
                % req.actor)

    # 3) 角色反转：某段 issuer 出现在别段的 subject（同名不同角色）
    issuers = {d.issuer for d in chain.delegations}
    subjects = {d.subject for d in chain.delegations}
    both = issuers & subjects
    if both:
        rep.suspicious = max(rep.suspicious, 0.4)
        rep.reasons.append("链上主体 %s 同时出现在 issuer 与 subject（角色反转）"
                           % ", ".join(sorted(both)))

    # 4) 同一条链被多个不同 actor 复用（调用方传入时会把 req.actor 变）
    #    这在链本身上看不出来 —— 留给 Correlator / 账本按 chain_digest 聚合。

    return rep
