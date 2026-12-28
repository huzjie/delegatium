"""内容寻址对象库：sha16 做 key，同内容同 key，读出即校验。

为什么不在账本里直接存明文：
  * 账本里存的是 digest，证据（凭证原文）放对象库 —— 账本小、可快速校验。
  * 内容寻址让「同内容」天然去重。
  * 读出时重新算 digest，被篡改就抛 ObjectTampered（不会静默返回错数据）。
"""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, Optional

from ..contract.errors import DelegatiumError


class ObjectTampered(DelegatiumError):
    code = "DG-TAMPER"


def _key(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


class ObjectStore:
    def __init__(self, root: Optional[str] = None) -> None:
        self.root = root
        self._mem: Dict[str, bytes] = {}
        if root and os.path.isdir(root):
            for name in os.listdir(root):
                p = os.path.join(root, name)
                if os.path.isfile(p) and len(name) == 16:
                    with open(p, "rb") as f:
                        self._mem[name] = f.read()

    def put(self, obj: Any) -> str:
        """存入对象（dict/str/bytes），返回 key。"""
        if isinstance(obj, (bytes, bytearray)):
            data = bytes(obj)
        elif isinstance(obj, str):
            data = obj.encode("utf-8")
        else:
            data = json.dumps(obj, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")).encode("utf-8")
        k = _key(data)
        self._mem[k] = data
        if self.root:
            os.makedirs(self.root, exist_ok=True)
            with open(os.path.join(self.root, k), "wb") as f:
                f.write(data)
        return k

    def get(self, key: str) -> Optional[bytes]:
        data = self._mem.get(key)
        if data is None:
            return None
        if _key(data) != key:
            raise ObjectTampered("对象 %s 内容与寻址不一致（被篡改）" % key)
        return data

    def get_json(self, key: str) -> Optional[Any]:
        raw = self.get(key)
        if raw is None:
            return None
        return json.loads(raw.decode("utf-8"))

    def has(self, key: str) -> bool:
        return key in self._mem

    def __len__(self) -> int:
        return len(self._mem)

    def keys(self):
        return sorted(self._mem)
