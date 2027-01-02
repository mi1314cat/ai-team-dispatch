# 教学文档：为什么这样设计、怎么验收、独创与借鉴

## 统一阅读顺序（先懂什么再懂什么）

1. `README.md` —— 这是什么、诚实边界（先知道哪档是真代码哪档是规格）。
2. `START-HERE.md` —— 接手一页：开工顺序、建卡判定、派活三件事、汇报格式。
3. `DECISIONS.md` —— 12 条关键决定与代价（为什么这样设计的主线）。
4. `CONTRACTS.md` —— 模块契约表、字段级定义、Muse 间交流专章。
5. `INSTALL.md` —— 照着装一遍，边装边验。
6. `src/skill/SKILL.md` —— 调度规则本体（触发/门禁/WIP/验收/名册分工）。
7. `docs/spec.md` —— 规格 v1.2（状态机、字段、三维状态定版 §11）。
8. `docs/federation-receipts.md` + `docs/friend-muse.md` —— 跨团队工单与好友租约。
9. `docs/trusted-models.md` + `docs/lessons.md` —— 放心模型分工与失效模式教训。
10. 按需选读：`docs/implementation-details.md`（托管版实现契约）、
    `docs/space-build-prompt.md`/`space-import.md`（Space 版构建）、
    `docs/3d-*.md`+`project-lines.md`+`compact-panel.md`（视觉）、
    `docs/hr-research.md`（免费 API 注册前调研）、`docs/external-api.md`、
    `docs/governance.md`、`docs/memory-rules.md`+`memory-linkage.md`、
    `docs/dual-team-protocol.md`（DCCP 信封附录）、
    `docs/desensitization-checklist.md`（分享前脱敏清单）。

## 为什么这样设计（核心思想三句）

1. **账本即执行副产品**：状态漂移的根源是「干活」和「记账」是两件事。
   派活入口把建子卡、推进状态、登记事件做成同轮动作，记账不再靠自觉。
2. **执法在服务端，教学在提示词，度量在自检**：三层缺一层都会被
   「赶时间」绕过；触发靠提示词判定就如实标注可能漏，用巡检和度量补。
3. **界面只投影真实账本**：心跳只证在线、工作中认事件、超时降可信度、
   扣留/未确认/阻塞如实呈现。宁可显示「不知道」，不许动画演忙——
   主人据界面做的判断不能建立在表演上。

失效模式与预防机制的完整对照见 `docs/lessons.md`；每条决定的理由与
代价见 `DECISIONS.md`，这里不重复。

## 每模块怎么验收

| 模块 | 验收方法 | 通过标准 |
|---|---|---|
| 面板 `src/panel/` | `python3 src/panel/test_panel.py` + README curl 链 | 5 测试 OK；无审查 pass 时 done 被拒 400，pass 后 done |
| 统一自检 | `bash src/tools/run_checks.sh` | 末行 ALL CHECKS PASS |
| dispatch_check | 喂 `src/examples/state.sample.json` | 输出「无问题」、退出码 0；喂漂移账本退出码 1 并列问题 |
| patrol_push | 喂 `src/examples/patrol-cards.sample.json --now …` | 输出 wake/assign/escalate/gate_red 动作，退出码 2 |
| federation_lease | `--selftest` | 6 场景全过（催办/并行切片/降级接管/双停报警） |
| agent_worker | `--selftest`（无 env） | 路径牢笼拦截越界读写 |
| advisor_trigger | `--self-test` | 触发判定用例全过 |
| check_pilot | `src/examples/check_pilot.py --self-test` | 机检通过 |
| dispatch_employee（无自检） | 无 env 运行 | 明确报缺 env 并退出非 0，不静默成功；有 env 时产物头标「待总经理验收」 |
| check_trusted_share（无自检） | 喂合成 dispatch-log.jsonl | 输出放心员工占比与玩具任务占比，名单可由参数/env 指定 |
| stale_check（无自检） | 喂合成 state.json | 有疑似卡退出码 2、无退出码 0、输入非法退出码 1 |
| intake_check（无自检） | 传含「架构/机制」的描述 | 输出 JSON consult/card 为 true 并列 hits |
| rate_calc（无自检） | `--rpm 25 --tpm 250000 --avg-tokens 8000 --avg-seconds 60` | 输出推荐并发（示例口径 2 路）与计算过程 |
| tool_loop 样例 | 读 `src/examples/tool_loop.py` 对照 agent_worker | 理解工具循环最小形态即可，不作交付验收 |
| 技能触发 | 新聊天给复杂任务/简单问答各一 | 复杂先建卡带卡号，简单直接答不建卡 |
| 联邦交流 | CONTRACTS.md §4.6 清单逐项演练/机检 | 冒名拒收、received 不交球、held 不入收件箱等全过 |
| 托管 Space 版（规格档） | `docs/implementation-details.md` §6 清单 + spec §11.7 A–F | 标注适用档位：panel 档只验核心闭环子集，完整档验全集 |

注意适用档位：implementation-details §6 的 28 条针对完整实现
（含 projects/consults/groups 等面板没有的功能），拿它验 panel 档
必挂——先按 README 诚实边界定档，再选验收子集。

## 哪些是独创，哪些借鉴了谁

### 独创（本包作者在实测迭代中形成）

- 任务卡唯一真相源 + 派活同轮三件事（建子卡/推进 running/登记事件）
  的落账纪律与可见性铁律（owner 写实际执行者、汇报带成员表）。
- 联邦五段回执 + 球权防双停（ACK 才交球、持球租约、超时开并行切片、
  二次催办降级接管 provisional、双停报警）及其可执行巡检实现。
- 放心模型派执行切片 + 禁止玩具派活 + 汇报三数 + 组长监工打分分档。
- 心跳只证在线/工作中认事件/超时只降可信度的三维状态呈现纪律，
  与「界面只读投影不演忙」的验收口径。
- 好友 Muse 租约式临时授权（任务级权限包络、干完离场回收、T3 永不给）。
- 分享复现标准：陌生 Muse 只看包能复刻，卡住处即包的缺口。

### 借鉴（只借方法，逐个核许可证）

- **dispatch-share 0.7.0 骨架**：团队调度整包架构的起点（组织槽位、
  任务卡、3D 可视化规格 `docs/3d-visualization.md` 的依据），在此
  基础上本地化演进为本包。
- **Paperclip（MIT）**：组织图方法——董事会、CEO 拆目标给部门负责人
  再到员工、每人一个上级、角色说明书常驻、预算与审批门。
- **CrewAI（MIT）hierarchical**：manager 动态派活并验收、不满意重派。
- **MetaGPT（MIT）**：SOP 角色流水线与结构化交接物。
  （以上三条出处见 `src/skill/SKILL.md`「借鉴依据（只借方法）」。）
- **mattpocock/skills（MIT，© Matt Pocock）**：to-tickets 与
  writing-for-agents 两节审核后摘录改编，落点改为任务卡；出处标注
  在 SKILL.md 对应节。仓库：https://github.com/mattpocock/skills
- **3D/办公室可视化候选**：KbWen/agent-virtual-office（MIT，SVG 办公室
  可行性、状态过期、「环境动画≠工作证据」）、a16z-infra/ai-town
  （代码 MIT、素材第三方授权，架构分离教训）、SecretRecipe/ai-office
  （MIT，综述记载）、Three.js/PixiJS（MIT，路线对比）。逐项核查方式
  与结论见 `docs/3d-design-research.md` §9。
- **状态机制社区讨论**：Muse Forum 等 Muse 社区公开讨论的方法帖
  （见 `docs/spec.md` §11.8），只借方法。
- 通用工程常识（状态机、租约/fencing token、幂等键、HMAC 签名、
  证据分级）为业界通行做法，不主张独创。

借鉴原则：只借方法与交互范式，不复制未授权代码/模型/贴图/素材；
许可证口径不一致或含付费/非商用素材的只看方法；未核实不宣称可商用。
