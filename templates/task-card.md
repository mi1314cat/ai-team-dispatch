# 任务卡模板
```yaml
id: T-<yyyymmdd>-<nn>
title: "<标题>"
goal: "<一句话目标>"
owner: "<执行槽位/成员引用>"
reviewer: "<独立验收槽位/成员引用>"
scope: "<可改范围>"
file_lock: []
forbidden_zone: []
state: backlog
acceptance: ["<可核对标准 1>"]
evidence: {measured: "", simulated: "", untested: ""}
evidence_map: [{criterion: "", evidence_ref: "", method: "", result: "untested"}]
evidence_scope: {covered: "", not_covered: ""}
residual_risk: [{risk: "", owner: "", due: "", review_trigger: ""}]
parent_acceptance: {status: "pending", note: ""}
merge_gate: "<合入条件与批准人>"
next: "<下一步与负责人>"
blocked_reason: ""
blocked_from: ""
unlock_condition: ""
depends_on: []
parent_id: ""
priority: normal
data_classification: internal
taint_status: unknown
data_lineage: {sources: [], transforms: [], downgrade_review: ""}
permission_level: T1
quota_cap: {max_steps: 20, max_minutes: 10, max_tokens: null}
budget_blocked: false
expected_benefit: ""
advisor_consult_limit: 3
advisor_consult_count: 0
input_snapshot: {version: "", hash: "", desensitized: false}
tool_log: []
duration: ""
quota_used: "不明"
rework_count: 0
claimed_result: ""
verified_result: ""
review_decision: ""
gates:
  division: {status: pending, by: "", at: "", note: ""}
  advisor: {status: pending, by: "", at: "", note: ""}
  desensitization: {status: pending, by: "", at: "", note: ""}
  evidence: {status: pending, by: "", at: "", note: ""}
  independent_review: {status: pending, by: "", at: "", note: ""}
guest_invite: null  # 好友 Muse 临时活时填 {invited_by: "", envelope: "", expires_at: "", exit_condition: "", interface: ""}
history: []
```
