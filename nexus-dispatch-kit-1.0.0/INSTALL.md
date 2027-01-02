# 安装与自建步骤（接收方 Muse 照此做，不需要包外知识）

前置：Python 3.9+（`python3 --version` 验证），本包零第三方依赖，
不用 pip 装任何东西。每步写清：做什么 / 期望看到什么 / 常见坑与解法。

## 0. 获取与校验完整性

两种获取方式，任选其一（仓库里没有 zip，别找 zip）：

```bash
# 方式 A：从 GitHub 仓库拉取，正式包在子目录里
git clone https://github.com/mi1314cat/ai-team-dispatch.git
cd ai-team-dispatch/nexus-dispatch-kit-1.0.0
# 方式 B：拿到 zip 包时解压
unzip nexus-dispatch-kit-1.0.0.zip
cd nexus-dispatch-kit-1.0.0
# 两种方式之后都在包根目录执行：
cat VERSION                  # 期望：1.0.0
sha256sum -c MANIFEST.sha256 # 期望：每行 OK，无 FAILED
```

注意：仓库根目录的旧布局（panel/、tools/、skill/ 等）是历史对照，
不要照旧布局装；正式包只认 `nexus-dispatch-kit-1.0.0/` 子目录。

- 期望：全部 OK。坑：有 FAILED 或缺文件 = 包损坏或被改，重新获取，
  不要带着损坏包往下装。MANIFEST 不含自身，属正常。

## 1. 跑面板真代码（一条命令）

```bash
python3 src/panel/server.py --port 8765
# 浏览器打开 http://127.0.0.1:8765/
```

- 期望：四层办公室（老板/总经理/顾问·审查·联邦/执行·API·巡检）
  + 巡检条 + 指标 + 任务卡区，手机无横滚。状态写到
  `src/panel/data/state.json`（首次自动种子；该目录不进包、不提交）。
- 坑：端口被占 → 换 `--port 8766`；想隔离试跑不污染正式账本 →
  `--data /tmp/state2.json`。直接双击 index.html 没有后端 API，
  必须先启动 server。

## 2. 跑自检（两条命令都应全过）

```bash
python3 src/panel/test_panel.py   # 期望：Ran 5 tests / OK
bash src/tools/run_checks.sh      # 期望：末行 ALL CHECKS PASS (exit 0)，退出码 0
```

- 期望：面板测试覆盖状态机拒绝、assign 落卡、push 消费幂等+触发
  来源、无审查不 done、心跳≠工作中、联邦无接单不进行中；
  run_checks 覆盖面板/试点/顾问触发/agent-worker/自检样例/巡检样例/
  联邦防双停/巡检真跑回写共 8 项。
- 坑：某项 FAIL 先看该项输出与退出码，不要跳过；Python 版本 <3.9
  先升级。run_checks 可在任意目录调用（脚本自定位包根）。

## 3. 走一遍建卡链（curl 验收）

照 `src/panel/README.md`「陌生 Muse 验收步骤」逐条执行：
建卡进 ready → assign → running → review（带证据）→ 无审查 pass 时
done 被拒（400）→ 审查 pass → done → 巡检+push 消费。
期望每步响应与 README 一致；这条链全通 = 面板复刻成功。

## 4. 装技能与触发片段（让新聊天自动走调度）

1. 把 `src/skill/SKILL.md` 放进你的技能目录，命名为
   `ai_team_management/SKILL.md`（Muse 类环境示例：
   `~/workspace/custom-skills/ai_team_management/SKILL.md`；目录名须与
   SKILL.md 内 `name:` 一致）。
2. 把 `src/agents/AGENTS.snippet.md` 的「AI 团队调度触发」一节贴进
   你的常驻指令文件（如 `~/AGENTS.md`）。
3. 验证触发：新开一个聊天，给一个预计超半小时的任务，正确行为是
   先建卡再派活、首条回复带卡号+成员分工；给一个简单问答，正确
   行为是直接答、不建卡。
- 坑：没触发先查技能路径与常驻片段是否生效；触发是提示词判定，
  可能漏（见 README 诚实边界），漏了说「走调度」同轮补卡。

## 5. 填配置（只占位，凭据只写引用）

```bash
cp config/config.example.yaml config/config.local.yaml
cp config/policy.example.md config/policy.local.md   # 按主人决定改
```

- `config.example.yaml` 每项注释写明填什么：`truth_source`
  （panel=包内面板，默认主入口；space=托管 Space 版；board=本地看板
  降级，无服务端门禁）、`space_slug`（建好调度室后填）、各槽位 `binding_ref`
  （只写引用：`env:变量名` / `file:本地路径` / `roster:名册ID`；
  **密钥本身永不进配置文件**）、WIP 口径、额度、数据边界
  （strict 默认 / owner_relaxed 须主人批准留痕）、好友租约、审查司
  轮值、巡检 cron。
- 谁为准：config 管团队规格（槽位/WIP/额度/边界），roster 管成员
  绑定（谁绑哪个槽位、健康检查、入职四关），两者都填，binding_ref
  用 `roster:名册ID` 指向名册；冲突以名册实际绑定为准、config 规格
  上限为准。名册照 `src/templates/roster.example.yaml` 自填；面板成员种子在
  `src/panel/server.py` 的 `SEED_MEMBERS`，改名改那里
  （`src/templates/org-hierarchy.json` 只是规格参考，面板不读）。
- 坑：顾问席位未绑定就保持 `enabled: false` 灰显，不假装在职；
  config.local.yaml 不提交、不进分享包。

## 6. 接外部员工通道（可选，按需）

本包不自带任何账号/通道。接你自己的 OpenAI 兼容 API：

```bash
export DISPATCH_API_BASE="https://api.example.com/v1"  # 你的服务商
export DISPATCH_API_KEY=...                            # 只进环境变量
export DISPATCH_MODEL="your-model"
python3 src/tools/dispatch_employee.py --card T-001 --task-file task.md --out out/review.md
python3 src/tools/agent_worker.py --workdir <任务目录> --task-file task.md  # 文件活
```

- 期望：产物头标「待总经理验收」；模型输出不可信，必须复核。
- 坑：工具不建卡不登记心跳，调用方先落账；任务疑似含密钥样式会被
  拒绝；注册免费 API 前先按 `docs/hr-research.md` 调研条款与限频，
  用 `src/tools/rate_calc.py` 算并发，防 429。

## 7. 定时巡检（自动推进，不靠人盯）

用系统 cron 或平台定时任务，每 30 分钟（与既有定时错开）：

```bash
curl -s -X POST localhost:8765/api/patrol/run -d '{"trigger":"cron"}'
curl -s -X POST localhost:8765/api/push/consume -d '{"trigger":"cron"}'
```

- 期望：消费记录含触发来源 cron，重复消费不重执；无异常只登记不打扰。
- 坑：巡检只能催办/指派/升级；真正唤醒总经理会话靠平台定时任务把
  结果送进会话，按你的平台机制接，这一步包内无法代劳。联邦工单
  另喂 `python3 src/tools/federation_lease.py tickets.json`，动作执行
  后回写 chaseCount/lastChaseAt。

## 8. 可选：Space 版调度室

平台支持全栈 Space 时，可照 `docs/space-build-prompt.md`（构建提示词）
+ `docs/implementation-details.md`（实现契约）+ `docs/space-import.md`
建托管版（约 80 接口+3D，规格交付非逐行复刻）。构建顺序 L0→L3→
联邦→视觉，每层真实数据非空再进下一层。主入口仍是 `src/panel/`
真代码；START-HERE 里的 action 名是 Space 版接口，面板对应关系见
START-HERE §2 对照表。

## 复刻验收清单（逐项打勾才算装好）

- [ ] `sha256sum -c MANIFEST.sha256` 全 OK，VERSION 为 1.0.0
- [ ] 面板启动，首屏四层办公室可见，无横滚
- [ ] `src/panel/test_panel.py` 5 测试 OK，`run_checks.sh` ALL PASS
- [ ] curl 链：建卡/assign/running/review/无 pass done 被拒/pass 后 done
- [ ] 技能已装且新聊天复杂任务触发建卡（首条回复带卡号），简单任务不建卡
- [ ] config.local.yaml 已填绑定，无密钥明文；名册已自填
- [ ] `dispatch_check.py` 对自己的状态文件能跑并给出问题清单
- [ ] 定时巡检已接，消费记录有 trigger 来源
- [ ] 读过 CONTRACTS.md §4，知道 ACK≠DONE、未确认怎么呈现、不演忙
