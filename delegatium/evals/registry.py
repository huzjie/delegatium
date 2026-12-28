"""自检套件注册表（doctor）。

发现机制：扫描本包下的 g_*.py，收集带 __SP_GROUP__ 属性的函数。
零组直接 ok=False —— 沉默的检查器比没有更糟（import 顺序写错
会让 doctor 一条都不跑却全绿）。
"""

from __future__ import annotations

import importlib
import os
import pkgutil
from dataclasses import dataclass
from typing import Callable, Dict, List


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""

    def to_dict(self):
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class CheckGroup:
    name: str
    fn: Callable[[], List[CheckResult]]
    description: str = ""


def group(name: str, description: str = "") -> Callable:
    def deco(fn: Callable) -> Callable:
        fn.__SP_GROUP__ = (name, description)
        return fn
    return deco


def load_all_groups() -> List[CheckGroup]:
    pkg_dir = os.path.dirname(os.path.abspath(__file__))
    found: List[CheckGroup] = []
    for mod_info in pkgutil.iter_modules([pkg_dir]):
        if not mod_info.name.startswith("g_"):
            continue
        mod = importlib.import_module(
            "%s.%s" % (__name__.rsplit(".", 1)[0], mod_info.name))
        for attr in dir(mod):
            obj = getattr(mod, attr)
            meta = getattr(obj, "__SP_GROUP__", None)
            if meta and callable(obj):
                found.append(CheckGroup(name=meta[0], fn=obj,
                                        description=meta[1]))
    found.sort(key=lambda g: g.name)
    return found


def run_doctor() -> Dict[str, object]:
    groups = load_all_groups()
    results: List[CheckResult] = []
    for g in groups:
        try:
            results.extend(g.fn())
        except Exception as exc:  # noqa: BLE001
            results.append(CheckResult(g.name + "/EXC", False, str(exc)))
    passed = sum(1 for r in results if r.ok)
    total = len(results)
    ok = bool(groups) and passed == total and total > 0
    return {"ok": ok, "passed": passed, "total": total,
            "groups": len(groups), "results": [r.to_dict() for r in results]}
