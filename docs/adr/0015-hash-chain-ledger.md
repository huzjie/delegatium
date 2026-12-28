# ADR 0015：哈希链账本

entry_hash = sha256(seq|ts|kind|subject|digest|verdict|prev_hash)，
GENESIS = 64 个 0。三条边界：
  1. 改字段 / 删条目 / 断链全抓得到；但改首条（GENESIS 锚点）
     只断锚点、不解后续链接 —— 整链可信需同时校验锚点来源。
  2. append-only JSONL：崩溃安全（一行一条，损坏行可检出）。
  3. seq 必须严格递增（seq 乱了说明有人删了条目再追加）。
