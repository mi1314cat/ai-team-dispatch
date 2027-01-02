# Changelog

## 1.0.0 修订三（D3b 面板增量同步）

- 同步硬门禁面板增量进正式包 `src/panel/`：server.py 三道门
  （开源调研/顾问规划/放心模型执行切片）+ review 排队解耦，
  test_panel 增至 7 测试；panel README/INSTALL 口径同步。
  至此根目录旧布局与正式包子目录增量对齐，后续增量先落子目录。

## 1.0.0 修订二（D3 增量同步）

- 同步巡检真跑增量进正式包：`src/tools/patrol_federation.py`（真调用
  federation_lease 判定并原子回写 chaseCount/lastChaseAt）+ 样例
  `src/examples/federation-tickets.sample.json`；run_checks 增至 8 项，
  INSTALL/tools README/CONTRACTS/federation-receipts 口径同步。
  根目录旧布局与正式包子目录不再两张皮，增量以子目录为准同步。

## 1.0.0 修订（复刻方缺陷回补）

- INSTALL 第 0 步补获取路径：仓库无 zip，写明 git clone 后进
  `nexus-dispatch-kit-1.0.0/` 子目录（或 zip 解压）两种方式，旧布局勿装。
- INSTALL/README 自检期望末行与实际输出对齐：`ALL CHECKS PASS (exit 0)`。
- CONTRACTS 巡检节明说：push assign 只落卡停 ready，不自动 running。

## 1.0.0 完整工程包（陌生 Muse 照包复刻）

- 结构归一：源码进 `src/`（panel/tools/skill/agents/templates/examples），
  文档引用路径同步适配并实测；排除状态数据、缓存、日志与一切凭据/私人数据。
- 档案补齐：`VERSION`（全包统一 1.0.0）、`DECISIONS.md`（12 条决定/理由/代价）、
  `CONTRACTS.md`（统一模块契约表、字段级定义、外部通道适配器接口、
  Muse 间交流专章：身份防冒名、ACK 交球、回复回流、断线/扣留 held/超时呈现）、
  `TEACHING.md`（统一阅读顺序、逐模块验收、独创与借鉴出处）。
- 口径统一：联邦回执统一五段（收到/接单/进度/交回/审核）；config 默认
  truth_source=panel 与主入口对齐，逐字段注释并写清 config 与 roster 谁为准；
  清理悬空/孤儿文档引用，文档地图补全。
- INSTALL 每步补常见坑与解法，含解压校验 MANIFEST、复刻验收清单。
- 打包：`MANIFEST.sha256` 全包校验和 + zip；敏感扫描个人标识零命中。
- 诚实边界不变：核心闭环真代码可跑，托管 Space 版约 80 接口与 3D 为
  规格+构建提示词，非逐行复刻。

## 0.9.x 未发布改动（并入 1.0.0）联邦防双停落地 + 入口补齐

- 新增 `src/tools/federation_lease.py`：联邦防双停可执行巡检（ACK 才交球、持球租约、超时催办+开并行切片、二次催办无进展降级接管 provisional、交回催验收、双停报警），无平台绑定，`--selftest` 6 场景自检并纳入 `src/tools/run_checks.sh`；规则见 `docs/federation-receipts.md`，README/INSTALL/START-HERE 入口同步提及。
- `INSTALL.md` 重写为拎包入住顺序：面板启动→验收→装技能与触发片段→填本地绑定→工具清单→定时巡检→构建顺序与可选 Space 版，附复刻验收清单。
- `src/tools/patrol_push.py` / `src/tools/dispatch_check.py` 修复并补合成样例（`src/examples/patrol-cards.sample.json`、`src/examples/state.sample.json`），统一自检 `bash src/tools/run_checks.sh` 覆盖样例回归。

## 0.9.0 面板真代码进包 + 入口与脱敏修复

- 新增 `src/panel/` 面板真代码（server.py + index.html + test_panel.py，Python 标准库零依赖）：一条命令启动 `python3 src/panel/server.py --port 8765`，验收 `python3 src/panel/test_panel.py`；四层办公室（当前 2D 分层+真实事件线）、任务状态机与门禁、assign 落卡、审查、心跳/事件、巡检 push 消费、联邦五段回执。`src/templates/panel.html` 存根已替换为指向 `src/panel/` 的入口说明。
- 入口接真代码：INSTALL 第一条给启动+验收命令并补齐工具清单，README/START-HERE 目录与入口同步 src/panel/；`docs/space-build-prompt.md` 标注为可选 Space 构建提示词、非主入口；`docs/3d-implementation.md` 如实降级为设计说明（未含完整 3D 代码）；`docs/implementation-details.md` 注明 panel 已实现核心闭环、其余为规格。
- `src/tools/agent_worker.py` 通用化：删平台绑定路径/凭据助手/写死厂商与模型，改读环境变量 DISPATCH_API_BASE / DISPATCH_API_KEY / DISPATCH_MODEL；无 env 时 `--help`/`--selftest` 可跑。`src/tools/check_trusted_share.py` 放心名单改 `--trusted` 参数/环境变量，默认示例名。
- 脱敏：私人项目名与协作者昵称换通用示例，私人事故链抽象成通用教训，SSH/发布私人姿态改通用原则，厂商限额数字标明示例数字。
- 新增 `src/tools/run_checks.sh` 统一自检入口；根 `.gitignore` 补 src/panel/data、data、日志、out、state.json、.env.*、.tmp 等，防真实账本误提交。config 示例版本对齐 0.9.0。

## 2027-01-01 组长监工打分

- 新增组长岗：子代理专职真机验收+模型打分，分档路由（≥80 硬活/65–79 常规/50–64 低级/<50 停用），总经理终审。详见 docs/trusted-models.md。

## 2027-01-01 放心模型工具放权

- agent-worker 扩工具：文件读写改 + 终端执行（任务目录内跑测试），第二家放心厂商同样接工具循环；核心工具（密钥/生产机/对外发送/git push）不给，命令层拦截。详见 docs/trusted-models.md。

## 2027-01-01 联邦回执工单制

- 新增 `docs/federation-receipts.md`：跨团队工单字段、四段回执（收到/接单/进度/交回）、30 分钟无回执标未确认并追问升级、球权与面板显示。

## 2027-01-01 注册前调研 + 项目分色连线已施工

- 新增 `docs/hr-research.md` 与 `src/tools/rate_calc.py`：免费 API 注册前调研清单/记录模板/淘汰判定，按 RPM/TPM 算派发并发（示例数字：如 25 RPM 同厂商只派 2 路并行，非具体厂商限额）。
- `docs/project-lines.md` 规划已施工进 Space 版调度室面板（包内 src/panel/ 为 2D 分层+事件线实现，项目分色线为规格）：项目分色线、动作线型、图例分组、点项目聚焦、服务端 projectId 快照与 gm 动作事件。

## 2027-01-01 放心模型真干活 + 项目分色连线

- 新增 `docs/trusted-models.md`：放心厂商默认派执行切片、审查只占一路、禁止玩具派活、汇报三数、服务端执行覆盖门禁设计；新增机检工具 `src/tools/check_trusted_share.py`。
- 新增 `docs/project-lines.md`：3D 连线颜色=项目、线型/箭头/流动=动作、端点=角色、标签=卡号+动作词，含配色表、图例、多线防糊、通用项目示例与数据要求。
- START-HERE 同步本地最新：会话登记+真实事件、心跳字段名修正、放心模型与分享不藏私条文。

## 0.8.0 审查四缺口修复

- 审查司/巡检岗落技能部门、config 槽位（review_board/patrol）、gates.api_review 门禁、cron 30 分钟与巡检/审查证据字段说明，不再只在 lessons。
- 数据边界改通用占位二选一（strict 默认 / owner_relaxed 主人批准），config data.policy 选择，本地裁决可合并。
- dispatch_employee 说明不建卡/不登记心跳、密钥只走 env、无工具循环与正确调用顺序。
- space/spec/3D 旧口径清理：voxel 改 stepped_svg 默认（旧名兼容别名）、顾问常驻席位、WIP 统一 3–5/review≤2/Ready≥3。

## 2027-01-01 3D 建模实现文档

- 新增 `docs/3d-implementation.md`：3D 调度室设计说明（未含完整代码，包内 src/panel/ 当前为 2D 分层+事件线）——浅等距阶梯 SVG + HTML 名牌、人物工位状态动画、多线流动、名牌双行模型名散开避让、手机分层、验收清单；README 加链接。

## 2027-01-01 审查司/巡检岗/项目专区同步

- 门下省审查司：API 员工轮值专做内容审查，无 API 审查结果不交付硬门禁，闲置可见（见 `docs/lessons.md`）。
- 巡检岗：每 30 分钟巡检停滞待机并直接补派活，无异常不打扰，巡检席位首屏可见。
- 项目专区：每项目干什么活、进度、谁在干、下一步、阻塞单独区域一眼看，与会话/人物同源。
- 总经理管理岗定调：总管调度验收不埋头执行，亲自执行记理由，只派子代理不算用团队。
- 子代理顾问队列协调：子代理交问题包入队，总管统一持浏览器问外部网页顾问，结论回写标来源，队列可见不冒充。

## 2027-01-01 真实状态与定版经验同步

- 真实状态显示设计：子代理实例与会话分离独立人物，顾问外部 AI 常驻席位咨询自动登记，心跳只证在线不证工作中，看板只认事件不认自报、不演忙，多会话维度首屏（见 `docs/lessons.md`）。
- 模块化面板定版经验：一个网页一个入口、板块介绍加生成本板块密钥、用户管理唯一授权、板块不交叉、分级大卡删权限大表、协作板块权限与项目隔离、未读轮询 ACK、邀请链不放大、采纳投票、真浏览器逐项点。
- 远程服务不中断规矩：升级脱离旧服务进程组、备回滚、代码/服务定义/反代上游同步改指、容器反代上游不写回环、切换后逐项真验。

## 2027-01-01 落地版相对 0.7.0 基本盘的差异

- 通用化：本地绑定名全部换成主人/总管/联邦协作者示例，config.local 不入包，工单日志不入包。
- 可见性防复发：派活同轮建子卡（owner=实际执行者）+ move running + heartbeat 登记；交回同轮更新状态；汇报带成员表。
- 调度室首屏：在跑卡条、陈旧告警（backlog 有进度/running 超时无活动/review 超限/Ready 不足）、成员状态按心跳派生、move running 自动登记心跳、总经理包办 warning。
- 一键派活工具 `src/tools/dispatch_employee.py`：一条命令派 API 员工并自动留工单，密钥样式任务拒绝。
- 接手包 `START-HERE.md` + 自检 `src/tools/dispatch_check.py`：换 AI 先读接手包、跑自检抓陈旧卡/无心跳/包办。
- 3D 定版：浅等距阶梯剖面 + SVG + HTML 名牌，调研见 `docs/3d-design-research.md`。
- 资产仓库提议：统一台账管账号/API/连接器/服务器/工具，开工先查不重复注册（见 `docs/lessons.md`）。
- 顾问绑定：网页顾问自有免费账号在职，规划先咨询留证据，独立复核交叉验证。
- 许可证 MIT。
