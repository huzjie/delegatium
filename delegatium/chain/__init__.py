"""委派链：签发 / 验签 / 验证 / 断裂检测（纯确定性，零网络）。"""

from .signing import (
    sign_delegation,
    verify_signature,
    sign_payload,
    verify_payload_signature,
    KeyRing,
    derive_key,
)
from .issuer import (
    issue_root,
    issue_child,
    new_id,
)
from .validator import (
    validate_chain,
    ValidationReport,
    chain_depth,
    link_problem,
)
from .revocation import (
    RevocationList,
    RevocationEntry,
)

__all__ = [
    "sign_delegation", "verify_signature", "sign_payload",
    "verify_payload_signature", "KeyRing", "derive_key",
    "issue_root", "issue_child", "new_id",
    "validate_chain", "ValidationReport", "chain_depth", "link_problem",
    "RevocationList", "RevocationEntry",
]
