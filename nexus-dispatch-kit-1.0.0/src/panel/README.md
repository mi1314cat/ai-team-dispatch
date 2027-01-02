# 团队调度室面板（真代码，零依赖）

把调度室面板从平台托管复现成可独立运行的开源代码：Python 3 标准库 server +
单文件前端，无第三方依赖，状态落本地 JSON。种子数据是通用角色占位
（老板/总经理/顾问/审查验收/联邦协作者/执行子代理/API员工/巡检运营），
换成你团队的真实名册即可。

## 一条命令启动

```bash
python3 src/panel/server.py --port 8765
# 打开 http://127.0.0.1:8765
```

状态存 `src/panel/data/state.json`（首次自动种子，`data/` 已被 .gitignore 忽略）。
隔离实例：`python3 src/panel/server.py --port 8766 --data /tmp/state2.json`

## 首屏

紧凑一屏：四层办公室（L0 老板独占最上、L1 总经理、L2 顾问/审查/联邦平级侧栏、
L3 执行/API/巡检；桌面 420px、手机 300px、层高 84px、名牌 12px、手机无横滚）
+ 巡检条 + 现在/今日指标 + 任务卡 + 真实事件。线只由真实事件画、带卡号，无事件不画线。
心跳只证在线，工作中认事件，超 30 分钟无事件标「陈旧·未确认」。

## API 清单

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/state` | 全状态：成员（含派生状态）/卡/事件/push/消费记录/联邦工单/指标 |
| POST | `/api/tasks` | 建卡 `{title,owner,reviewer,acceptance,scope,project,status}`；owner=reviewer 拒绝 |
| POST | `/api/tasks/{id}/move` | 状态机 `backlog→ready→running→review→done`（+blocked/archived/重开）；ready 必填验收/owner/reviewer；review 须证据；done 须证据+审查 pass+reviewer 验收，非法流转拒绝给原因 |
| POST | `/api/tasks/{id}/assign` | 指派落卡 `{executor}`：executor+球随执行者+登记事件 |
| POST | `/api/tasks/{id}/review` | 审查 `{actor,pass,evidence}`；执行者不自验收 |
| POST | `/api/sessions/{id}/heartbeat` | 心跳 `{memberId}`（只证在线） |
| POST | `/api/sessions/{id}/events` | 真实事件 `{memberId,type,taskId,note}`（工作中认事件） |
| POST | `/api/patrol/run` | 巡检 `{trigger:cron\|manual,thresholdMinutes}`：查停滞/Ready未开工/review积压，生成 wake/assign/escalate/gate_red push |
| POST | `/api/push/consume` | 逐条消费 push `{trigger:cron\|manual,pushId?}`：assign 真落卡、escalate 升级、重复消费不重执，消费记录含触发来源 |
| POST | `/api/orders` | 联邦工单建单 `{title,fromTeam,toTeam,ballHolder,deadline}` |
| POST | `/api/orders/{id}/segments` | 五段回执 `{segment:received\|accepted\|progress\|delivered\|reviewed,actor,ballHolder}`；无接单不显示进行中 |

定时巡检示例（cron 每 30 分钟，自动消费并留触发来源）：

```bash
curl -s -X POST localhost:8765/api/patrol/run -d '{"trigger":"cron"}'
curl -s -X POST localhost:8765/api/push/consume -d '{"trigger":"cron"}'
```

## 陌生 Muse 验收步骤（全程命令）

```bash
python3 src/panel/server.py --port 8765 &          # 1. 启动
B=localhost:8765
# 2. 建卡进 ready（owner≠reviewer，验收必填）
curl -s -X POST $B/api/tasks -d '{"title":"验收卡","owner":"executor","reviewer":"reviewer","acceptance":"有证据","status":"ready"}'
# 3. assign 落卡（球随执行者）
curl -s -X POST $B/api/tasks/1/assign -d '{"executor":"api-employee"}'
# 4. running → review（带证据）
curl -s -X POST $B/api/tasks/1/move -d '{"to":"running","actor":"api-employee"}'
curl -s -X POST $B/api/tasks/1/move -d '{"to":"review","actor":"api-employee","evidence":"产物说明"}'
# 5. 无审查 pass 时 done 应被拒绝；审查 pass 后 done 成功
curl -s -X POST $B/api/tasks/1/move -d '{"to":"done","actor":"reviewer"}'   # 期望 400
curl -s -X POST $B/api/tasks/1/review -d '{"actor":"reviewer","pass":true}'
curl -s -X POST $B/api/tasks/1/move -d '{"to":"done","actor":"reviewer"}'   # 期望 done
# 6. 巡检 + push 消费（记录 trigger，重复消费不重执）
# 注意：链上无停滞卡时 created/consumed 为空属正常，不是失败；
# 想看到 push，先造一张停滞卡（如建卡后放着不推进）再跑巡检。
curl -s -X POST $B/api/patrol/run -d '{"trigger":"cron","thresholdMinutes":-1}'
curl -s -X POST $B/api/push/consume -d '{"trigger":"cron"}'
curl -s $B/api/state | head -c 600
```

## 硬门禁（三道门 + review 排队解耦）

本地 panel 与托管版同口径，服务端硬执行、绕不过：

- **分类**：按标题/目标（`goal`）关键词判级——重大/复杂开发（新功能/系统/平台/
  架构/重构/面板/协议/调度/重大/复杂/新项目/核心/迁移/集成，且标题非审查/巡检/同步类）、
  一般开发（开发/实现/修复/脚本/工具/编码/编程）、非开发不拦。
- **门1 开源调研 / 门2 顾问规划**：重大开发进 `ready`/`running` 须两门都过，
  一般开发只须门1。过门 = `gates.开源调研.status=pass`（顾问同理），或
  `status=exempt` 且带未过期 `expiresAt`（豁免须留痕，过期/缺过期时间视为未过门）。
  缺门拒绝 400 并一次报全，文案含 `门1/3`、`门2/3`。
- **门3 放心模型执行切片**：重大开发进 `running` 另须本卡或子卡（`parentId` 指向本卡）
  的 `owner` 在放心名单（adaption/beam/iceman，大小写不敏感包含匹配），或
  expedite 留痕（`expediteApprover`≠操作者且 `expediteReason`≥20 字，move 请求可带）。
  缺门拒绝文案含 `门3/3`。
- **review 排队解耦**：活跃位上限 2（`review` 且 `gates.门下省审查.status` 非
  `queued`/`interrupt_owner` 计数）。满员 move 到 review 不拒绝，标
  `queued`+`queueAt` 进 FIFO；`waitingFor` 含主人/老板（具体主人名用环境变量
  `DISPATCH_OWNER_NAME` 注入）标 `interrupt_owner` 不占位。离开 review
  （done/running/blocked/archived）后自动晋升队首：清 `queued` 改 `pending`，
  `history` 与事件留痕。
- **done**：须 `gates.门下省审查` pass（审查动作自动同步）且 reviewer 验收；
  `queued`/`interrupt_owner` 时拒绝并说明，排队中也不能偷跑审查 pass。
- 兼容：旧 `state.json` 无 `gates`/`parentId`/`waitingFor`/`history` 字段自动补默认不崩；
  建卡直接进 `ready` 同样过门，无旁路。

```bash
# 重大开发无调研/顾问进 ready → 400 一次报全门1/3+门2/3
curl -s -X POST $B/api/tasks -d '{"title":"新功能：调度面板重构","owner":"executor","reviewer":"reviewer","acceptance":"有证据"}'
curl -s -X POST $B/api/tasks/2/move -d '{"to":"ready","actor":"gm"}'   # 期望 400
```


## 自测

```bash
python3 src/panel/test_panel.py
```

覆盖：状态机拒绝、assign 落卡、push 消费幂等+触发来源、巡检生成催办、
无审查不 done、心跳不等于工作中/陈旧判定、联邦无接单不进行中+五段回执、
硬门禁三道门（无调研/无顾问/无放心切片/豁免过期被拒、expedite 与子卡切片放行）、
review 满员排队不拒、interrupt 不占位、空位 FIFO 晋升、排队中 done 被拒。

## 与平台托管版的差距（如实标）

本面板复现核心闭环（层级/卡/状态机/assign/心跳事件/巡检 push 消费/联邦五段回执），
不是托管版全部 action 的逐一复刻：3D 纵深渲染、顾问咨询登记、并行组、证据分级、
项目分色线聚合、成员增删改等未实现，差距对照见包根 README「诚实边界」与 CONTRACTS.md §2。
