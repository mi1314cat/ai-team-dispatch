# START HERE（工程包 1.0.0） — AI 团队调度接手包（给接手的 AI，一页看完就能干活）

> 真相源 = 调度室任务卡。主入口是包内真代码 `src/panel/`：`python3 src/panel/server.py --port 8765` 启动，`python3 src/panel/test_panel.py` 验收，统一自检 `bash src/tools/run_checks.sh`。若另建 Space 版调度室（slug 自填，示例 `dispatch`），冲突以调度室为准，先对账再派活；本目录是本地镜像与名册。
> 完整规则：技能 `ai_team_management`（`src/skill/SKILL.md`）；本地绑定：`config/config.local.yaml`（由 config.example.yaml 复制自填，不提交）；名册：`src/templates/roster.example.yaml` 自填。

## 0. 开工顺序（每次接手/新聊天先做，5 分钟）

1. 读 `~/AGENTS.md`「AI 团队调度触发」节 + 技能 `ai_team_management`（至少拓扑、硬门禁、名册分工、不停车四节）。
2. 调 调度室 `get_state`（或 `list_tasks` + `list_members` + `list_inbox`）对账：谁在跑、谁待验收、谁 blocked、等主人什么。
3. 跑自检：把 `get_state` 结果存 JSON 后 `python3 src/tools/dispatch_check.py <state.json>`，问题清单逐项处理或在卡上说明。
4. 登记自己的心跳（见 §3），再开始派活/干活。**没登记心跳 = 主人在调度室看不见你在干活。**

## 1. 复杂任务判定（自动触发，不等主人强调）

满足任一即走调度：**预计 >30 分钟 / 多人或多 agent 协作 / 对外交付 / 跨会话跟进**。
- 达门槛：第一动作先建卡再派活，首条回复带**卡号 + 成员分工**；无卡号汇报长任务须说明未建卡原因。
- 简单任务/单步问答：直接做，不建卡（误建卡同样是问题）。
- 执行中升级达门槛：立即补卡并标注「补建」；主人说「走调度」无条件建卡。
- 达门槛任务至少两方参与（owner ≠ reviewer），执行者不自标 done；总经理亲自执行须在卡上记理由。

## 2. 建卡与子卡（调度室 actions，slug 自填）

| 动作 | action | 必填/要点 |
|---|---|---|
| 日常编码/分析小任务 | API 员工 A 日常模型 | 文件活走 agent-worker（list/read/write、路径牢笼、步数上限） |
| 硬活/长程编码/代码审查 | API 员工 A 强模型 | 推理模型 max_tokens 给足 |
| 第二意见/挑错复核 | API 员工 B，或独立子代理 | 顾问未绑定时用替代并在卡 evidence 标来源，不假装顾问在职 |
| 多模型试用 | 聚合路由（派活前探针） | 重要结果独立复核 |
| 查卡对账 | `list_tasks` / `get_state` | 派活前先查，防重复建卡、查文件锁冲突 |
| 建父卡 | `create_task` | 目标、owner=总管（总经理）、reviewer、scope/文件锁、acceptance、forbidden、priority；父卡只管目标/预算/总验收，不直接派执行者 |
| 建子卡 | `create_task` + `parentId` | 每片垂直切片、单一 owner（真执行者，不是总经理）、reviewer≠owner、acceptance 清单、dependsOn 只挂真前置、文件锁归属；嵌套最多两层 |
| 改字段/写证据 | `update_task` | evidence 四件（来源/方式/链接或命令/输出摘要）+ 实测/模拟/未测标注；gates、evidence_map 同步维护 |
| 状态流转 | `move_task` | `backlog→ready→running→review→done`（旁支 blocked/archived）；服务端门禁会拒：无验收进 ready、owner=reviewer、无证据/untested 标完全通过进 done、执行者自标 done——被拒就补字段，不许绕过 |
| blocked | `move_task`→blocked | 必填卡点/已试/解锁条件/等谁；解锁回 blocked_from |
| 归档 | `archive_task` | 不物理删除；cancelled/archived 不复活，续做新建卡引用旧卡 |

**面板模式对照**（只装了 `src/panel/` 真代码、没有 Space 时，上表 action 换成面板 API）：
`list_tasks/get_state`→`GET /api/state`；`create_task`→`POST /api/tasks`；
`move_task`→`POST /api/tasks/{id}/move`；指派→`POST /api/tasks/{id}/assign`；
审查→`POST /api/tasks/{id}/review`；`heartbeat`→`POST /api/sessions/{id}/heartbeat`；
`report_session_event`→`POST /api/sessions/{id}/events`；
巡检→`POST /api/patrol/run` + `POST /api/push/consume`；
联邦工单→`POST /api/orders` + `/api/orders/{id}/segments`。
面板状态文件可直接喂 `src/tools/dispatch_check.py src/panel/data/state.json` 自检。
§0 第 1 步的 `~/AGENTS.md` 指你自己平台的常驻指令文件，触发节原文在包内 `src/agents/AGENTS.snippet.md`，照 INSTALL §3 贴入。

WIP（统一口径）：执行中叶子卡 **3–5 路**、review **≤2**、Ready 常备 **≥3**；低于 3 路且有合格 Ready 没派 = 停车。交回/轮末/定时/阻塞四触发同轮查 Ready 补派，再汇报。

## 3. 会话、心跳、真实事件与工单（看不见人 = 没维护这几样）

- **会话登记**：每一路（子代理/API 员工/外部会话/顾问咨询）开工先 `register_session` 登记独立 sessionId（带 memberId + taskCode）；一路一 session，不共用。
- **真实事件**：工具调用/发消息/阶段进展/交回用 `report_session_event` 回写（kind=start/progress/submit/complete/blocked 等）。**心跳只证在线 ≠ 工作中**，看板只认事件；超 30 分钟无事件自动降未确认，靠回写事件解决。
- **心跳**：开工、换任务、交回时调 `heartbeat`（memberId、sessionId、taskCode、doing、waitingFor、nextStep，字段名以 schema 为准）；成员状态用 `update_member_status` 维护三维状态，派活同轮置 working、交回同轮更新。
- **工单**：正式派工走 `dispatch_task`（无卡或卡缺目的/范围/禁止/完成证据会被拒派；重复点击幂等返回原单）；接单回 `ack_dispatch`（ACK≠DONE，fencing_token 只收最新）；进度用 `report_dispatch` 回写。派了外部员工却没有工单记录 = 没法证明用上了。
- **收件箱**：等主人拍板/异常走 `list_inbox` / `save_inbox`，攒批问，不逐项打断、不停全队。

## 4. 派活路由（示例，按你的名册改；按名册真派，别只在汇报里提名字）

| 活的类型 | 派给谁 | 通道/要点 |
|---|---|---|
| 日常编码/分析小任务 | API 员工 A 日常模型 | 文件活走 agent-worker（list/read/write、路径牢笼、步数上限） |
| 硬活/长程编码/代码审查 | API 员工 A 强模型 | 推理模型 max_tokens 给足 |
| 第二意见/挑错复核 | API 员工 B，或独立子代理 | 顾问未绑定时用替代并在卡 evidence 标来源，不假装顾问在职 |
| 多模型试用 | 聚合路由（派活前探针） | 重要结果独立复核 |
| 有界执行、独立审查、真干活 | 平台子代理 | 派活简报六项：卡号/目标/范围与文件锁/约束授权/验收/交接物与回报格式；普通子代理无实时浏览器 |
| 客户端真连复测/互审/攻坚 | 联邦协作者（好友的 agent，联邦部） | 平级非下属；跨团队只交工单与证据，不进对方调度室；按双方分享规则逐项核对 |
| 网页版 AI（GPT 等账号类） | 网页员工（若已入册） | 一任务一新会话、身份断言四元组、只用总管云浏览器+自有账号、结果本地实测后才合入；未入册先走入职四关+主人点头，不自行注册 |

**放心模型真干活**（详见 `docs/trusted-models.md`）：主人指定放心厂商默认派执行切片（文件活走 agent-worker），审查只占一路；子代理只接需要平台工具的活。达门槛任务至少一路放心模型执行子卡，不用在卡上写豁免理由。禁止玩具派活（任务包 <200 字或无验收不算派活，审查不冒充执行）。汇报加报三数：放心模型执行路数/审查路数/玩具任务数（`src/tools/check_trusted_share.py` 机检）。

数据边界：数据边界按主人定的口径（示例：只有上传 GitHub 前严审脱敏，其余任务所需内容可给员工看）；**密钥/token/密码本身永不外给**，生产机默认不动。返工两次不过升级主人，不原地烧额度。

## 5. 验收门（done 之前逐项过）

1. 规格符合 → 质量与失败路径，两段验收；对外交付/核心资产/规格争议必须独立验收（没参与执行的人）。
2. evidence 四件齐全 + 实测/模拟/未测三分，禁止跨级宣称；evidence_map 有 untested 不许标完全通过。
3. gates 逐项留痕（分工/顾问或第二意见/GitHub 上传前审查/证据/独立验收）；父卡 done 前全部子卡终态 + 总验收证据。
4. 网页/面板交付真浏览器逐项点；结论与主人实测冲突以实测为准。

## 6. 汇报格式（固定四段）

结论先行 → 谁做了什么（分人分卡号）→ 验收状态（实测/模拟/未测分开）→ 下一批：已派 X 路 / Ready 剩 N / 等主人 M 项。无合格下一批明说收口，不发明任务；汇报完不停工，下一批先派好再汇报。

## 7. 常见坑（主人已实测踩过，逐条对照）

- **卡建了不维护**：状态停在 backlog、没心跳、成员全 standby → 调度室看不见任何人在干活。派活同轮 `move_task`+`heartbeat`，交回同轮更新。
- **owner 全填总经理**：等于包办，子卡 owner 必须是真执行者；总经理只做拆解/派活/验收/汇报，亲自执行记理由。
- **外部员工只提名不用/只派审查**：放心模型只收到审查或十几字玩具任务、执行全落子代理 = 没用上。默认派执行切片，玩具任务不计派活，见 `docs/trusted-models.md`。
- **连线太笼统**：颜色=项目、线型/箭头=动作、标签=卡号+动作词，见 `docs/project-lines.md`。
- **分享藏私**：每样优化同轮进开源包并上传 GitHub（严审脱敏），本地版与分享版不许两张皮。
- **只等主人强调才走调度**：触发靠本页 §1 判定 + AGENTS 常驻节 + 技能 description，漏触发同轮补卡标注。
- **状态演忙**：无真实回报不许标工作中；心跳过期就让它显示未确认，先登记再干活。
- **review 堆积/Ready 断粮**：review >2 先验收后派新；Ready <3 当轮拆分补齐。
- **双队互等双停**：联邦工单每轮巡检喂 `src/tools/federation_lease.py <tickets.json>`（ACK 才交球、持球租约 30 分钟、超时催办同时本方开并行切片、二次催办无进展降级接管 provisional、双方互等双停报警升级双方总经理）；动作执行后把 chaseCount/lastChaseAt 回写工单，否则降级永不触发。自检 `python3 src/tools/federation_lease.py --selftest`；规则权威 `docs/federation-receipts.md`。
