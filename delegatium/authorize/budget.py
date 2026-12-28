"""预算账本：链上每条凭证的预算条目（tokens / calls / usd）→ 履约消耗。

设计：预算按**链摘要**聚合（同一条链共享一份已用额度）。
取值语义：
  * 没用过的条目：已用 = 0
  * 超过预算：拒绝（由 authorize 的 budget 检查负责，这里只记账）
  * 预算条目不支持负数（消耗）；负数会把额度越用越多，必须拒绝。

BudgetLedger 是可持久化的（to_dict / from_dict）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple


@dataclass(frozen=True)
class Provider:
    """预算条目（读侧）。"""

    key: str
    value: float

    def to_dict(self) -> Dict[str, Any]:
        return {"key": self.key, "value": self.value}


class BudgetLedger:
    """chain_digest → {条目: 已用}。"""

    def __init__(self) -> None:
        self._used: Dict[str, Dict[str, float]] = {}

    def used(self, chain_digest: str) -> Dict[str, float]:
        return dict(self._used.get(chain_digest, {}))

    def consume(self, chain_digest: str, key: str, amount: float) -> float:
        if amount < 0:
            raise ValueError("预算消耗不能为负：%r" % amount)
        bucket = self._used.setdefault(chain_digest, {})
        bucket[key] = bucket.get(key, 0.0) + float(amount)
        return bucket[key]

    def remaining(self, chain_digest: str, caps: Iterable[Tuple[str, str]]
                  ) -> Dict[str, float]:
        used = self._used.get(chain_digest, {})
        out: Dict[str, float] = {}
        for k, v in caps:
            try:
                cap = float(v)
            except ValueError:
                continue
            out[k] = max(0.0, cap - used.get(k, 0.0))
        return out

    def snapshot(self) -> Dict[str, Any]:
        return {"used": {k: dict(v) for k, v in self._used.items()}}

    def load(self, data: Dict[str, Any]) -> None:
        self._used = {k: dict(v) for k, v in
                      (data.get("used") or {}).items()}

    def __len__(self) -> int:
        return sum(len(v) for v in self._used.values())
