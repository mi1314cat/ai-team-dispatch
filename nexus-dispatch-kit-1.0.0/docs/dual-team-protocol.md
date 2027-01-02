# 双团队专属通道协作协议（DCCP v1.0）

> 适用对象：Team A / Team B（各含总经理 GM、子代理 Subagent、API 员工 API Worker、面板 Panel）。  
> 协作边界：双方不得进入对方调度室；所有跨团队协作仅通过「专属对话通道」消息完成；团队内部决策由各自 GM 拍板。  
> 本文是可直接执行的协议草案：每条规则含判定标准、字段、状态、超时、失败处理。

---

## 0. 原则与不可违反约束

1. **单事实源（Single Source of Truth）**：跨团队事项以通道中的 `ticket_id` 为唯一事实源；聊天自然语言不能改变 ticket 状态。
2. **最小权限**：A 团队不能读取/修改 B 团队调度室、内部 agent 队列、密钥；B 同理。仅能通过通道消息请求。
3. **显式球权**：任一 ticket 在串行模式下同一时刻只有一个 `ball_holder`；并行模式下每个子任务有独立 `subtask_owner`，但集成球权归 `sync_lead`。
4. **证据优先**：评审、验收、冲突裁决均以结构化证据为准，不以口头/印象为准。
5. **可追溯**：所有状态迁移必须有 `event_id`、`actor`、`timestamp`、`reason_code`。
6. **默认保守**：规则未覆盖或信息不足时，选择串行传球 + 人工/ GM 仲裁，不选择并行。
7. **超时即升级**：任何 SLA 超时自动进入升级路径，不允许静默等待。

---

## 1. 角色与权限

| 角色 | 代码 | 所属 | 权限 | 不可做 |
|---|---|---|---|---|
| 总经理 | GM | 单团队 | 拍板范围/优先级/预算/最终验收；否决跨团队变更 | 不得直接修改对方 ticket 状态 |
| 子代理 | SUB | 单团队 | 执行子任务、提交证据、发起评审请求 | 不得绕过 GM 接受 P0/P1 跨团队任务 |
| API 员工 | API | 单团队 | 调用外部 API、采集数据、返回结构化结果 | 不得持有球权/发起验收 |
| 面板 | PANEL | 单团队 | 展示状态、告警、巡检只读 | 不得作为消息发送主体修改状态 |
| 通道协调器 | CH | 中立自动化 | 校验消息 schema、分配 ID、记录状态、巡检超时 | 不得做业务裁决 |
| 人类所有者 | HO | 超级 | 最终仲裁、覆盖 veto | 仅在升级链末端介入 |

**权限矩阵（跨团队）**

| 动作 | GM-A | SUB-A | API-A | GM-B | SUB-B | API-B | CH |
|---|---|---|---|---|---|---|---|
| 创建 ticket | Y | Y(需 GM countersign for P0/P1) | N | Y | Y | N | N |
| 接单/拒单 | Y | N | N | Y | N | N | N |
| 提交交付物 | Y | Y | Y | Y | Y | Y | N |
| 发起评审 | Y | Y | N | Y | Y | N | N |
| 评审结论 | Y | Y(被授权) | N | Y | Y(被授权) | N | N |
| 状态迁移 | via CH only | via CH only | N | via CH only | via CH only | N | Y(执行) |
| 否决(veto) | Y | N | N | Y | N | N | N |
| 仲裁 | HO only | N | N | HO only | N | N | N |

---

## 2. 通道与消息总则

### 2.1 通道类型
- `C-OPS`：运营协作通道（ticket、评审、状态）。
- `C-INC`：事件/故障通道（P0/P1）。
- `C-GOV`：治理通道（协议变更、仲裁记录）。

消息必须带 `channel` 字段；跨通道引用必须用 `ref_msg_id`。

### 2.2 消息不可变与幂等
- 消息一旦发送不可修改；更正用 `msg_type=CORRECTION` + `in_reply_to`。
- 所有写操作消息必须带 `idempotency_key`；重复键返回原结果，不重复执行。

### 2.3 接收确认
- `ack_required=true` 的消息，接收方必须在 `ack_deadline` 内发送 `ACK` 或 `NACK`。
- 未确认不等于未收到；状态迁移以 CH 记录为准。


---

## 3. 消息结构化字段表

### 3.1 信封字段（所有消息必填）

| 字段 | 类型 | 必填 | 说明/校验 |
|---|---|---|---|
| `protocol_version` | string | Y | 例 `1.0`；不匹配则 NACK `VERSION_MISMATCH` |
| `msg_id` | UUID | Y | 全局唯一；CH 分配或客户端生成但需去重 |
| `channel` | enum | Y | `C-OPS/C-INC/C-GOV` |
| `team` | enum | Y | 发送方团队 `A/B` |
| `sender_id` | string | Y | 发送者唯一 ID |
| `sender_role` | enum | Y | `GM/SUB/API/PANEL/CH/HO` |
| `recipient_team` | enum | Y | `A/B/BOTH`（不得为对方内部角色） |
| `msg_type` | enum | Y | 见 3.2 |
| `intent` | enum | Y | `REQUEST/INFORM/DECIDE/NOTIFY/ACK` |
| `thread_id` | string | Y | 会话/话题 ID；工作消息必须等于 `ticket_id` 或 `ticket_id#sub` |
| `ticket_id` | string | 条件 | 工作消息必填；治理消息可空 |
| `sequence_no` | int | Y | 单 thread 单调递增，防重放 |
| `priority` | enum | Y | `P0/P1/P2/P3` |
| `created_at` | ISO8601 UTC | Y | CH 服务器时间校验 ±60s |
| `expires_at` | ISO8601 UTC | 条件 | `ack_required` 或请求类必填 |
| `ack_required` | bool | Y | 是否要求回执 |
| `ack_deadline` | ISO8601 UTC | 条件 | `ack_required=true` 必填 |
| `in_reply_to` | UUID | 条件 | 回复/更正时必填 |
| `idempotency_key` | string | 条件 | 所有写操作必填 |
| `payload_type` | string | Y | 负载 schema 名称+版本，例 `TicketCreate/v1` |
| `payload` | object | Y | 结构化内容 |
| `evidence_refs` | array[string] | 条件 | 评审/验收/冲突必填 |
| `hash` | string | Y | 负载 SHA-256，防篡改 |
| `signature` | string | Y | 发送方密钥签名（团队级） |

### 3.2 `msg_type` 枚举

| 类型 | 方向 | 用途 |
|---|---|---|
| `TICKET_CREATE` | 任意→CH | 创建工作项 |
| `TICKET_ACCEPT` | GM→CH | 接单 |
| `TICKET_REJECT` | GM→CH | 拒单（必须 reason_code） |
| `ASSIGN` | GM→CH | 分配子任务/评审人 |
| `STATUS` | 任意→CH | 状态/进度回报 |
| `HEARTBEAT` | owner→CH | 心跳 |
| `HANDOFF` | holder→CH | 串行交棒 |
| `SYNC_PACKET` | team→CH | 并行同步点提交 |
| `REVIEW_ASSIGN` | lead/GM→CH | 分配评审 |
| `REVIEW_SUBMIT` | reviewer→CH | 提交评审结论 |
| `EVIDENCE` | 任意→CH | 提交证据包 |
| `APPROVE` | GM→CH | 验收通过 |
| `REWORK` | reviewer/GM→CH | 要求返工 |
| `BLOCK` | 任意→CH | 阻塞申报 |
| `CONFLICT` | GM→CH | 冲突申报 |
| `ARBITRATE_REQUEST` | GM→HO/CH | 请求仲裁 |
| `ARBITRATION_RESULT` | HO→CH | 仲裁结果 |
| `CANCEL` | GM→CH | 取消 |
| `CLOSE` | CH/GM→CH | 关闭 |
| `ACK/NACK` | 接收方→CH | 确认 |
| `CORRECTION` | 任意→CH | 更正先前消息 |
| `VETO` | GM→CH | 否决 |

### 3.3 负载最小字段（按类型）

**TICKET_CREATE payload**
| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `project_id` | string | Y | 项目路由 |
| `title` | string | Y | ≤120 字符 |
| `summary` | string | Y | 业务目标 |
| `requester_team` | A/B | Y | |
| `acceptance_criteria` | array[string] | Y | 可测试、可判定 |
| `deliverables` | array | Y | 每项含 `name,type,owner_team` |
| `dependencies` | array[string] | Y | ticket_id 或 external |
| `risk_level` | enum | Y | `LOW/MED/HIGH/CRITICAL` |
| `priority` | enum | Y | |
| `mode_request` | enum | Y | `PARALLEL_SYNC/SERIAL_PASS/AUTO` |
| `due_at` | ISO8601 | Y | |
| `rollback_plan` | string | 条件 | risk≥HIGH 必填 |
| `interface_contract` | object | 条件 | 并行模式必填（API/schema） |
| `confidentiality` | enum | Y | `INTERNAL/CONFIDENTIAL/SECRET` |

**HANDOFF payload**
| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `from_team` | A/B | Y | |
| `to_team` | A/B | Y | |
| `ball_scope` | string | Y | 交棒范围 |
| `artifact_refs` | array | Y | 交付物引用+hash |
| `open_issues` | array | Y | 未解决问题 |
| `next_actions` | array | Y | 接收方应做 |
| `receipt_required` | bool | Y | 是否要求五段回执最后一段（审核） |

**SYNC_PACKET payload**
| 字段 | 类型 | 必填 |
|---|---|---|
| `sync_point_id` | string | Y |
| `ticket_id` | string | Y |
| `team` | A/B | Y |
| `progress_pct` | int 0-100 | Y |
| `completed_subtasks` | array | Y |
| `blocked_items` | array | Y |
| `integration_status` | enum `GREEN/YELLOW/RED` | Y |
| `next_sync_at` | ISO8601 | Y |
| `evidence_refs` | array | Y |

**REVIEW_SUBMIT payload**
| 字段 | 类型 | 必填 |
|---|---|---|
| `review_id` | string | Y |
| `ticket_id` | string | Y |
| `artifact_hash` | string | Y |
| `review_type` | enum `DESIGN/CODE/ACCEPTANCE` | Y |
| `result` | enum `APPROVE/REJECT/CONDITIONAL` | Y |
| `findings` | array | Y | 每项 `severity,location,description,repro_steps` |
| `evidence_bundle_id` | string | Y |
| `confidence` | enum `HIGH/MED/LOW` | Y |
| `blind_token` | string | Y | 匿名评审令牌 |

