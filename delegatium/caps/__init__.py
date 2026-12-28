"""能力代数：解析 / 覆盖 / 求交 / 衰减 / 约束合并。

这是整个项目的语义核心 —— 「委派只能收紧，不能放大」这句话在这里变成代码。
"""

from .algebra import (
    KNOWN_KINDS,
    STRONGER,
    attenuate,
    cap_set_covers,
    covers,
    intersect,
    is_valid_capability,
    kinds_for_target,
    might_intersect,
    parse_capabilities,
    parse_capability,
    tighten,
)
from .attenuate import (
    attenuate_policy,
    clamp_depth,
    clamp_budget,
    decay_budget,
    merge_budget,
    budget_get,
    budget_set,
)

__all__ = [
    "parse_capability", "parse_capabilities", "kinds_for_target",
    "covers", "cap_set_covers", "intersect", "might_intersect",
    "attenuate", "tighten", "is_valid_capability",
    "KNOWN_KINDS", "STRONGER",
    "attenuate_policy", "clamp_depth", "clamp_budget", "decay_budget",
    "merge_budget", "budget_get", "budget_set",
]
