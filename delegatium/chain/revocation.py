"""撤销：按凭证 id（可带时间戳）标记失效；撤销是对「整条链」的。

语义：
  * 撤销一条凭证 → 以它为根的整条后续链都失效（不是只撤销它自己）。
  * 撤销条目带 ts；replay 时可查「撤销发生在构造之前还是之后」。
  * 撤销列表本身也有哈希链（可选）——本项目简化：撤销列表的可信由账本保证。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Tuple

from ..contract.models import Chain


@dataclass(frozen=True)
class RevocationEntry:
    delegation_id: str
    reason: str = ""
    ts: str = ""
    by: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {"delegation_id": self.delegation_id, "reason": self.reason,
                "ts": self.ts, "by": self.by}


class RevocationList:
    """可撤销凭证的集合（id → RevocationEntry）。"""

    def __init__(self, entries: Iterable[RevocationEntry] = ()) -> None:
        self._items: Dict[str, RevocationEntry] = {}
        for e in entries:
            self._items[e.delegation_id] = e

    def revoke(self, delegation_id: str, reason: str = "", ts: str = "",
               by: str = "") -> RevocationEntry:
        e = RevocationEntry(delegation_id=delegation_id, reason=reason,
                            ts=ts, by=by)
        self._items[delegation_id] = e
        return e

    def is_revoked(self, delegation_id: str) -> bool:
        return delegation_id in self._items

    def entry(self, delegation_id: str) -> Optional[RevocationEntry]:
        return self._items.get(delegation_id)

    def revoked_in_chain(self, chain: Chain) -> List[RevocationEntry]:
        """链上任意一段被撤销 → 返回这些撤销条目（整条链失效）。"""
        out: List[RevocationEntry] = []
        for d in chain.delegations:
            e = self._items.get(d.id)
            if e is not None:
                out.append(e)
        return out

    def __len__(self) -> int:
        return len(self._items)

    def ids(self) -> List[str]:
        return sorted(self._items)

    def to_dict(self) -> Dict[str, Any]:
        return {"entries": [self._items[k].to_dict()
                            for k in sorted(self._items)]}

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RevocationList":
        return cls(RevocationEntry(**x) for x in (data.get("entries") or []))
