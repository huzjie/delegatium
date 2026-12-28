"""自检套件（doctor）：注册表 + 各检查组 g_*.py（旁路层，不进生产 import）。"""

from .registry import (
    CheckResult,
    CheckGroup,
    group,
    load_all_groups,
    run_doctor,
)

__all__ = ["CheckResult", "CheckGroup", "group", "load_all_groups",
           "run_doctor"]
