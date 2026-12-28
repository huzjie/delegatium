# 策略规则

规则文件 = JSON 数据。when 里条件键全部 AND。条件键白名单 15 个：
any / kind / min_weight / capability / capability_kind / target /
issuer / subject / depth / actor / request_kind / session / tag /
chain_has / action_kind。

priority 降序求值；同一条规则命中多个 finding 时只记一次。
