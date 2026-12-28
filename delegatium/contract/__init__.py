"""契约层：纯数据模型 + 稳定序列化 + 结论枚举（零 IO，零依赖）。"""

from .errors import (
    DelegatiumError,
    CapabilityError,
    ScopeError,
    SignatureError,
    ChainError,
    PolicyError,
    BudgetError,
    ApprovalError,
    TimeError,
    ExpiredError,
)
from .verdict import Verdict, combine, is_blocking, rank
from .models import (
    Capability,
    Principal,
    Delegation,
    Chain,
    Request,
    Decision,
    Finding,
)
from .canonical import (
    canonical_json,
    canonical_digest,
    content_hash,
    stable_hash,
    short_id,
)

__all__ = [
    "DelegatiumError", "CapabilityError", "ScopeError", "SignatureError",
    "ChainError", "PolicyError", "BudgetError", "ApprovalError", "TimeError",
    "ExpiredError",
    "Verdict", "combine", "is_blocking", "rank",
    "Capability", "Principal", "Delegation", "Chain", "Request",
    "Decision", "Finding",
    "canonical_json", "canonical_digest", "content_hash", "stable_hash",
    "short_id",
]
