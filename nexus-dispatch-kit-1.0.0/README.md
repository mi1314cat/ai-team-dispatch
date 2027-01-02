# AI 团队调度工程包（Nexus Dispatch Kit）

**当前版本：1.0.0**（见 `VERSION`；变更见 `CHANGELOG.md`）

把一个主 AI 变成「总经理」：复杂任务先建任务卡、拆给子代理与 API 模型员工
并行干活、独立验收、状态全程可见。换一个 AI 接手，照包读一遍就能继续，
不用靠聊天记录猜进度。本包的目标是**接收方 Muse 能照着自己做出来**：
核心闭环给真代码，托管版给规格与构建提示词，接口契约与验收清单齐全。

## 这是什么，解决什么问题

单 AI 干长任务的常见病：看不见在干什么、一个人包办规划执行验收、
状态靠自觉维护（卡停在待办实际已做完）、换 AI 就断片。
解法：**任务卡是唯一真相源，派活即落账**。组织分层（决策者 → 总经理 →
顾问/执行/验收/联邦/运营/HR 槽位），服务端硬门禁拦非法流转
（无验收标准进不了就绪、执行者不能验收自己、无证据进不了完成），
成员/任务/可信度三维状态分开记，心跳过期只降可信度标「未确认」，
界面只是真实数据的只读投影，不演忙。

## 怎么用（5 分钟）

前置：能读技能文件、能调工具的主 AI 环境；**Python 3.9+，全部脚本仅用
标准库，零第三方依赖**。先验 `python3 --version`。

```bash
# 0. 校验包完整性（在包根目录）
sha256sum -c MANIFEST.sha256
# 1. 跑面板真代码
python3 src/panel/server.py --port 8765   # 打开 http://127.0.0.1:8765/
# 2. 验收
python3 src/panel/test_panel.py
bash src/tools/run_checks.sh              # 期望末行 ALL CHECKS PASS (exit 0)
```

然后按 `INSTALL.md` 装技能与触发片段、填配置、接定时巡检。
接手干活先读 `START-HERE.md`；改任何模块前读 `CONTRACTS.md`；
理解设计取舍读 `DECISIONS.md` 与 `TEACHING.md`。

## 包结构

```text
nexus-dispatch-kit-1.0.0/
├── README.md / START-HERE.md      # 本文件 / 接手入口（一页看完能干活）
├── INSTALL.md                     # 接收方自建步骤（每步期望+常见坑）
├── CONTRACTS.md                   # 接口契约（模块职责/字段级定义/联邦交流专章）
├── DECISIONS.md / TEACHING.md     # 设计决定与代价 / 教学与出处
├── CHANGELOG.md / VERSION / LICENSE / MANIFEST.sha256
├── config/                        # 配置与策略示例（只占位，凭据只写引用）
├── src/
│   ├── panel/                     # 调度室面板真代码（server.py+index.html+测试）
│   ├── tools/                     # 派活/自检/巡检/联邦防双停等脚本+统一自检
│   ├── skill/SKILL.md             # 调度技能（触发+规则+名册分工）
│   ├── agents/AGENTS.snippet.md   # 常驻触发片段
│   ├── templates/                 # 任务卡/看板/名册等模板
│   └── examples/                  # 合成样例与机检脚本
└── docs/                          # 规格、联邦回执、3D、经验教训等专题
```

## 诚实边界（先说清，再使用）

- **核心闭环是真代码可跑**：`src/panel/` 实现层级办公室、任务状态机与
  服务端门禁、assign 落卡、审查、心跳/真实事件、巡检 push 消费、
  联邦五段回执；`src/tools/` 全部脚本可运行且带自检。
- **托管 Space 版不是逐行复刻**：平台托管版调度室约 80 个接口与 3D 纵深
  场景，本包以**规格 + 构建提示词**交付（`docs/implementation-details.md`、
  `docs/space-build-prompt.md`、`docs/3d-implementation.md`），接收方照规格
  在自己的平台重建；面板当前是 2D 分层 + 真实事件线。差距清单见
  `src/panel/README.md` 末节。
- **触发靠提示词判定，不是硬拦截**：技能 description + 常驻指令是提示词层，
  平台没有「复杂任务先建卡」的工具级拦截，可能漏触发；靠巡检对账与度量
  （触发机会/自动建卡率/未建卡派工率）发现，做不到 100% 硬保证。
- **本地看板降级模式没有服务端门禁**：无调度室时用
  `src/templates/task-board.md`，非法流转只能靠规则与自检事后发现。
- 顾问席位未绑定就是未绑定，不假装在职；界面只投影账本，账外干活看不见。

## 许可证

MIT，见 `LICENSE`。借鉴来源与许可证核查见 `TEACHING.md` 与
`docs/3d-design-research.md`。

## 文档地图

必读顺序见 `TEACHING.md`「统一阅读顺序」。专题：规格 `docs/spec.md`；
联邦 `docs/federation-receipts.md`、`docs/friend-muse.md`、
`docs/dual-team-protocol.md`（DCCP 信封附录）；放心模型
`docs/trusted-models.md`；教训 `docs/lessons.md`；托管版
`docs/implementation-details.md`、`docs/space-build-prompt.md`、
`docs/space-import.md`；视觉 `docs/3d-visualization.md`、
`docs/3d-implementation.md`、`docs/3d-design-research.md`、
`docs/project-lines.md`、`docs/compact-panel.md`；运营
`docs/hr-research.md`、`docs/external-api.md`、`docs/governance.md`、
`docs/memory-rules.md`、`docs/memory-linkage.md`；分享前
`docs/desensitization-checklist.md`。
