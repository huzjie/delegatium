# 加一个新的 verdict

不要直接扩 4 值枚举 —— 先问「它是不是 ASK/DENY/ERROR 的变体」。
若必须新增：改 contract/verdict.py 的 _ORDER、check_presets 的合法集合、
所有预设的 verdict 校验、docstring 与文档。
