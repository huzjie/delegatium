"""规范化 JSON 与稳定摘要。

为什么不用 json.dumps 的默认参数：
  1. dict 的键顺序影响字符串 → 同一份对象两种顺序 → 两个摘要 →
     「同一凭证」被判成「被改过」。所以 sort_keys=True。
  2. 默认分隔符是 `, ` 和 `: `（带空格）→ 换一份实现（比如 JS）算出的
     摘要不一致。所以 separators=(",", ":")。
  3. ensure_ascii=True 会把中文转义 → 跨语言不可读且可能撞车。
  所以这里固定：sort_keys + 紧凑 + UTF-8 不转义。
"""

from __future__ import annotations

import hashlib
import json
from typing import Any


def _default(obj: Any) -> Any:
    """把非 JSON 类型转成可序列化形式（不静默丢弃）。"""
    if isinstance(obj, (set, frozenset)):
        return sorted(obj)
    if isinstance(obj, bytes):
        return {"__bytes__": obj.hex()}
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    if hasattr(obj, "to_dict"):
        return obj.to_dict()
    raise TypeError("不可序列化类型：%r" % type(obj).__name__)


def canonical_json(obj: Any) -> str:
    """排序键 + 紧凑分隔符 + 不转义中文。"""
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), default=_default)


def canonical_digest(obj: Any) -> str:
    """对象级摘要：sha256 前 16 位（十六进制）。"""
    return hashlib.sha256(
        canonical_json(obj).encode("utf-8")).hexdigest()[:16]


def content_hash(text: str) -> str:
    """文本的 sha256 前 32 位。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def stable_hash(obj: Any) -> str:
    """与 canonical_digest 同源，但返回完整 64 位。"""
    return hashlib.sha256(
        canonical_json(obj).encode("utf-8")).hexdigest()


def short_id(obj: Any, n: int = 12) -> str:
    """从对象内容推导短 id（同内容同 id）。"""
    return stable_hash(obj)[:n]
