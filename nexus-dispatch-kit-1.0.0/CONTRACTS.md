# 接口契约

功能之间怎么通信写在这里。改模块时：保持本契约，或同轮改契约并在
`CHANGELOG.md` 记不兼容变更。字段级定义以本文件为准，专题细节见
`docs/spec.md`（规格 v1.2）、`docs/implementation-details.md`（托管版
实现契约）、`docs/federation-receipts.md`（联邦工单唯一权威）。

## 1. 模块契约总表

### 1.1 面板服务端 `src/panel/server.py` + `index.html`

- 职责：调度室核心闭环的唯一写入入口与状态投影。任务卡状态机与门禁、
  assign 落卡、审查、心跳/真实事件、巡检 push 生成与消费、联邦五段回执。
- 输入：HTTP JSON（API 见 §2）；启动参数 `--port/--host/--data`。
- 输出：`GET /api/state` 全状态（含派生状态）；各 POST 返回更新后对象，
  非法流转返回 400 `{"error": 原因}`；状态持久化到 `--data` JSON 文件。
- 不做什么：不派活、不调用外部模型、不发消息、不做 3D 渲染（前端 2D
  分层+真实事件线）；不管理成员增删（种子名册在 `SEED_MEMBERS`，改名改
  那里）；不鉴权——只绑回环或可信内网，对外暴露须自加反代鉴权。
- 替换点：托管 Space 版按 `docs/implementation-details.md` 重建同等语义
  接口；前端可整体替换，只要只读 `/api/state` 投影、不回写状态。

### 1.2 工具脚本 `src/tools/*.py`

共同契约：零依赖、命令行进出、退出码语义写在各自 `--help`/文件头；
不建卡、不登记心跳（落账是调用方总经理的职责，工具只干活或只判定）；
密钥只从环境变量读，永不进命令行/日志/产物。

| 脚本 | 职责 | 输入 | 输出 | 不做什么 / 替换点 |
|---|---|---|---|---|
| `dispatch_employee.py` | 一条命令派 API 员工（单轮问答） | env 三件套 + `--card/--task(-file)/--out` | 产物文件（头标「待总经理验收」）+ 工单日志 jsonl | 不带工具循环；换通道改 `call_employee()` 适配点 |
| `agent_worker.py` | 外部模型文件/终端工具循环 | env 三件套 + `--workdir/--task(-file)/--max-steps` | 任务目录内改动 + 结果摘要 | 路径牢笼外不读写；核心工具不给；`--selftest` 无 env 可跑 |
| `dispatch_check.py` | 账本漂移自检（七类） | state JSON（面板状态文件可直喂） | 问题清单；退出码 0 无问题/1 有问题/2 用法错误 | 只报告不修复；兼容 camelCase/snake_case 与 `{"data":{}}` 包装 |
| `patrol_federation.py` | 巡检真跑防双停执行者 | 联邦工单 JSON + `--now`/`--dry-run` | actions JSON + chaseCount/lastChaseAt 原子回写；0 正常/2 输入错 | 只判定+回写账本，催办/降级动作由巡检调用方执行 |
| `patrol_push.py` | 巡检推进判定 | 卡片 JSON + `--now` | actions JSON（wake/assign/escalate/gate_red）；0 无动作/2 有动作 | 只产动作清单，执行与回写由调用方做 |
| `federation_lease.py` | 联邦防双停巡检 | 工单状态 JSON | 动作清单（chase_ack/open_parallel_slice/chase_progress/degrade_takeover/chase_review/double_stop_alarm）；0/2 | 调用方必须回写 chaseCount/lastChaseAt，否则降级永不触发 |
| `check_trusted_share.py` | 放心员工占比/玩具任务机检 | dispatch-log.jsonl + `--trusted` 名单 | 占比报告 | 名单不写死：参数或 env `DISPATCH_TRUSTED_EMPLOYEES` |
| `stale_check.py` | 过时卡判定 | state JSON | 疑似过时卡清单；0 无/1 输入非法/2 有疑似 | 只判定不改卡 |
| `intake_check.py` | 入口判定（顾问+建卡） | 任务描述文本 | JSON `{consult,card,hits,rule}` | 关键词判定，可按本地口径改词表 |
| `advisor_trigger.py` | 顾问触发判定 | 任务描述（`--self-test` 自检） | 是否咨询+命中理由 | 只判定，咨询本身走顾问通道 |
| `rate_calc.py` | 按 RPM/TPM 算派发并发 | `--rpm/--tpm/--avg-tokens/--avg-seconds` | 推荐并发与每分钟路数 | 示例数字非厂商限额，注册前调研见 `docs/hr-research.md` |
| `run_checks.sh` | 统一自检入口 | 无（包根或任意目录调用均可） | 逐条 PASS/FAIL，末行 ALL CHECKS PASS；退出码 0/1 | 新增自检往里加一行 `run` |

### 1.3 技能 `src/skill/SKILL.md` + 触发片段 `src/agents/AGENTS.snippet.md`

- 职责：教主 AI 怎么做调度——触发判定、建卡门槛、派活三件事、WIP、
  验收门、汇报格式、名册分工。技能 description 是触发器。
- 输入：常驻指令文件贴入触发片段；技能目录名须与 SKILL.md 内 `name:` 一致。
- 输出：行为约束（提示词层）。不做什么：不执法——执法在服务端门禁与
  自检；触发可能漏，如实标注（见 DECISIONS 第 10 条）。
- 替换点：名册/路由表按本地团队改；规则本体改动同步 `docs/spec.md`。

### 1.4 模板 `src/templates/` 与样例 `src/examples/`

- 职责：任务卡/看板镜像/名册/组织层级/咨询包/证据映射的字段模板；
  样例给合成数据与机检（`check_pilot.py --self-test`）。
- 输入/输出：复制后自填；样例数据全合成（`*.invalid` 邮箱占位）。
- 不做什么：`org-hierarchy.json` 只是层级规格参考，面板不读它；
  `panel.html` 只是指向 `src/panel/` 的入口说明。
- 替换点：字段增删先改 `docs/spec.md` 与本契约 §3，再改模板。

### 1.5 配置 `config/config.example.yaml` + `policy.example.md`

- 职责：槽位、WIP、额度、数据边界、3D、好友租约、审查司、巡检的
  可分享规格；本地绑定复制为 `config.local.yaml` 自填，不进包不提交。
- 输入：每项注释写明填什么；凭据只写引用（`env:变量名` / `file:路径` /
  `roster:名册ID`），密钥本身永不进配置文件。
- 不做什么：面板不直接读 config（面板种子在 server.py）；config 是
  团队级规格与本地绑定的登记处，两处口径须人工对齐。
- 替换点：`truth_source: panel|space|board` 三选一决定真相源形态（默认 panel 主入口）。

### 1.6 巡检（定时任务）

- 职责：每 30 分钟查停滞/待机/review 积压/Ready 不足/API 闲置/顾问
  未用/阻塞等主人，生成 push 并消费，直接补派或催办；无异常只登记
  不打扰；每轮回写巡检记录（时间/发现/补派卡号）。
- 输入：cron 或平台定时任务调 `POST /api/patrol/run` +
  `POST /api/push/consume`（body 带 `trigger:"cron"`），或离线喂
  `patrol_push.py` / `federation_lease.py`。
- 输出：push 动作与消费记录（含触发来源，重复消费不重执）。
  注意：push 的 assign 消费只落卡并指定执行者，卡停在 ready，
  **不自动进 running**——执行者接单开工时才由总经理/执行者推进
  到 running 并登记真实事件；卡停 ready 是正常待开工状态，
  不是巡检没生效。
- 不做什么：巡检只能催办/指派/升级；真正唤醒总经理会话靠平台定时
  任务把结果送进会话，这一步包内无法代劳，按你的平台机制接。
- 替换点：阈值（心跳过期 30 分钟、ACK 30 分钟、租约 30 分钟）可调，
  调完同步 config 与技能口径。

### 1.7 联邦通道适配器（外部通道替换点）

核心只认工单与回执语义（§3.4、§4），通道可换：平台连接消息、共享
笔记、留言板 API、邮件均可。适配器必须提供四个原语，核心不改：

```text
interface ChannelAdapter {
  connect(credentials_ref) -> ConnectionHandle   # 凭据只传引用，连接层绑定 team_id+agent_id
  disconnect(handle)
  send(envelope) -> TransportReceipt             # {transport_msg_id, accepted_at, error?} 只证送达通道
  receive() -> Envelope[]                        # 或 onReceive(callback) -> Unsubscribe
  onAck(callback) -> Unsubscribe                 # AckEnvelope={message_id,ticket_id,acked_at,status:ok|void,reason?}
  health() -> {online, latency_ms, last_heartbeat_at}
  identity() -> {team_id, agent_id, session_id, connection_id}  # 见 §4.1
}
```

- 不做什么：适配器不解析业务语义、不改工单状态、不决定球权（球权只由
  回执段推进）；不做幂等去重与签名验证（核心/连接层做），但传递原始
  连接身份；不缓存业务状态，只缓存传输级重试队列。
- 替换点：换通道只改传输协议、认证握手、序列化、重试/退避、限流；
  不改信封 schema（§4.5）、状态机、球权逻辑、账本、证据等级、呈现文案。
- 同型适配器还包括：API 员工通道（`dispatch_employee.py` 的
  `call_employee()`）、顾问咨询通道、巡检唤醒通道——都只提供
  send/receive/ack/health 语义，核心不感知通道实现。
- 附录协议：`docs/dual-team-protocol.md`（DCCP 信封）是可选的线缆级
  信封实现参考，与本契约冲突时以本文件五段回执+ACK 交球为准。

## 2. 面板 API（字段级）

| 方法 | 路径 | 请求字段 | 响应 / 拒绝条件 |
|---|---|---|---|
| GET | `/` `/index.html` | — | 前端单页 |
| GET | `/api/state` | — | `{members[],tasks[],events[],sessions{},pushes[],consumptions[],orders[],seq{},metrics}`，成员含派生状态 |
| POST | `/api/tasks` | `{title,owner,reviewer,acceptance,scope,project,status}` | 建卡对象；owner=reviewer 拒绝 |
| POST | `/api/tasks/{id}/move` | `{to,actor,evidence?}` | 状态机 `backlog→ready→running→review→done`（+blocked/archived/done 重开 running）；ready 必填验收/owner/reviewer；review 须证据；done 须证据+审查 pass+reviewer 操作 |
| POST | `/api/tasks/{id}/assign` | `{executor}` | executor 落卡+球随执行者+登记事件 |
| POST | `/api/tasks/{id}/review` | `{actor,pass,evidence?}` | 审查记录；执行者自验收拒绝 |
| POST | `/api/sessions/{id}/heartbeat` | `{memberId}` | 只更新在线时间，响应注明「心跳只证在线」 |
| POST | `/api/sessions/{id}/events` | `{memberId,type,taskId,note,target?}` | 真实事件对象（工作中认事件） |
| POST | `/api/patrol/run` | `{trigger:cron\|manual,thresholdMinutes}` | 生成 pushes（wake/assign/escalate/gate_red） |
| POST | `/api/push/consume` | `{trigger,pushId?}` | 逐条消费，assign 真落卡，重复消费不重执，记录含 trigger |
| POST | `/api/orders` | `{title,fromTeam,toTeam,ballHolder,deadline}` | 联邦工单对象 |
| POST | `/api/orders/{id}/segments` | `{segment,actor,ballHolder}` | 五段回执推进；无接单不显示进行中 |

托管 Space 版接口（create_task/move_task/list_tasks/heartbeat/
dispatch_task/ack_dispatch 等约 80 个）语义对照见 `START-HERE.md` §2
与 `docs/implementation-details.md` §2；本包面板实现其核心子集。

## 3. 消息与事件格式（字段级）

### 3.1 任务卡字段

基础：`id, title, goal, owner, reviewer, scope, file_lock,
forbidden_zone, state, acceptance, evidence, merge_gate, next,
depends_on, parent_id, priority, data_classification, source, history,
last_activity, resume_count`。blocked 另记 `blocked_from, blocked_reason,
已试方案, unlock_condition, 等谁, next_review_at`。
执行：`permission_level(T0-T3), quota_cap, input_snapshot(版本/哈希),
tool_log 摘要, duration, quota_used, rework_count, claimed_result,
verified_result, review_decision`。
门禁与证据：`gates{分工/顾问/api_review/脱敏/证据/独立验收:
{status,by,at,note}}`、`evidence_map[{criterion,evidence_ref,method,
result:pass|fail|untested}]`、`evidence_scope`、`residual_risk{风险,
责任人,截止,复查触发}`、`parent_acceptance`、`taint_status
(clean|internal|sensitive|unknown)`、`data_lineage`、`budget_blocked`、
`expected_benefit`、`advisor_consult_limit/count`。
防重复交付：`idempotency_key, lease_id, fencing_token, sequence_number,
input_fingerprint, stage_breadcrumb, lease_expiry`。

### 3.2 状态枚举

- 卡状态：`backlog → ready → running → review → done`；任一未终态可进
  `blocked`（记 blocked_from，解锁回原状态或 ready）；`cancelled/
  archived` 不复活，续做新建卡引用旧卡；review 不合格回 running；
  done 重开须原因与新验收。`empty` 是回报类型不是状态。
- 成员状态：待命 / 工作中 / 等主人 / 离线。
- 任务维状态：待派 / 已派 / 进行中 / 阻塞 / 待验收 / 完成 / 取消。
- 回报可信度：正常 / 逾期 / 未确认。每条状态带 `observability:
  observable|partial|unavailable`。
- 展示八态（派生投影）：工作中/验收中/等主人/等别人/卡住/就绪/待命/
  离线·未实报，映射定版见 `docs/spec.md` §11.2。
- WIP（只数叶子执行卡）：running 3–5、review ≤2、Ready ≥3。

### 3.3 事件字段

真实事件：`{id, kind(start|progress|submit|complete|blocked|assign|
review|patrol|federation|…), actor, target, taskId, note, at}`。
连线只由真实事件画、带卡号，无事件不画线。心跳：`{sessionId, memberId,
taskCode, doing, waitingFor, nextStep, heartbeatAt}`，只证在线。
状态证据至少含 `last_updated_at, heartbeat_at, sequence_number,
task_id, input_fingerprint, stage_breadcrumb, lease_expiry`。

### 3.4 联邦工单与回执字段

工单（发起方填）：编号 `FED-YYYYMMDD-<发起方缩写>-<序号>`（全联邦
唯一、不可复用）、项目（带项目色）、发起方负责人（单一）、接活团队、
对方接单会话名（接单后回填）、内容与输入、验收标准（可判定 checklist）、
球权（发起方/接活方/第三方/已交回/已关闭）、时限与优先级、发送时间、
双方归属会话 ID（按 ID 路由，不按标题猜）。
状态：已发送 → 已收到 → 已接单/已拒绝 → 进行中（风险/阻塞单列）→
已交回 → 已关闭；超时未确认、失败/取消单独标。
五段回执（统一口径，每段带工单编号）：接活方回前四段——①收到
（30 分钟内，格式 `[编号] 收到，接单会话=<会话名>，预计接单判定=
<时间>`）②接单/拒绝（执行会话、计划、预计交回 / 拒绝理由）③进度
（已完成/卡点/球权是否转移）④交回（逐项验收结果+证据，未测项明说）；
发起方回第五段⑤审核（验收通过关闭 / 不通过退回返工）。
面板枚举：`received|accepted|progress|delivered|reviewed`
（收到/接单/进度/交回/审核）；信封 kind 对应 `receipt.received/
accepted/progress/submitted/review`，submitted 即 delivered 段，
全包统一称「交回段」。
跨队消息头强制：`[项目|收件方|工单|类型|状态]`，类型
`TASK|ACK|UPDATE|RESULT|REVIEW|HANDOFF`，状态
`NEW|ACCEPTED|RUNNING|DONE|BLOCKED`；缺失或冲突一律 BLOCKED 不猜归属。

## 4. Muse 之间怎么交流（专章）

### 4.1 身份怎么防冒名

- 身份与授权分开：好友 Muse 有自家团队，不等于其团队自动取得本方权限；
  授权按任务租约给（可见任务/指定附件、工具白名单、子 agent 默认禁止、
  lease_id/lease_expiry），生命周期 INVITED → CONFIRMED → WORKING →
  BLOCKED → COMPLETED → LEFT/REVOKED，离开即回收全部授权、旧
  fencing_token 立即失效。
- 每条跨队消息带消息头（项目/收件方/工单/类型/状态）与工单编号；
  回执必带编号，编号唯一不可复用，两边各存一份工单记录对账。
- 会话归属按登记表 ID 路由（项目→会话名+会话 ID），不按标题或最近
  活跃猜；分不清问主人，不默认最新。错投：冻结→声明→原文 HANDOFF
  转交→错误回复作废→正确方重新 ACK→登记对账。
- 网页顾问类员工用身份断言四元组（账号/会话/任务/时间）登记，
  一任务一新会话，结果本地实测后才合入。
- 通道层身份（连接账号、签名、共享密钥引用）由适配器 `identity()`
  提供；核心只认工单编号+回执链，通道账号对不上登记表即 BLOCKED。
- 身份字段（全部来自平台连接层，消息体内同名字段仅作展示）：
  `team_id`（团队标识，全局唯一）、`agent_id`（助手实例，团队内唯一）、
  `owner_ref`（主人标识单向 hash，只用于权限判定不展示原文）、
  `session_id`、`connection_id`（平台颁发，绑定 team_id+agent_id）、
  `display_name`（展示名，**不可作身份依据**）、派生
  `principal=team_id/agent_id`（球权持有方标识）。
- 来源校验：连接建立时平台颁发 connection_id 并绑定身份；入站消息
  `from` 必须与连接绑定一致，不一致丢弃并记冒名事件。自报「我是 X」
  不算身份。经中转/转发的消息必须带 `source_trace`（每跳
  connection_id/team_id/agent_id/received_at/forwarded_at），无
  source_trace 的转发消息拒收。连接层对每条消息算 HMAC（会话密钥），
  核心校验签名，失败冻结原文转交（见下）。
- 冒名/错投处理：疑似冒名或错投不执行、不改状态，原始字节写审计
  日志（raw_bytes/received_at/connection_id）转交管理员队列，返回
  `nack(suspicious_origin)`；回执 ticket_id 与会话不匹配或 from 与
  工单 assignee 不匹配 → 该回执 void、不更新任何卡、记 void_reason。
  重放防护：message_id+idempotency_key 去重，重复消息返回已处理
  结果，不重复写账本。

### 4.2 消息怎么确认收到与接单

- 送达通道 ≠ 对方收到 ≠ 接单，三段分开：通道回执只证发出；对方
  30 分钟内回「收到」段（带接单会话名）才算收到；回「接单」段
  （执行会话/计划/预计交回）才算接单、球权才转移。ACK≠DONE。
- 本方派工同理：dispatch 后等 ack_dispatch，重复派工幂等返回原单，
  fencing_token 只收最新，旧执行者醒来提交一律拒绝。
- received 与 accepted 严格分开：received 只证消息到达对方进程，
  不改变球权与 assignee，载荷 `{received_at, receiver_version?,
  queue_position?}`；accepted 才交球，载荷全部必填
  `{accepted_at, scope_echo（工单边界复述数组，防误解）,
  expected_receipt_at, assignee{team_id,agent_id}, lease_seconds}`，
  缺 scope_echo 或 expected_receipt_at 视为无效接单、不交球。
  拒绝载荷 `{rejected_at, reason_code, reason_text, retry_after?}`，
  reason_code 枚举 `capacity_full|out_of_scope|policy_violation|
  duplicate|invalid_payload|not_authorized`；收到拒绝后球权回发起方，
  retry_after 到期前不重发。
- 计时：发出后球权仍属发起方（awaiting_ack，assignee 为空）；
  T_received=30 分钟无 received 标超时未确认、球权不变；
  received 后 60 分钟（或工单 SLA）无 accepted 催办；只有 accepted
  被发起方 ack 确认后球权正式转移、租约开始。

### 4.3 回复怎么回流

- 回执与结果回**归属项目会话**接球干活，不回发起闲聊/调度会话；
  调度会话只看机制与状态。错会话收到结果同轮转交归属会话并确认接球。
- 交回证据格式与内部验收一致：逐项结果+证据（链接/commit/日志），
  实测/模拟/未测分清；本地先验收，请求方终验；对方自报完成≠本方 done。
- RESULT 后验收 PASS 才关单；验收意见只回具体缺陷，返工回原卡。
- 账本归属：所有回执经适配器 receive() 进发起方账本写入工单
  timeline，发起方账本是唯一事实源，对方本地状态仅作缓存。改卡权限：
  工单主卡（status/assignee/priority/due_at）仅发起方能改，对方只能
  经回执建议；timeline 双方可追加（对方追加须带 evidence）；子任务卡
  持球方改 progress/status、发起方改 priority/due_at；证据附件上传方
  拥有、双方可读。
- 证据等级：E1 自述（仅进度参考）、E2 可追溯引用（链接/日志/截图
  hash，可复核）、E3 可执行验证（测试报告/CI/签名产物，可作验收
  依据）。交回段至少 E2；审核通过需 E3 或人工确认。交回≠验收通过：
  delivered 后状态是「已交回待审核」，reviewed 通过才关闭，不通过
  退回返工（球权暂留对方或转回发起方，由审核段决定）。

### 4.4 断线 / 扣留 / 超时怎么呈现

- 30 分钟无「收到」回执 → 工单标**未确认**（灰虚线），发起方自动
  追问一次（chase_ack）并同轮开并行切片不停工；追问后仍无回执 →
  升级主人，说明卡在哪一层（没送达/对方没会话接/对方忙），由主人
  决定等、换人还是自己干；不许无限沉默。
- 持球租约 30 分钟、心跳 5 分钟续租；租约过期 chase_progress；
  二次催办无进展 degrade_takeover：标对方疑似离线、球转回原方推进
  可做部分（provisional），对方回来补真验收，只阻塞翻默认/发布。
- 交回超时 chase_review 催发起方验收；双方互等/无球主
  double_stop_alarm 升级双方总经理。球权在谁手里谁负责解释。
- 成员侧：心跳/事件超 30 分钟只降可信度「未确认」+停工作动画，
  不判离线、不判阻塞；数据源断供冻结快照标 degraded。
- 扣留（held）状态位：消息被中间层/审核扣留未投递时标
  `held_for_review`，与未送达/已送达未读/对方离线严格区分，不塌缩
  成「未确认」。held 消息不进对方收件箱，看板显示「扣留审核中，
  未发出」+扣留原因+审核人；审核通过才发送转 sent，拒绝作废记原因；
  不得用「发送中」动画冒充已发送。通道适配器须能回报 held 状态，
  不能回报的通道在契约里标注该状态不可观测。
- 呈现文案（静态标签，不用动画表状态）：无 received「未确认收到
  （对方可能离线）」灰、不显示进度条；received 无 accepted「已收到，
  等待接单」；accepted「已接单，预计 {expected_receipt_at} 回执」+
  截止倒计时；progress 仅收到真实进度回执才显示百分比；delivered
  「已交回，待审核」；超时「超时未确认（{duration}）」红标+可信度
  降级；held「扣留审核中，未发出」；blocked/failed 带原因；closed 灰。
  阈值：T_progress 按工单周期（默认 24h 无 progress 催办，二次无
  进展可 provisional 接管）；持球租约默认 30 分钟（config 可调）到期
  未续租发起方可 reclaim；心跳 5 分钟、连续 3 次未心跳标离线但不改
  工单状态；双方互等超 15 分钟触发双停报警。
- 断线恢复对账：重连后双方交换 last_seen_message_id 与工单状态摘要
  digest；以发起方账本为准，缺失回执补发（带原 message_id 与
  idempotency_key），冲突以账本为准并记 conflict；对账窗口 5 分钟，
  超时标「对账未完成」并暂停新工单。
- **禁止假状态**：不许用动画、随机走动、假心跳、预置「工作中」冒充
  真实状态；无真实回报不显示工作中；演示/模拟数据必须标「模拟」；
  未确认、阻塞、未测就如实显示未确认、阻塞、未测。沉默不许冒充进行中。

### 4.5 消息信封字段表

| 字段 | 类型 | 必填 | 含义 |
|---|---|---|---|
| message_id | string (UUID) | 是 | 消息唯一 ID |
| idempotency_key | string | 是 | 幂等键，同业务动作重试复用 |
| ticket_id | string | 是 | 关联工单编号（FED-…） |
| session_id | string (UUID) | 是 | 会话 ID |
| from / to | object {team_id, agent_id} | 是 | 发送/接收方（连接层校验 from） |
| kind | enum | 是 | 见下 |
| sent_at | ISO8601 UTC | 是 | 发送时间 |
| fencing_token | int64 | 条件 | 持球/租约操作必填，单调递增 |
| lease_expiry | ISO8601 UTC | 条件 | 租约到期，持球消息必填 |
| payload | object | 是 | 业务载荷（各段字段见 §4.2/§4.3） |
| evidence | array<EvidenceRef> | 条件 | 交回/审核段必填 |
| source_trace | array<TraceHop> | 条件 | 转发消息必填 |
| correlation_id / reply_to / priority / ttl_seconds | — | 否 | 关联链/回复目标/优先级/存活期 |

kind 枚举：`ticket.create`、`receipt.received|accepted|progress|
submitted|review|rejected|blocked|risk|closed|failed`、`ack|nack|
ping|pong|cancel|hold|release`（hold/release 即扣留/放行）。
EvidenceRef：`{level:E1|E2|E3, kind:text|link|file|screenshot|log,
ref, hash?, captured_at?}`。TraceHop：`{connection_id, team_id,
agent_id, received_at, forwarded_at}`。缺必填字段拒收并返回
`nack(missing_field)`。

### 4.6 交流契约验收（可执行判定）

伪造 from 发送被拒且审计有冒名记录；缺信封必填字段拒收；
received 后 assignee 与球权不变；accepted 缺 scope_echo/
expected_receipt_at 不交球；30 分钟无 received 标超时未确认且
assignee 为空；reason_code 不在枚举拒收；对方 progress 进发起方
账本 timeline；对方直写工单主卡被拒；交回无 evidence 或 <E2 拒收；
delivered 后状态非 closed；无 received 时界面无进度条；心跳到达
不改工作状态；超时只降可信度不改 status 为 failed；held 消息不在
对方收件箱；重连 5 分钟内 digest 对齐；换 mock 适配器核心状态机
测试全过；重复 message_id 账本写入计数不变；双方互等 >15 分钟
双停报警；二次催办无进展 provisional 接管且原 assignee 可 reclaim。
