"""哈希链账本：每条记录算 entry_hash = sha256(seq|ts|kind|subject|digest|verdict|prev_hash)。

三条边界（可复用经验，来自前几天的挖坑）：
  1. 改字段 / 删条目 / 断链全抓得到；但改首条（GENESIS 锚点）只断锚点、
     不解后续链接 —— 所以整链可信还需要锚点来源（写入 GRANT 时记录）。
  2. append-only JSONL：崩溃安全（一行一条，损坏行可检出）。
  3. seq 必须严格递增（seq 乱了说明有人删了条目再追加）。
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

GENESIS = "0" * 64


@dataclass(frozen=True)
class LedgerEntry:
    seq: int
    ts: str
    kind: str            # authorize | delegate | revoke | grant
    subject: str
    digest: str
    verdict: str
    prev_hash: str
    entry_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "seq": self.seq, "ts": self.ts, "kind": self.kind,
            "subject": self.subject, "digest": self.digest,
            "verdict": self.verdict, "prev_hash": self.prev_hash,
            "entry_hash": self.entry_hash,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LedgerEntry":
        return cls(
            seq=int(data.get("seq", 0)), ts=str(data.get("ts", "")),
            kind=str(data.get("kind", "")),
            subject=str(data.get("subject", "")),
            digest=str(data.get("digest", "")),
            verdict=str(data.get("verdict", "")),
            prev_hash=str(data.get("prev_hash", "")),
            entry_hash=str(data.get("entry_hash", "")))


def compute_entry_hash(seq: int, ts: str, kind: str, subject: str,
                       digest: str, verdict: str, prev_hash: str) -> str:
    """固定字段序的 sha256 —— 字段序变了，历史条目全部对不上。"""
    material = "|".join([str(seq), ts, kind, subject, digest, verdict,
                         prev_hash])
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


class HashChainLedger:
    """追加式哈希链账本；可落盘为 JSONL（一行一条）。"""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path
        self._entries: List[LedgerEntry] = []
        if path and os.path.isfile(path):
            self._load()

    # --- 读 ---

    @property
    def entries(self) -> Tuple[LedgerEntry, ...]:
        return tuple(self._entries)

    def __len__(self) -> int:
        return len(self._entries)

    def head(self) -> str:
        return self._entries[-1].entry_hash if self._entries else GENESIS

    def last_seq(self) -> int:
        return self._entries[-1].seq if self._entries else 0

    # --- 写 ---

    def append(self, *, kind: str, subject: str, digest: str,
               verdict: str, ts: str = "") -> LedgerEntry:
        seq = self.last_seq() + 1
        prev = self.head()
        e = LedgerEntry(
            seq=seq, ts=ts, kind=kind, subject=subject, digest=digest,
            verdict=verdict, prev_hash=prev,
            entry_hash=compute_entry_hash(seq, ts, kind, subject, digest,
                                          verdict, prev))
        self._entries.append(e)
        if self.path:
            self._append_line(e)
        return e

    def _append_line(self, e: LedgerEntry) -> None:
        d = os.path.dirname(os.path.abspath(self.path))
        if d and not os.path.isdir(d):
            os.makedirs(d, exist_ok=True)
        with open(self.path, "a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(e.to_dict(), ensure_ascii=False,
                               sort_keys=True) + "\n")

    def _load(self) -> None:
        with open(self.path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except Exception:
                    continue
                self._entries.append(LedgerEntry.from_dict(data))

    # --- 校验 ---

    def verify(self) -> Dict[str, Any]:
        """校验整条链：seq 连续、prev_hash 接得上、entry_hash 可复算。"""
        errors: List[str] = []
        prev = GENESIS
        for i, e in enumerate(self._entries):
            if e.seq != i + 1:
                errors.append("seq 不连续：第 %d 条 seq=%d" % (i + 1, e.seq))
            if e.prev_hash != prev:
                errors.append("第 %d 条 prev_hash 不接（%s… != %s…）"
                              % (e.seq, e.prev_hash[:8], prev[:8]))
            want = compute_entry_hash(e.seq, e.ts, e.kind, e.subject,
                                      e.digest, e.verdict, e.prev_hash)
            if want != e.entry_hash:
                errors.append("第 %d 条 entry_hash 对不上（内容被改过）"
                              % e.seq)
            prev = e.entry_hash
        return {"ok": not errors, "entries": len(self._entries),
                "head": self.head(), "errors": errors}

    def to_jsonl(self) -> str:
        return "\n".join(json.dumps(e.to_dict(), ensure_ascii=False,
                                    sort_keys=True)
                         for e in self._entries)

    def load_jsonl(self, text: str) -> None:
        self._entries = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                self._entries.append(LedgerEntry.from_dict(json.loads(line)))
            except Exception:
                continue


def verify_ledger(entries: Iterable[LedgerEntry]) -> Dict[str, Any]:
    """对一组（无状态）条目做链校验（用于已持久化数据的离线复核）。"""
    led = HashChainLedger()
    led._entries = list(entries)
    return led.verify()
