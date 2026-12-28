# ADR 0018：只读看板

GET / 与 GET /healthz 两个路由，任何 POST/PUT/DELETE → 405。
全字段 html.escape（防注入）。绑 127.0.0.1 默认不暴露外网。
看板是「看」的，不是「改」的——写接口是另一个威胁面。
