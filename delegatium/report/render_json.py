"""JSON 报告渲染：保留完整字段（decision.to_dict），不摊平不丢信息。"""

from __future__ import annotations

import json
from typing import Any, Dict, Iterable, List

from ..contract.models import Decision


def render_json(decisions: Iterable[Decision], pretty: bool = True) -> str:
    payload = {"decisions": [d.to_dict() for d in decisions]}
    if pretty:
        return json.dumps(payload, ensure_ascii=False, indent=2,
                          sort_keys=True)
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"),
                      sort_keys=True)
