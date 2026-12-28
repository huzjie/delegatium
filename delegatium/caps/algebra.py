"""能力代数：一条能力 = (kind, target, constraints)。

三个基本运算：
  parse       字符串 → Capability（`kind:target?k=v` 或多字段字符串）
  covers(a,b) a 是否覆盖 b —— 用于「父能力必须覆盖子能力，否则是放大」
  intersect   两条能力的公共子集（授权时求「允许 ∩ 请求」）
  attenuate   在签发子委派时把能力收紧到某个子集

语义约定（必须写死，否则各模块各说各话）：
  1. kind 别名归一：r/w/exec/del/post/call → read/write/execute/delete/send/invoke
  2. `read` 只覆盖 `read`；`write` 只覆盖 `write`；`admin` 覆盖任意。
     不存在「write 覆盖 read」这种隐式扩张 —— 读和写是两个独立动作。
  3. target 用段级通配 match_segments（`*` 一段、`**` 多段）。
  4. 约束：a 的约束 ⊆ b 的约束 才算 a 覆盖 b（a 没被约束的地方
     b 也没被约束 → a 更松）。
"""

from __future__ import annotations

from typing import Dict, Iterable, List, Optional, Tuple

from ..contract.models import Capability
from ..contract.patterns import match_segments

KNOWN_KINDS = ("read", "write", "execute", "delete", "send", "invoke",
               "approve", "admin")

# 解析阶段认的动词（含别名）
_KIND_WORDS = set(KNOWN_KINDS) | {"r", "w", "rw", "exec", "del", "post",
                                  "call", "run", "execution", "remove"}

# 更强的动词（用于「父能力必须 ≥ 子能力」的判定）
STRONGER: Dict[str, Tuple[str, ...]] = {
    "admin": KNOWN_KINDS,
    "write": ("write",),
    "read": ("read",),
    "execute": ("execute",),
    "delete": ("delete",),
    "send": ("send",),
    "invoke": ("invoke",),
    "approve": ("approve",),
}


def parse_capability(raw) -> Capability:
    """字符串 → Capability；非法输入抛 ValueError。

    接受：`fs:read:/work/**`、`fs:read:/work/**?region=cn`、dict 形式。
    缺 target 时用 `*`。
    """
    if isinstance(raw, Capability):
        return raw
    if isinstance(raw, dict):
        cons = raw.get("constraints") or {}
        if isinstance(cons, (list, tuple)):
            cons = dict(cons)
        return Capability(
            kind=str(raw.get("kind", "")),
            target=str(raw.get("target", "*")),
            constraints=tuple(sorted((str(k), str(v))
                                     for k, v in cons.items())),
        )
    if not isinstance(raw, str):
        raise ValueError("能力必须是 str 或 dict：%r" % (raw,))
    s = raw.strip()
    if not s:
        raise ValueError("空能力字符串")
    cons: List[Tuple[str, str]] = []
    if "?" in s:
        s, q = s.split("?", 1)
        for kv in q.split("&"):
            if not kv:
                continue
            if "=" not in kv:
                raise ValueError("约束缺 `=`：%r" % kv)
            k, v = kv.split("=", 1)
            cons.append((k.strip(), v.strip()))
    parts = s.split(":", 1)
    if len(parts) == 1:
        kind, target = parts[0], "*"
    else:
        head, rest = parts[0].strip(), parts[1]
        if head.lower() in _KIND_WORDS:
            # 动词前缀式：read:fs:/work/**
            kind, target = head, rest
        else:
            # 资源前缀式：fs:read:/work/**（动词在剩下的第一段里）
            sub = rest.split(":", 1)
            if sub[0].strip().lower() in _KIND_WORDS:
                kind = sub[0]
                target = ":".join([head] + sub[1:]) if len(sub) > 1 else head
            else:
                raise ValueError("能力里找不到动词（kind）：%r" % (raw,))
    kind = kind.strip().lower()
    if not kind:
        raise ValueError("能力缺 kind：%r" % (raw,))
    return Capability(kind=kind, target=target.strip() or "*",
                      constraints=tuple(cons))


def parse_capabilities(raw) -> Tuple[Capability, ...]:
    """列表/字符串 → Capability 元组（保持声明顺序）。"""
    if raw is None:
        return ()
    if isinstance(raw, str):
        items = [x for x in raw.replace("\n", ",").split(",") if x.strip()]
    else:
        items = list(raw)
    return tuple(parse_capability(x) for x in items)


def is_valid_capability(cap: Capability) -> bool:
    """结构合法：kind 是已知种类（或归一后已知），target 非空。"""
    k = cap.normalized_kind()
    if k not in KNOWN_KINDS:
        return False
    if not cap.target.strip():
        return False
    return True


def kinds_for_target(target: str) -> Tuple[str, ...]:
    """推断某个 target 上「可用的动词」（给未指定 kind 的请求做推断用）。"""
    t = (target or "").lower()
    if t.startswith("db:") or t.startswith("table:"):
        return ("read", "write", "delete")
    if t.startswith("http") or "://" in t or t.startswith("api."):
        return ("read", "send", "invoke")
    if t.startswith("fs:") or t.startswith("/") or "\\" in t:
        return ("read", "write", "delete", "execute")
    if t.startswith("tool:") or t.startswith("mcp:"):
        return ("invoke",)
    if t.startswith("topic:") or t.startswith("queue:"):
        return ("send", "read")
    return KNOWN_KINDS


def _constraints_cover(parent: Tuple[Tuple[str, str], ...],
                       child: Tuple[Tuple[str, str], ...]) -> bool:
    """父的约束 ⊆ 子 → 父更松，覆盖子。"""
    p = dict(parent)
    c = dict(child)
    for k, v in p.items():
        if k not in c or c[k] != v:
            return False
    return True


def might_intersect(a_t: str, b_t: str) -> bool:
    """两个通配模式是否有交集（保守判定：宁可误判相交，不把相交判成不相交）。"""
    if a_t == b_t or a_t in ("*", "**") or b_t in ("*", "**"):
        return True
    pa = [p for p in a_t.split("/") if p != ""]
    pb = [p for p in b_t.split("/") if p != ""]
    if "**" in pa or "**" in pb:
        return True
    if len(pa) != len(pb):
        return False
    for x, y in zip(pa, pb):
        a_lit = "*" not in x and "?" not in x
        b_lit = "*" not in y and "?" not in y
        if a_lit and b_lit and x != y:
            return False
    return True


def covers(parent: Capability, child: Capability) -> bool:
    """parent 是否覆盖 child（父能力 ≥ 子能力）。

    条件：
      1. kind：parent.kind 归一 = child.kind 归一，或 parent 是 admin。
      2. 约束：parent.constraints ⊆ child.constraints。
      3. target：parent.target 的段级模式匹配 child.target，
         或 parent.target 是通配（`*`/`**`）。
    """
    pk = parent.normalized_kind()
    ck = child.normalized_kind()
    if pk != ck and pk != "admin":
        return False
    if not _constraints_cover(parent.constraints, child.constraints):
        return False
    if parent.target in ("*", "**"):
        return True
    if match_segments(parent.target, child.target):
        return True
    return False


def cap_set_covers(parents: Iterable[Capability],
                   children: Iterable[Capability]) -> List[Capability]:
    """返回 children 中**不被** parents 任何一条覆盖的（即被放大的）。"""
    parent_list = list(parents)
    bad: List[Capability] = []
    for c in children:
        if not any(covers(p, c) for p in parent_list):
            bad.append(c)
    return bad


def intersect(a: Capability, b: Capability) -> Optional[Capability]:
    """两条能力的公共子集；无交集返回 None。

    规则：kind 必须一致（或一方 admin → 取另一方）；target 取更窄的一方；
    约束取并集（两边都受限才同时满足，同键异值即无交集）。
    """
    ak, bk = a.normalized_kind(), b.normalized_kind()
    if ak == bk:
        kind = ak
    elif ak == "admin":
        kind = bk
    elif bk == "admin":
        kind = ak
    else:
        return None

    if covers(a, b):
        target = b.target
    elif covers(b, a):
        target = a.target
    elif match_segments(a.target, b.target):
        target = b.target
    elif match_segments(b.target, a.target):
        target = a.target
    else:
        return None

    cons = dict(a.constraints)
    for k, v in b.constraints:
        if k in cons and cons[k] != v:
            return None
        cons[k] = v
    return Capability(kind=kind, target=target,
                      constraints=tuple(sorted(cons.items())))


def attenuate(parent: Capability, wanted: Capability) -> Capability:
    """把父能力收紧到 wanted：必须在父覆盖范围内，否则抛 ValueError。

    收紧 = 取 wanted 的 kind 与 target（更窄）+ 两边约束的并集。
    """
    if not covers(parent, wanted):
        raise ValueError("能力放大：%s 不在 %s 的范围内"
                         % (wanted.to_str(), parent.to_str()))
    cons = dict(parent.constraints)
    cons.update(dict(wanted.constraints))
    return Capability(kind=wanted.normalized_kind(),
                      target=wanted.target,
                      constraints=tuple(sorted(cons.items())))


def tighten(caps: Iterable[Capability], allowed: Iterable[Capability]
            ) -> Tuple[Capability, ...]:
    """按 allowed 收紧一组能力：只保留被 allowed 覆盖的。"""
    out: List[Capability] = []
    allowed_list = list(allowed)
    for c in caps:
        if any(covers(a, c) for a in allowed_list):
            out.append(c)
    return tuple(out)
