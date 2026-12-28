"""策略层：规则是数据（JSON），改策略不动代码。"""

from .rules import PolicyRule, load_rules, rules_from_list, load_preset
from .evaluator import Evaluator, RuleHit
from .conditions import evaluate_condition, KNOWN_CONDITIONS

__all__ = [
    "PolicyRule", "load_rules", "rules_from_list", "load_preset",
    "Evaluator", "RuleHit", "evaluate_condition", "KNOWN_CONDITIONS",
]
