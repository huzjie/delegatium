# 加一个条件键

1. `delegatium/policy/conditions.py` 的 KNOWN_CONDITIONS + evaluate_condition 加分支
2. `delegatium/policy/rules.py` 的 KNOWN_CONDITIONS 同步加
3. `delegatium/policy/evaluator.py` 的 build_context 加字段（并在 authorize 里填值）
4. 加一条单测 + 一条语料
5. `python -m delegatium doctor` 与 `python tools/check_corpus.py` 全过
