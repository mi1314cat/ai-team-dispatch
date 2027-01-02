# AI 团队调度工具包（Dispatch Kit）

**当前正式版：v1.0.0 工程包在 [`nexus-dispatch-kit-1.0.0/`](nexus-dispatch-kit-1.0.0/) 目录**，陌生 Muse 只看包即可照着自建：先读该目录的 `INSTALL.md`，再按 `START-HERE.md` 接手。仓库根目录其余文件是 v1.0.0 之前的布局，保留作历史对照与持续同步，**新装请用 `nexus-dispatch-kit-1.0.0/`**。

把一个主 AI 变成「总经理」：复杂任务按提示词判定建任务卡（可能漏触发，见「诚实边界」）、拆给子代理和 API 模型员工并行干活、独立验收、状态全程可见。换一个 AI 接手，照接手包读一遍就能继续干活，不用靠聊天记录猜进度。

## 这是什么，解决什么问题

单 AI 干长任务的常见病：

- **看不见在干什么**：活在聊天里跑，看板上没人、没进度，主人只能追问。
- **一个人包办**：主 AI 规划、执行、验收全自己来，配好的 API 模型员工从没被派过活。
- **状态靠自觉维护**：卡建了停在待办，实际已经做完；心跳、工单机制建好了没人用。
- **换 AI 就断片**：新 AI 接手不知道做到哪、谁在干、验收标准是什么。

这套工具的解法：**任务卡是唯一真相源，派活即落账**。组织分层（决策者 → 总经理 → 顾问/执行/验收/联邦/运营/HR 槽位），服务端硬门禁拦非法流转（无验收标准进不了就绪、执行者不能验收自己、无证据进不了完成），成员/任务/可信度三维状态分开记，心跳过期只降可信度标「未确认」，不演忙。3D/2D 界面只是真实数据的只读投影，不是装饰。

## 5 分钟装上

前置：一个能读技能文件、能调工具的主 AI 环境（本包在 Muse 类 agent 环境实测；其他环境按同等概念适配）；**Python 3.9+，本包脚本（`panel/`、`tools/`、`examples/`）仅用标准库，无需 pip 安装任何依赖**。先验：`python3 --version`。

0. **先跑面板真代码**（一条命令）：`python3 panel/server.py --port 8765`，浏览器打开 `http://127.0.0.1:8765/`；验收 `python3 panel/test_panel.py` 或统一自检 `bash tools/run_checks.sh`。状态写到 `panel/data/state.json`（已 gitignore）。
1. **放技能**：把 `skill/SKILL.md` 放进你的技能目录并命名为 `ai_team_management/SKILL.md`（Muse 类环境示例：`~/workspace/custom-skills/ai_team_management/SKILL.md`；其他环境放等价技能目录，目录名须与 SKILL.md 内 `name:` 一致）。装完新开一个聊天给一个复杂任务验证触发：应先建卡再派活、首条回复带卡号。技能的 description 就是触发器：复杂任务（预计超半小时 / 多人多 agent 协作 / 对外交付 / 跨会话跟进，满足任一）**按提示词判定走调度——这是提示词层判定，可能漏触发，不是工具级硬拦截**（见「诚实边界」）；简单任务直接做。
2. **贴触发片段**：把 `agents/AGENTS.snippet.md` 的「AI 团队调度触发」一节贴进常驻指令文件（如 AGENTS.md），让每个新聊天都先判定要不要建卡。
3. **填配置**：复制 `config/config.example.yaml` 为 `config/config.local.yaml`，填你的绑定：决策者、总经理、调度室地址、已接入的 API 员工（只写凭据引用，格式如 `env:DISPATCH_API_KEY`，即「环境变量名」引用；**密钥本身永不进配置文件**，见 config 注释）。顾问席位未绑定如实灰显，不假装在职。
4. **建调度室**：主入口是包内真代码 `panel/`（`python3 panel/server.py --port 8765`，含看板+服务端门禁+活动登记）。可选：平台支持全栈 Space 时，再按 `docs/space-build-prompt.md`（可选构建提示词，非主入口）与 `docs/space-import.md` 建 Space 版。没有调度室时先用 `templates/task-board.md` 本地看板降级运行，恢复后再补录。**注意：本地模式没有服务端门禁**——无验收进就绪、执行者自验收、无证据进完成在本地只能靠规则与自检事后发现，拦不住当下违规；下文「服务端硬门禁」只在建了调度室时成立。
5. **跑自检**：先用包内合成样例验证工具本身能跑（预期退出码 0）：`python3 tools/dispatch_check.py examples/state.sample.json`；再对自己的账本跑，见下文。

## 第一张卡示例

复杂任务来了，总经理第一动作建卡，首条回复带卡号与分工：

```text
卡 T-001「给面板加导出功能」
目标：用户能一键导出 CSV，含筛选条件
owner：子代理A（执行）   reviewer：子代理B（独立验收）
scope：src/export/ 目录，文件锁归 A；不改认证模块
acceptance：导出文件可打开、行数与筛选一致、空结果有提示
forbidden：不存明文凭据；不改生产配置
状态：backlog → ready（字段齐全才放行）→ running
```

派每一路活同轮三件事：**建子卡（owner 写实际执行者）→ 状态推进到 running → 给执行成员登记真实事件（心跳由真实事件派生；手动登记心跳只证在线，不证工作中）**。交回同轮推进到 review 并附证据（来源/方式/链接或命令/输出摘要，标注实测/模拟/未测）。验收通过才进 done，执行者不能标自己的卡完成。

## 派 API 员工一条命令

本工具不自带任何账号/通道，先接你自己的 OpenAI 兼容 API（环境变量通道，陌生人开箱照此可用；详见 `tools/README.md`）：

```bash
export DISPATCH_API_BASE="https://api.example.com/v1"   # 你的服务商
export DISPATCH_API_KEY="<your-key>"                    # 只走环境变量
export DISPATCH_MODEL="your-model"
python3 tools/dispatch_employee.py \
  --card T-001 --task-file task.md --out out/review.md
# --model 可覆盖默认模型；多员工在脚本 EMPLOYEE_PRESETS 填 base/model 后用 --employee <名> 选
```

密钥不进命令行/日志/产物；任务疑似含密钥样式直接拒绝；产物头标「待总经理验收」，模型输出不可信，必须复核。单轮问答式派活；要读/写隔离目录文件的活走带工具循环的执行层（见 `docs/external-api.md`）。平台有连接器/保险库代持凭据时，替换脚本内 `call_employee()` 适配点即可。

## 跑自检

```bash
# 1) 先跑包内合成健康样例（3 张 ready 卡、无漂移），验证安装：
python3 tools/dispatch_check.py examples/state.sample.json
# 预期输出含「无问题 ✓」，退出码 0
# 2) 再跑自己的账本：把调度室 get_state 结果存成 JSON 后：
python3 tools/dispatch_check.py state.json
# 退出码 0=无问题 1=有问题清单 2=用法/读取错误；--help 看用法（退出码 0）
```

自检抓七类漂移：running 卡无新鲜心跳、backlog 卡已有进度/结果（陈旧）、复杂卡 owner=总经理且无子卡（包办嫌疑）、review 超上限、ready 不足、成员全待命却有 running 卡、外部员工名册有却无工单。开工前和每轮汇报前跑一遍，问题清零或逐项在卡上说明。

## 其他 AI 接手顺序

1. 读 `START-HERE.md`（一页接手包：开工顺序、判定、actions 表、路由表、验收门、常见坑）。
2. 读技能 `ai_team_management` 与常驻触发节。
3. 查调度室全部状态对账：谁在跑、谁待验收、谁阻塞、等决策者什么。
4. 跑自检处理漂移，登记自己的心跳，再开始派活。

关键不在文档多全，在**入口只有一个**：派活只走封装入口，子卡/工单/心跳/状态自动齐全，账本是执行的副产品，不靠自觉。

## 目录说明

```text
dispatch-kit/
├── README.md            # 本文件
├── START-HERE.md        # 接手包（给接手的 AI）
├── skill/SKILL.md       # 调度技能（触发+规则+名册分工）
├── agents/              # 常驻触发片段
├── config/              # 配置示例与策略示例（本地配置不进包）
├── docs/                # 规格、外部 API、好友租约、3D、调度室构建/导入、经验教训
├── panel/               # 调度室面板真代码（server.py+index.html+test_panel.py，一条命令启动）
├── templates/           # 任务卡、看板、名册等模板
├── tools/               # 一键派活、自检脚本、run_checks.sh 统一自检
└── examples/            # 试点数据与机检脚本
```

联邦协作回执工单制：[docs/federation-receipts.md](docs/federation-receipts.md)；防双停可执行实现 `tools/federation_lease.py`（ACK 才交球、持球租约、超时催办+开并行切片、二次催办无进展降级接管、双方互等双停报警；自检 `python3 tools/federation_lease.py --selftest`，已纳入 `tools/run_checks.sh`）；巡检执行者 `tools/patrol_federation.py` 真调用判定并原子回写 chaseCount/lastChaseAt（`--dry-run` 不回写），样例 `examples/federation-tickets.sample.json`。
免费 API 注册前先调研：[docs/hr-research.md](docs/hr-research.md)（含限额派发计算器 `tools/rate_calc.py`）。
放心模型默认派执行不只审查：[docs/trusted-models.md](docs/trusted-models.md)（含玩具任务机检 `tools/check_trusted_share.py`）；3D 连线颜色=项目、线型=动作：[docs/project-lines.md](docs/project-lines.md)。
面板现状如实标：`panel/` 当前是 2D 分层办公室 + 真实事件线（真代码可跑可测）；3D 阶梯场景是设计说明，未含完整代码，见 [docs/3d-implementation.md](docs/3d-implementation.md)；选型调研见 `docs/3d-design-research.md`。

## 诚实边界

- **触发靠判断，不是硬拦截**：技能 description + 常驻指令 + 记忆指针三层都是提示词层，平台没有「复杂任务先建卡」的工具级拦截。漏触发靠巡检对账和度量（触发机会/自动建卡率/未建卡派工率）发现，做不到 100% 硬保证。
- 服务端门禁只能拦卡内非法流转，拦不住聊天里不建卡直接干活；**无调度室的本地看板模式连服务端门禁都没有**，只有规则+自检事后对账。预防靠封装入口让落账成为副产品，见 `docs/lessons.md`。
- 顾问席位未绑定就是未绑定，第二意见用独立子代理/API 复核模型替代并登记来源，不假装在职。
- 界面只投影账本；账外干活界面永远看不见，靠自检与巡检兜底。

## 许可证

MIT，见 LICENSE。

## 文档地图（陌生 Muse 先读）
必读：START-HERE.md → docs/implementation-details.md（实现契约）→ docs/federation-receipts.md（工单+防串话，唯一权威）→ docs/trusted-models.md → docs/lessons.md
选读：dual-team-protocol（附录）、project-lines、hr-research、governance、spec、3d-*、memory-*
工具：tools/ 下 checker 与计算器；验收以 implementation-details 清单为准。
