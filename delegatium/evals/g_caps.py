"""自检组：能力代数。"""

from __future__ import annotations

from ..caps.algebra import (
    attenuate,
    covers,
    intersect,
    parse_capability,
)
from .registry import CheckResult, group


@group("caps", "能力代数检查")
def group_caps():
    res = []
    parent = parse_capability("write:db:orders")
    child = parse_capability("write:db:orders?row_limit=100")

    res.append(CheckResult("caps/constraint-stricter",
                           covers(parent, child),
                           "约束更严 → 仍被覆盖"))
    res.append(CheckResult("caps/constraint-looser-rejected",
                           not covers(child, parent),
                           "约束放松 → 不再覆盖"))

    res.append(CheckResult(
        "caps/read-not-write",
        not covers(parse_capability("read:db:orders"),
                   parse_capability("write:db:orders")),
        "读不覆盖写"))

    inter = intersect(parse_capability("read:fs:/work/**"),
                      parse_capability("read:fs:/work/reports/**"))
    res.append(CheckResult(
        "caps/intersect-narrow",
        inter is not None and inter.target == "fs:/work/reports/**",
        "交集取更窄"))

    try:
        attenuate(child, parent)
        ok = False
    except ValueError:
        ok = True
    res.append(CheckResult("caps/attenuate-guards-widen", ok,
                           "衰减拒绝放大"))

    return res
