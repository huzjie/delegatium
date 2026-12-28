#!/usr/bin/env python3
"""生成 docs/ 下的 ADR / guides / recipes（全部为纯文档数据）。"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")

ADRS = [
    ("0001-zero-dependency.md", "零第三方依赖", """
用标准库实现整条链路：hmac / hashlib 做签名，json 做规范化，
http.server 做只读看板。CI 不执行 pip install——依赖为零，供应链面也为零。

**取舍**：没有 Ed25519（标准库没有），用 HMAC-SHA256。签发者与验证者
同处一个信任域（内部委派链），对称密钥足够；跨信任域的场景可以替换
`signing.py` 的签名实现而不动其余层。
"""),
    ("0002-layered-dependency.md", "分层单向依赖", """
10 层单向：contract(0) → caps(1) → chain/policy(2) → authorize/audit(3)
→ runtime(4) → report/web(5) → cli(6)。evals 旁路层不得被生产代码 import。

`tools/check_layers.py` 用 AST 扫 import，扫到 0 条 import 直接 FAIL ——
沉默的检查器比没有检查器更糟。
"""),
    ("0003-four-verdicts.md", "四值结论（ALLOW / ASK / DENY / ERROR）", """
二值（allow/deny）表达不了两件事：
  1. **ASK**：敏感能力需要一次人工点头，但「点头前不是拒绝」——
     把 ASK 压成 DENY 等于把审批流程从系统里删掉。
  2. **ERROR**：策略文件写坏 / 求值器异常。把异常并进 DENY，
     运维只会看到「拒绝了一堆」，永远发现不了策略坏了。

合并律 ERROR > DENY > ASK > ALLOW；`is_fail_closed(ASK)` 为 true
（无人工批准时按阻断处理）。
"""),
    ("0004-attenuation-monotone.md", "衰减是单调的", """
「委派只能收紧，不能放大」从口号变成三条单调约束：
  * 能力：子 ⊆ 父（caps.covers）
  * 深度：子 max_depth ≤ 父 depth_left - 1
  * 预算：子预算逐条 ≤ 父
  * 有效期：子窗口 ⊆ 父窗口

单调的含义：每条局部约束成立 ⇒ 整条链成立，验证时逐段检查即可，
不必做全局回溯搜索。
"""),
    ("0005-attenuation-vs-issuer.md", "衰减在签发期与验证期都查", """
签发器（issue_child）在签发时就拒绝放大（ScopeError），
验证器（validate_chain）在验证时再查一遍。两处都查是否多余？
不是：签发器只保证「我签的链不放大」；验证器保证「别人伪造/篡改的链
也过不了」。攻击者可以直接构造 JSON 绕过签发器。
"""),
    ("0006-signature-covers-payload.md", "签名覆盖整个 payload（不含 signature 自身）", """
签名不能覆盖自己。payload = 除 signature 外的所有字段（含 meta），
对 canonical_json(payload) 做 HMAC-SHA256。

canonical_json 固定 sort_keys + 紧凑分隔符 + 不转义中文 ——
否则同一份对象两种键顺序两个摘要，会把「同一凭证」判成「被改过」。
"""),
    ("0007-capability-grammar.md", "能力语法：两种写法都要认", """
`read:fs:work/a` 与 `fs:read:work/a` 语义等价。解析顺序：
第一个冒号段若是动词 → 动词前缀式；否则看第二段 → 资源前缀式。
找不到动词 → ValueError（不静默返回空能力）。

为什么两种都认：写规则的人各有习惯，解析器只认一种是最常见的
「配置写了但没生效」类 bug 来源。
"""),
    ("0008-star-segments.md", "`*` 不跨段、`**` 跨段", """
不能用 fnmatch：它把 `*` 翻成 `.*`，会跨 `/` ——
`read:fs:work/*` 会意外覆盖 `read:fs:work/sub/a.csv`，安全方向放宽。
所以自写段级匹配：先按 `/` 切段，`*` 吃一段、`**` 吃任意多段（含零段）。
纯通配特判必须在比较前导 `/` 之前。
"""),
    ("0009-policy-is-data.md", "策略是数据，判断是规则", """
信号/发现（findings）是事实，策略（when → verdict）是判断。
规则表是 JSON（configs/presets/*.json），换策略 = 换 JSON，
检测代码一行不动。

规则加载期校验：id 唯一、verdict 合法、when 的条件键必须在白名单里
（拼错条件键会让规则永不命中 → PolicyError 而不是静默）。
"""),
    ("0010-default-deny.md", "默认 deny（fail-closed）", """
策略表没有任何规则命中时，走 default_verdict = deny。
默认 allow 的话，规则文件被截断/清空/漏写都会变成「全放行」——
最惨的事故。

只把 ask/deny/error 送进 combine；allow 是「通过」信号不是结论；
没有任何 allow 命中时回落 default_verdict。
"""),
    ("0011-findings-flow-through-policy.md", "每个 finding 都要过一遍策略表", """
规则按 `kind=scope` / `kind=signature` 命中具体发现，
不是按笼统的 `kind=request`。所以求值器对 st.findings 里每一条
（包括 allow 的 note）都构造一次上下文去查规则表。

最早写成只构造一次 kind=request 的上下文 → 所有 deny 规则都不命中 →
只剩「默认 deny」兜底，看着结论对，其实是错的路径（规则永远不触发）。
"""),
    ("0012-budget-accumulates-per-chain.md", "预算按链摘要聚合", """
预算条目（tokens / calls / usd）挂在链上，已用额度按 chain_digest 聚合：
同一条链多个请求共享一份额度。消耗只在 ALLOW 时扣减；
负消耗（会把额度越用越多）直接拒绝。

每条请求的消耗 = 链上各段预算的最小值（逐段取 min）。
"""),
    ("0013-approval-contract.md", "人工批准契约沿链传递", """
父委派的 require_approval 是「敏感能力契约」：子委派必须原样传递，
不能悄悄去掉。验证器检查子.require_approval ⊇ 父.require_approval
（丢了 → APPROVAL-DROPPED deny）。

命中时结论是 ASK 不是 DENY：系统在等一个明确的人工决定。
"""),
    ("0014-confused-deputy.md", "混淆代理检测", """
三条可判定特征（只看链本身，不需要额外状态）：
  1. 请求 actor 不在链上任何一段的 subject 里
  2. leaf.subject ≠ actor（拿了别人的链）
  3. 同一主体同时出现在 issuer 与 subject（角色反转）

链被多个 actor 复用看不出来 → 交给 Correlator 按 chain_digest 聚合。
"""),
    ("0015-hash-chain-ledger.md", "哈希链账本", """
entry_hash = sha256(seq|ts|kind|subject|digest|verdict|prev_hash)，
GENESIS = 64 个 0。三条边界：
  1. 改字段 / 删条目 / 断链全抓得到；但改首条（GENESIS 锚点）
     只断锚点、不解后续链接 —— 整链可信需同时校验锚点来源。
  2. append-only JSONL：崩溃安全（一行一条，损坏行可检出）。
  3. seq 必须严格递增（seq 乱了说明有人删了条目再追加）。
"""),
    ("0016-object-store-content-addressed.md", "内容寻址对象库", """
账本里存 digest，证据（凭证/决策原文）放对象库：sha16 做 key，
同内容同 key。读出时重新算 digest，被篡改抛 ObjectTampered
（不会静默返回错数据）。

为什么不在账本里直接存明文：账本小、可快速校验；对象库天然去重。
"""),
    ("0017-doctor-registry.md", "doctor 注册表用目录扫描", """
pkgutil 扫 evals/g_*.py，收集带 __SP_GROUP__ 的函数。
零组直接 ok=False —— 靠 import 顺序手写注册表的话，
`python -m delegatium doctor` 可能零组全绿其实什么都没查。
"""),
    ("0018-read-only-web.md", "只读看板", """
GET / 与 GET /healthz 两个路由，任何 POST/PUT/DELETE → 405。
全字段 html.escape（防注入）。绑 127.0.0.1 默认不暴露外网。
看板是「看」的，不是「改」的——写接口是另一个威胁面。
"""),
    ("0019-claims-gate.md", "文档口径门禁", """
docs/claims.json 记录实测值（tests/presets/schemas/corpora/examples/
adrs/doctor_items/doctor_groups/py_modules），check_claims 比对，
不一致即 FAIL。加东西后跑 scripts/bump_claims.py。
README 里写的数字必须与实测一一对应，别沿用中途快照。
"""),
    ("0020-clock-injected.md", "时间从参数注入（now）", """
validator / authorize 全部接受 `now` 参数（ISO8601 字符串），
不读系统时钟。好处：可测试、可回放、审计时能复算
「当时判了什么」。
"""),
    ("0021-corpus-is-regression.md", "语料即回归", """
corpora/*.jsonl 用 standard 预设逐条断言。语料是给规则引擎的
「真实句子」—— 比给正则写单测更能抓出静默失效。

写语料过程中抓到的真实误报：A01 一开始期望 deny（actor 换了人），
实际 allow —— 因为 actor 字段没参与作用域判断（scope 只看链末端
caps 与请求能力）。这条语料把「actor 不在链上」的真实问题暴露出来，
最终由确认「作用域只校验能力」+ 混淆代理单独检测解决。
"""),
    ("0022-cli-common-parent.md", "CLI 公共选项用父解析器", """
全局选项（--json / --preset）写在子命令之后要被认，必须用
parents=[common] 或把选项挂到子 parser 上。否则 argparse
报 unrecognized arguments。
"""),
    ("0023-gen-examples-script.md", "示例由脚本生成", """
scripts/gen_examples.py 统一生成 24 个示例（每个自带 sys.path 垫片，
可单独运行）。改示例只改生成器，避免手写 24 份互相漂移。
"""),
    ("0024-unknown-condition-key.md", "未知条件键必须报错", """
规则 JSON 里拼错条件键（signel_family）时，如果求值器「不认识就跳过」，
这条规则会永远不命中 —— 你以为策略生效了其实是个摆设。
白名单外的键在 rules 加载期直接 PolicyError。
"""),
    ("0025-ask-vs-deny-in-policy.md", "ASK 在策略表里是独立 verdict", """
预设里 R-APPROVAL（kind=approval → ask）与 R-SCOPE-WIDEN（kind=scope
→ deny）优先级分明。同一条 finding 可以同时命中多条规则，
combine 取最强（DENY 压过 ASK），所以「越权 + 需要批准」最终是 deny。
"""),
]


GUIDES = [
    ("01-getting-started.md", "快速开始", """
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
"""),
    ("02-event-model.md", "请求模型（Request）", """
Request 字段：actor / kind / target / args / chain_id / session /
budget_cost / tags。

actor 是 principal id（`usr:` / `svc:` / `agt:` 前缀）。
kind 是动词（read/write/execute/delete/send/invoke/approve/admin）。
target 是资源（`fs:/work/...`、`db:orders`、`tool:shell`、`http://...`）。
"""),
    ("03-capabilities.md", "能力模型", """
能力是三元组 (kind, target, constraints)，两种写法都接受：
`read:fs:/work/**` 与 `fs:read:/work/**`。

约束 `?env=prod&region=cn`：约束更严的子能力仍被父覆盖；
约束放松（父有限制子没有）则不再覆盖。
"""),
    ("04-policy-rules.md", "策略规则", """
规则文件 = JSON 数据。when 里条件键全部 AND。条件键白名单 15 个：
any / kind / min_weight / capability / capability_kind / target /
issuer / subject / depth / actor / request_kind / session / tag /
chain_has / action_kind。

priority 降序求值；同一条规则命中多个 finding 时只记一次。
"""),
    ("05-verdict-semantics.md", "结论语义", """
| 值 | 含义 | is_blocking | 无人工批准时 |
|---|---|---|---|
| allow | 放行 | 否 | 放行 |
| ask | 需人工批准 | 否（等） | 阻断（fail-closed） |
| deny | 明确拒绝 | 是 | 阻断 |
| error | 求值异常 | 是 | 阻断 |

合并律 ERROR > DENY > ASK > ALLOW。
"""),
    ("06-chain-verification.md", "链验证六关", """
1. 结构：有序、链首无父、逐段 parent/issuer 链接正确、无重放
2. 签名：每段 HMAC-SHA256 校验（keyring 里 issuer 的任意密钥）
3. 能力：子 ⊆ 父
4. 深度：子 max_depth ≤ 父 depth_left-1
5. 预算：子预算逐条 ≤ 父
6. 有效期：子窗口 ⊆ 父窗口（可注入 now）
"""),
    ("07-approval.md", "人工批准（ASK）", """
父委派 require_approval 写能力族（如 `write:db` TARGET 族、
动词名、或能力全串）。子委派必须继承。
命中时 authorize 产出 APPROVAL-NEEDED（ask），最终结论 ASK。

落地做法：把 ASK 当「挂起」，等人 approve 后带同一 chain 重放请求。
"""),
    ("08-budget.md", "预算账本", """
条目键值（calls / tokens / usd），逐段取 min。已用按 chain_digest 聚合，
只在 ALLOW 时扣减。超限 → BUDGET-EXCEEDED deny。
负数消耗直接 ValueError（额度会被越用越多）。
"""),
    ("09-audit-ledger.md", "哈希链账本与对象库", """
每次 handle 之后：
  ledger.append(kind="authorize", digest=decision.digest, ...)
  store.put(decision.to_dict())
`pipe.verify()` 返回 ok/entries/head/errors。
"""),
    ("10-reports.md", "报告渲染", """
render_text / render_md / render_json / render_html。
HTML 全字段 html.escape；JSON 保留完整字段不摊平；
summary.summarize 给出 allow/ask/deny/error 的计数与 top reasons。
"""),
    ("11-cli.md", "CLI 子命令", """
check / issue / validate / simulate / doctor / report / serve / version。

```
python -m delegatium check --kind read --target fs:/work/reports/q4.csv
python -m delegatium report --format html --out report.html
```
"""),
    ("12-testing-and-gates.md", "测试与门禁", """
单测：`python -m unittest discover -s tests -q`
门禁：`python scripts/verify_all.py --fast`（10 道）
全部：`python scripts/verify_all.py`（含单测与 24 示例）

门禁清单：check_deps / check_layers / check_presets / check_schema /
check_corpus / check_docs / check_claims / check_pipeline / check_cli /
healthcheck。
"""),
]


RECIPES = [
    ("01-add-a-preset.md", "加一份策略预设", """
1. 在 `configs/presets/` 下新建 `<name>.json`（version/name/description/rules）
2. 每条规则必须有 id / when / verdict / priority
3. `python tools/check_presets.py` 必须 PASS
4. `python tools/check_schema.py` 必须 PASS
5. 若 README 写了预设数，跑 `python scripts/bump_claims.py` 更新 claims
"""),
    ("02-add-a-condition-key.md", "加一个条件键", """
1. `delegatium/policy/conditions.py` 的 KNOWN_CONDITIONS + evaluate_condition 加分支
2. `delegatium/policy/rules.py` 的 KNOWN_CONDITIONS 同步加
3. `delegatium/policy/evaluator.py` 的 build_context 加字段（并在 authorize 里填值）
4. 加一条单测 + 一条语料
5. `python -m delegatium doctor` 与 `python tools/check_corpus.py` 全过
"""),
    ("03-add-a-verdict.md", "加一个新的 verdict", """
不要直接扩 4 值枚举 —— 先问「它是不是 ASK/DENY/ERROR 的变体」。
若必须新增：改 contract/verdict.py 的 _ORDER、check_presets 的合法集合、
所有预设的 verdict 校验、docstring 与文档。
"""),
    ("04-audit-mode-rollout.md", "灰度上线（audit-only → strict）", """
1. 先用 `configs/presets/audit-only.json`：全部 allow、只记录
2. 跑几天看账本里 deny/ask 的分布（report 的 summary）
3. 切 standard → 观察误报
4. 切 strict / prod-lockdown 作生产默认
5. 每步都用同一批语料回归（corpora/*.jsonl）
"""),
]


def main():
    for sub in ("adr", "guides", "recipes"):
        os.makedirs(os.path.join(DOCS, sub), exist_ok=True)
    for fn, title, body in ADRS:
        body = body.strip()
        text = "# ADR %s：%s\n\n%s\n" % (fn[:4], title, body)
        with open(os.path.join(DOCS, "adr", fn), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(text)
    for fn, title, body in GUIDES:
        text = "# %s\n\n%s\n" % (title, body.strip())
        with open(os.path.join(DOCS, "guides", fn), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(text)
    for fn, title, body in RECIPES:
        text = "# %s\n\n%s\n" % (title, body.strip())
        with open(os.path.join(DOCS, "recipes", fn), "w", encoding="utf-8",
                  newline="\n") as f:
            f.write(text)
    print("docs: %d ADR, %d guides, %d recipes"
          % (len(ADRS), len(GUIDES), len(RECIPES)))


if __name__ == "__main__":
    main()
