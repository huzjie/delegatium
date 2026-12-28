"""自检组：契约层（规范化 / 摘要 / 结论合并 / 能力解析）。"""

from __future__ import annotations

from ..caps.algebra import covers, parse_capability
from ..contract.canonical import canonical_digest, canonical_json
from ..contract.verdict import Verdict, combine, is_blocking, is_fail_closed
from .registry import CheckResult, group


@group("contract", "契约层检查")
def group_contract():
    res = []

    res.append(CheckResult(
        "contract/canonical-order",
        canonical_json({"b": 1, "a": 2}) == canonical_json({"a": 2, "b": 1}),
        "键顺序无关"))

    res.append(CheckResult(
        "contract/canonical-digest",
        canonical_digest({"a": 1}) != canonical_digest({"a": 2}),
        "内容不同 → 摘要不同"))

    res.append(CheckResult(
        "contract/verdict-order",
        combine([Verdict.ALLOW, Verdict.ERROR]) == Verdict.ERROR
        and combine([Verdict.ALLOW, Verdict.ASK]) == Verdict.ASK,
        "ERROR > DENY > ASK > ALLOW"))

    res.append(CheckResult(
        "contract/blocking",
        is_blocking(Verdict.DENY) and not is_blocking(Verdict.ASK)
        and is_fail_closed(Verdict.ASK),
        "DENY 硬阻断；ASK 阻断但非错误"))

    a = parse_capability("read:fs:/work/**")
    b = parse_capability("fs:read:/work/reports/a.csv")
    res.append(CheckResult(
        "contract/parse-both-orders",
        covers(a, b) and not covers(b, a),
        "两种写法解析等价"))

    res.append(CheckResult(
        "contract/no-segment-cross",
        not covers(parse_capability("read:fs:/work/*"),
                   parse_capability("read:fs:/work/sub/a.csv")),
        "* 不跨段"))

    return res
