# delegatium

> Agent 身份委派链编译器 —— 把「这个智能体到底代表了谁、能代表到哪一步」
> 从提示词里挪出来，编译成一条**可验证、可衰减、可审计**的委派链。

零第三方依赖（纯标准库）· Python 3.9+ · 123 条单测 · 24 个可跑示例 ·
7 份策略预设 · 25 篇 ADR · 10 道门禁。

```bash
python -m delegatium doctor          # 36 项自检
python -m delegatium simulate        # 6 个内置场景
python -m delegatium report --format md
```

---

## 一、要解决的技术问题

2026 年，Agent 的身份模型从「一个 API key」变成了**一条委托链**：
人把权限授给规划 Agent，规划 Agent 再授给执行 Agent，执行 Agent 可能还要
调别的服务。链越长，越容易出事 —— 而且出的是**语义**上的事，不是密码学的事。

最典型的是 **confused deputy（混淆代理）**：资源服务器只看到「这条链有权限」，
分不清「代理本人」和「代表用户的代理」。于是有人拿着别人的链来用，
或者链上某一环悄悄把权限**放大**了一次（儿子比爹权限大），
或者父凭证已经过期、子凭证看起来还有效。

delegatium 把这件事编成一条**可复算**的链路：

```
principal（人）
  └─ Delegation（签发者 → 受体，能力子集 + 有效期 + 深度 + 预算）
        └─ Delegation（再收紧、再缩短）
              └─ Request（actor 想对 target 做 kind）
                    └─ Decision（ALLOW / ASK / DENY / ERROR）
                          └─ HashChainLedger（可复算账本）
```

---

## 二、实现思路（可复用要点）

### 1) 衰减是三条单调约束，不是口号

「委派只能收紧不能放大」这句话必须落成可以被**逐段检查**的约束：

| 维度 | 约束 | 谁在查 |
|---|---|---|
| 能力 | 子 ⊆ 父（`caps.covers`） | 签发期 + 验证期 |
| 深度 | 子 `max_depth` ≤ 父 `depth_left − 1` | 签发期 + 验证期 |
| 预算 | 子预算逐条 ≤ 父（取 min） | 签发期 + 验证期 |
| 有效期 | 子窗口 ⊆ 父窗口 | 签发期 + 验证期 |

单调的含义：每条局部约束成立 ⇒ 整条链成立。验证器逐段检查即可，
不需要做全局回溯搜索。

**可复用点**：签发期与验证期**都查**不是冗余 —— 签发器只保证「我签的不放大」，
验证器保证「别人伪造/篡改的也过不了」。攻击者可以直接构造 JSON 绕过签发器。

### 2) 能力是三元组 (kind, target, constraints)，不是字符串

`read:fs:/work/**` 和 `fs:read:/work/**` 两种写法都认（解析顺序：第一个冒号段
是动词就按动词前缀式；否则看第二段）。**只认一种写法是最常见的「配置写了
但没生效」类 bug 来源。**

`covers(parent, child)` 判定「父能力是否覆盖子能力」：

```
kind   归一后相同（或 parent 是 admin）
target parent.target 的段级模式匹配 child.target
约束   parent.constraints ⊆ child.constraints（父没限制的，子也没限制）
```

**踩坑**：不能用 `fnmatch` —— 它把 `*` 翻成 `.*` 会跨 `/`，于是
`read:fs:/work/*` 意外覆盖了 `read:fs:/work/sub/a.csv`（安全方向放宽）。
自写段级匹配：`*` 吃一段、`**` 吃任意多段（含零段），且**纯通配特判必须在
前导 `/` 比较之前**。

### 3) 四值结论：把 ERROR 和 ASK 单独拎出来

| 值 | 含义 | 无人工批准时 |
|---|---|---|
| `allow` | 正常放行 | 放行 |
| `ask` | 需要一次人工点头 | **阻断**（fail-closed） |
| `deny` | 明确拒绝 | 阻断 |
| `error` | 求值异常（策略写坏了） | 阻断 |

合并律 `ERROR > DENY > ASK > ALLOW`。

**可复用点**：把异常并进 DENY，运维只会看到「拒绝了一堆」，永远发现不了策略坏了；
把 ASK 压成 DENY，等于把审批流程从系统里删掉。默认 verdict 是 `deny`
（fail-closed）—— 规则文件被截断/清空/漏写都会变成「全放过」是最惨的事故。

### 4) 信号是事实，策略是判断

发现（finding）是事实：`SCOPE-DENY` / `TIME-EXPIRED` / `SIG-INVALID` /
`APPROVAL-NEEDED`。策略是 JSON 数据：`when` 条件键全 AND → `verdict`。
换策略 = 换 JSON，检测代码一行不动。

**踩坑**：最早就写成了「构造一次 `kind=request` 的上下文去查规则表」——
所有 `kind=scope` 的规则永远不命中，只剩默认 deny 兜底，**结论看着对，
其实是错的路径**。正确做法：求值器对每条 finding 都构造一次上下文去查规则表。

### 5) 规则加载期就拦拼错的条件键

规则 JSON 里写 `signel_family`（拼错），求值器「不认识就跳过」→
这条规则**永远不命中**，你以为策略生效了其实是个摆设。
白名单外的键在加载期直接 `PolicyError`。

### 6) 签名覆盖整个 payload（不含 signature 自身）

`payload` = 除 signature 外全部字段（含 meta），
对 `canonical_json(payload)` 做 HMAC-SHA256。
`canonical_json` 固定 `sort_keys + 紧凑分隔符 + 不转义中文` ——
否则同一份对象两种键顺序两个摘要，会把「同一凭证」判成「被改过」。

**取舍**：没有 Ed25519（标准库没有），用 HMAC —— 签发者与验证者同处一个
信任域（内部委派链），对称密钥足够；换实现只动 `signing.py`。

### 7) 链验证六关

1. **结构**：有序、链首无父、逐段 `parent`/`issuer` 链接正确、无重放（同 id 出现两次）
2. **签名**：每段 HMAC 校验（keyring 里 issuer 的任意一把密钥，支持轮换）
3. **能力**：子 ⊆ 父
4. **深度**：子 `max_depth` ≤ 父 `depth_left−1`
5. **预算**：子预算逐条 ≤ 父
6. **有效期**：子窗口 ⊆ 父窗口（可注入 `now`，便于测试/回放）

**可复用点**：**时间从参数注入**，不读系统时钟 —— 可测试、可回放、
审计时能复算「当时判了什么」。

### 8) 人工批准契约沿链传递

父委派 `require_approval: ["write:db"]`，子委派必须**原样继承**，
不能悄悄去掉。验证器查 `子.require_approval ⊇ 父.require_approval`，
丢了 → `APPROVAL-DROPPED` deny。命中时结论是 ASK 不是 DENY ——
系统在等一个明确的人工决定。

### 9) 哈希链账本 + 内容寻址对象库

```
entry_hash = sha256(seq|ts|kind|subject|digest|verdict|prev_hash)
GENESIS     = 64 个 0
```

三条边界：改字段/删条目/断链全抓得到；但改首条（GENESIS 锚点）只断锚点、
不解后续链接 —— 整链可信需同时校验锚点来源。`seq` 必须严格递增。

账本里存 digest，证据（决策/凭证原文）放对象库：sha16 做 key，
**读出时重新算 digest**，被篡改抛 `ObjectTampered`，不会静默返回错数据。

### 10) 混淆代理的三条可判定特征

只看链本身，不需要额外状态：

1. 请求 `actor` 不在链上任何一段的 `subject` 里
2. `leaf.subject ≠ actor`（拿了别人的链）
3. 同一主体同时出现在 `issuer` 与 `subject`（角色反转）

链被多个 actor 复用这件事看不出来 → 交给 Correlator 按 `chain_digest` 聚合。

### 11) 语料即回归

`corpora/*.jsonl` 用 `standard` 预设逐条断言。语料是给规则引擎的
「真实句子」—— 比给正则写单测更能抓出静默失效。
写语料时抓到过一个真实问题：`A01`（actor 换了人）原本期望 deny 实际 allow ——
因为作用域只校验「能力」，不看「人」，这个问题后来由混淆代理检测单独补上。

---

## 三、可复用模板

### 能力声明模板

```
<动词>:<资源>:<路径>[?k=v&k=v]

read:fs:/work/**                    读整个工作区
write:db:orders?env=prod            写订单表（仅生产）
execute:tool:shell                  跑 shell
invoke:mcp:github.*                 调某个 MCP 工具
```

### 策略规则模板

```json
{
  "id": "R-SCOPE-WIDEN",
  "when": {"kind": "scope", "min_weight": 0.5},
  "verdict": "deny",
  "priority": 90,
  "reason": "请求能力超出委派链授权范围"
}
```

15 个条件键：`any / kind / min_weight / capability / capability_kind /
target / issuer / subject / depth / actor / request_kind / session /
tag / chain_has / action_kind`。

### 签发 + 授权（最小可运行）

```python
kr = KeyRing()
kr.add("usr:alice", "k1", derive_key("usr:alice"))
kr.add("agt:planner", "k1", derive_key("agt:planner"))

root = issue_root(issuer="usr:alice", subject="agt:planner",
                  caps=["read:fs:/work/**", "write:db:orders"],
                  not_before="2026-12-01T00:00:00Z",
                  not_after="2026-12-31T00:00:00Z",
                  max_depth=2, budget=[("calls", "100")],
                  require_approval=["write:db"], keyring=kr)

rules, _ = load_rules("configs/presets/standard.json")
dec = authorize(Request(actor="agt:planner", kind="write",
                        target="db:orders"),
                Chain(delegations=(root,), root_principal="usr:alice"),
                Evaluator(rules), kr, now="2026-12-10T00:00:00Z")
print(dec.verdict)   # ask（敏感能力要人工批准）
```

### 灰度上线（audit-only → strict）

1. `configs/presets/audit-only.json`：全部 allow、只记录
2. 跑几天看账本里 deny/ask 的分布
3. 切 `standard` → 观察误报
4. 切 `strict` / `prod-lockdown` 作生产默认
5. 每步用同一批语料回归

---

## 四、仓库结构

```
delegatium/
  contract/     # 纯数据模型 + canonical JSON + 四值结论（0 层，零 IO）
  caps/         # 能力代数：parse / covers / intersect / attenuate
  chain/        # 签发 / 签名 / 验证 / 撤销
  policy/       # JSON 规则表 + 条件求值 + Evaluator（默认 deny）
  authorize/    # 授权求值 / 混淆代理 / 预算账本
  audit/        # 哈希链账本 + 内容寻址对象库 + 会话关联
  runtime/      # 管线（授权 + 记账）+ 6 场景模拟
  report/       # text / md / json / html
  web/          # 只读看板（GET / 与 /healthz）
  cli.py        # check / issue / validate / simulate / doctor / report / serve
  evals/        # doctor 自检（g_*.py 旁路层）
configs/presets/   7 份策略预设
corpora/           3 个语料文件 / 25 条
schemas/           5 份 JSON Schema
examples/          24 个可单独运行的示例
docs/              25 篇 ADR + 12 guides + 4 recipes
deploy/            docker / compose / k8s / helm / systemd / nginx
tools/             10 道门禁
```

## 五、验证

```bash
python -m unittest discover -s tests -q    # 123 条单测
python -m delegatium doctor                # 36 项自检（7 组）
python scripts/verify_all.py --fast        # 10 道门禁
python scripts/run_examples.py             # 24 个示例
```

门禁：`check_deps`（零依赖）/ `check_layers`（单向分层）/ `check_presets` /
`check_schema` / `check_corpus` / `check_docs` / `check_claims`（口径一致）/
`check_pipeline` / `check_cli` / `healthcheck`。
