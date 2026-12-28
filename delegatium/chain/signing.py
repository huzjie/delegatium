"""签名：HMAC-SHA256 + 密钥环（key ring）。

为什么用 HMAC 而不是 Ed25519：
  1. 零第三方依赖 —— 标准库有 hmac/hashlib，没有 Ed25519。
  2. 本项目是「同一边界内的委派链编译器」：签发者、验证者都在自己的
     信任域里，HMAC 的对称密钥足够；对外再签哈希链，语义一致。
  3. 签名覆盖的是 canonical JSON（键排序 + 紧凑），任何字段被改签名即失效。

密钥环 KeyRing：
  * 一个主体可以有多把密钥（轮换期）；`keys` 列表里第一个是当前签发 key，
    验证时任一 key 通过即可。
  * 密钥不进仓库：由主体 id 派生（derive_key）只用于演示/测试；
    生产必须从 KMS / 环境变量注入。
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Dict, Iterable, List, Optional, Tuple

from ..contract.canonical import canonical_json
from ..contract.errors import SignatureError
from ..contract.models import Delegation


def derive_key(principal_id: str, secret: str = "delegatium-dev-secret",
               key_id: str = "") -> str:
    """由主体 id + 主密钥派生一把确定性子密钥（仅演示/测试用）。"""
    material = "%s|%s|%s" % (principal_id, key_id, secret)
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


class KeyRing:
    """主体 → 多把密钥的映射（轮换时保留旧密钥用于验证）。"""

    def __init__(self) -> None:
        self._keys: Dict[str, List[Tuple[str, str]]] = {}

    def add(self, principal_id: str, key_id: str, secret: str) -> None:
        """登记一把密钥；同 key_id 已存在则覆盖。"""
        items = self._keys.setdefault(principal_id, [])
        for i, (kid, _s) in enumerate(items):
            if kid == key_id:
                items[i] = (key_id, secret)
                return
        items.append((key_id, secret))

    def rotate(self, principal_id: str, new_key_id: str,
               new_secret: str) -> None:
        """轮换：新密钥放最前（优先用于签发），旧的保留用于验签。"""
        items = [x for x in self._keys.get(principal_id, [])
                 if x[0] != new_key_id]
        items.insert(0, (new_key_id, new_secret))
        self._keys[principal_id] = items

    def keys(self, principal_id: str) -> List[Tuple[str, str]]:
        return list(self._keys.get(principal_id, []))

    def current(self, principal_id: str) -> Optional[Tuple[str, str]]:
        items = self._keys.get(principal_id, [])
        return items[0] if items else None

    def secret_for(self, principal_id: str, key_id: str) -> Optional[str]:
        for kid, secret in self._keys.get(principal_id, []):
            if kid == key_id:
                return secret
        return None

    def all_secrets(self, principal_id: str) -> Iterable[Tuple[str, str]]:
        return iter(self._keys.get(principal_id, []))

    def to_dict(self) -> Dict[str, List[Tuple[str, str]]]:
        return {k: list(v) for k, v in self._keys.items()}

    def __contains__(self, principal_id: str) -> bool:
        return principal_id in self._keys


def sign_payload(payload: Dict, secret: str) -> str:
    """对 payload 的 canonical JSON 做 HMAC-SHA256（hex）。"""
    data = canonical_json(payload).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), data, hashlib.sha256).hexdigest()


def verify_payload_signature(payload: Dict, signature: str,
                             secret: str) -> bool:
    expected = sign_payload(payload, secret)
    return hmac.compare_digest(expected, signature or "")


def sign_delegation(d: Delegation, secret: str) -> Delegation:
    """给一条委派凭证签名：签名覆盖 payload（不含 signature 本身）。"""
    return d.with_signature(sign_payload(d.payload(), secret))


def verify_signature(d: Delegation, keyring: KeyRing) -> bool:
    """用 keyring 里 issuer 的任意一把密钥验证签名。

    校验前先确认：
      1. issuer 在 keyring 里有密钥；
      2. 签名格式是 64 位 hex；
      3. 签名对 payload（不含 signature）成立。
    """
    if not d.signature:
        raise SignatureError("凭证 %s 缺签名" % d.id)
    if len(d.signature) != 64:
        raise SignatureError("签名长度不对：%d" % len(d.signature))
    secrets = list(keyring.all_secrets(d.issuer))
    if not secrets:
        raise SignatureError("签发者 %s 没有可用密钥" % d.issuer)
    for _kid, secret in secrets:
        if verify_payload_signature(d.payload(), d.signature, secret):
            return True
    raise SignatureError("凭证 %s 签名校验失败（内容可能被篡改或密钥不对）"
                         % d.id)
