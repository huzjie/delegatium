# ADR 0009：策略是数据，判断是规则

信号/发现（findings）是事实，策略（when → verdict）是判断。
规则表是 JSON（configs/presets/*.json），换策略 = 换 JSON，
检测代码一行不动。

规则加载期校验：id 唯一、verdict 合法、when 的条件键必须在白名单里
（拼错条件键会让规则永不命中 → PolicyError 而不是静默）。
