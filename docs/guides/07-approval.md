# 人工批准（ASK）

父委派 require_approval 写能力族（如 `write:db` TARGET 族、
动词名、或能力全串）。子委派必须继承。
命中时 authorize 产出 APPROVAL-NEEDED（ask），最终结论 ASK。

落地做法：把 ASK 当「挂起」，等人 approve 后带同一 chain 重放请求。
