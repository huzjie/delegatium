# 快速开始

```bash
python -m delegatium doctor        # 自检
python -m delegatium simulate      # 6 个内置场景
python -m delegatium report --format md
python -m delegatium serve --port 8080
```

最小用法（3 行）：

```python
from delegatium.policy.evaluator import Evaluator
from delegatium.policy.rules import load_rules
rules, _ = load_rules("configs/presets/standard.json")
ev = Evaluator(rules)
```
