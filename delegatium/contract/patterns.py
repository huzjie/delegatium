"""段级通配匹配：`*` 只吃一段、`**` 吃任意多段（含零段）。

为什么不能用 fnmatch：
  fnmatch 把 `*` 翻成 `.*`，会跨 `/` —— `fs:read:/work/*` 会意外覆盖
  `/work/sub/a.csv`。这是安全方向上的放宽（scope 放大），绝不能接受。
  所以自己按段匹配：先把模式按 `/` 切段，再逐段比较。
"""

from __future__ import annotations

from typing import Tuple


def _seg_match(pat: str, text: str) -> bool:
    """段内通配：`*` 任意长度，`?` 单字符，其余字面。"""
    if pat == "*":
        return True
    i = j = 0
    star = -1
    match = 0
    while i < len(text):
        if j < len(pat) and (pat[j] == "?" or pat[j] == text[i]):
            i += 1
            j += 1
        elif j < len(pat) and pat[j] == "*":
            star = j
            match = i
            j += 1
        elif star != -1:
            j = star + 1
            match += 1
            i = match
        else:
            return False
    while j < len(pat) and pat[j] == "*":
        j += 1
    return j == len(pat)


def _split(path: str) -> Tuple[str, ...]:
    """切段并去掉前导空段（`/a/b` → ("a","b")）；保留尾部空段不丢信息。"""
    parts = path.split("/")
    out = [p for p in parts]
    # 去掉前导空段（绝对路径的前导 /）
    while out and out[0] == "":
        out.pop(0)
    return tuple(out)


def match_segments(pattern: str, target: str,
                   sep: str = "/") -> bool:
    """段级匹配：`*` 一段，`**` 任意多段（含零段）。

    纯通配特判必须在前导 `/` 比较之前 —— 否则 `**` 匹配不到 `/a/b/c`。
    """
    if pattern == "*" or pattern == "**":
        return True
    if sep != "/":
        p = pattern.replace(sep, "/")
        t = target.replace(sep, "/")
    else:
        p, t = pattern, target
    pp = _split(p)
    tt = _split(t)
    return _match_segs(pp, 0, tt, 0)


def _match_segs(pp: Tuple[str, ...], pi: int,
                tt: Tuple[str, ...], ti: int) -> bool:
    while pi < len(pp):
        if pp[pi] == "**":
            # 吃掉 0 段或多段
            if _match_segs(pp, pi + 1, tt, ti):
                return True
            if ti >= len(tt):
                return False
            return _match_segs(pp, pi, tt, ti + 1)
        if ti >= len(tt):
            return False
        if not _seg_match(pp[pi], tt[ti]):
            return False
        pi += 1
        ti += 1
    return ti == len(tt)
