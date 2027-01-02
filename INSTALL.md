# 拎包入住（陌生 Muse 照此顺序做，不需要包外知识）

前置：Python 3.9+（`python3 --version` 验证），本包零第三方依赖，不用 pip 装任何东西。

## 1. 启动面板真代码（一条命令）

```bash
python3 panel/server.py --port 8765
```

浏览器打开 `http://127.0.0.1:8765/`，应看到四层办公室+任务卡区。
状态写到 `panel/data/state.json`（首次自动种子，已 gitignore，不提交真实账本）。
隔离试跑（不污染正式账本）：`python3 panel/server.py --port 8766 --data /tmp/state2.json`

## 2. 验收（两条命令都应全过）

```bash
python3 panel/test_panel.py     # 期望 Ran 5 tests / OK
bash tools/run_checks.sh        # 期望末行 ALL CHECKS PASS
```

再按 `panel/README.md`「陌生 Muse 验收步骤」逐条 curl：建卡→assign→running→
review→无审查 pass 时 done 被拒（400）→审查 pass→done→巡检+push 消费。
这条链全通 = 面板复刻成功。

## 3. 装技能与触发片段（让新聊天自动走调度）

1. 把 `skill/SKILL.md` 放进你的技能目录，路径命名为
   `ai_team_management/SKILL.md`（Muse 类环境示例：
   `~/workspace/custom-skills/ai_team_management/SKILL.md`；目录名须与
   SKILL.md 内 `name:` 一致）。
2. 把 `agents/AGENTS.snippet.md` 的「AI 团队调度触发」一节贴进你的常驻
   指令文件（如 `~/AGENTS.md`）。
3. 验证触发：新开一个聊天，给一个预计超半小时的任务，正确行为是
   先建卡再派活、首条回复带卡号+成员分工。没触发就检查技能路径与
   常驻片段是否生效（触发是提示词判定，可能漏，见 README 诚实边界）。

## 4. 填本地绑定

```bash
cp config/config.example.yaml config/config.local.yaml
```

在 `config/config.local.yaml` 填决策者/总经理/调度室标识/已接入 API 员工，
只写凭据引用（如 `env:DISPATCH_API_KEY`），密钥本身永不进配置文件。
名册照 `templates/roster.example.yaml` 自填。
注意：`templates/org-hierarchy.json` 只是层级规格参考，面板不读它；
面板成员种子在 `panel/server.py` 的 `SEED_MEMBERS`，要改名改那里。

## 5. 工具（tools/，每个都有 --help 或自检）

- `dispatch_employee.py`：一条命令派 API 员工（先接自己的 OpenAI 兼容
  通道，env 三件套见 `tools/README.md`；不建卡不登记心跳，调用方先落账）
- `agent_worker.py`：外部模型文件/终端工具循环（`--selftest` 无 env 可跑）
- `dispatch_check.py <state.json>`：账本自检（面板状态文件可直接喂）
- `patrol_push.py <cards或状态.json>`：巡检推进，输出 wake/assign/
  escalate/gate_red 动作；退出码 0=无动作 2=有动作/用法错误；
  样例 `examples/patrol-cards.sample.json`
- `federation_lease.py <tickets.json>`：联邦防双停巡检（ACK 才交球、
  持球租约、超时催办+开并行切片、二次催办无进展降级接管、双停报警；
  退出码 0=无动作 2=有动作，规则见 `docs/federation-receipts.md`；
  自检 `python3 tools/federation_lease.py --selftest`）
- `patrol_federation.py <tickets.json>`：巡检真跑防双停，真调用
  federation_lease 并原子回写 chaseCount/lastChaseAt（`--dry-run`
  只看动作不回写；退出码 0=正常 2=输入错；巡检 cron 每轮跑它，
  样例 `examples/federation-tickets.sample.json`）
- `check_trusted_share.py` / `stale_check.py` / `intake_check.py` /
  `advisor_trigger.py` / `rate_calc.py`：占比机检/陈旧检查/入口判定/
  顾问触发判定/限额算并发
- `run_checks.sh`：统一自检入口

## 6. 定时巡检（自动推进，不靠人盯）

面板模式用系统 cron 或你的平台定时任务，每 30 分钟跑：

```bash
curl -s -X POST localhost:8765/api/patrol/run -d '{"trigger":"cron"}'
curl -s -X POST localhost:8765/api/push/consume -d '{"trigger":"cron"}'
```

消费记录含触发来源（cron/manual），重复消费不重执。注意：巡检只能
催办/指派/升级，真正唤醒总经理干活靠你的平台定时任务把结果送进
总经理会话——这一步包内无法代劳，按你的平台机制接。

## 7. 构建顺序与可选 Space 版

按 `START-HERE.md` 构建顺序 L0→L3→联邦→视觉，每层真实数据非空再进下一层。
可选：平台支持全栈 Space 时，可再照 `docs/space-build-prompt.md` 建
Space 版调度室；那是可选构建提示词，不是主入口。主入口是 `panel/` 真代码。
START-HERE 里的 action 名（create_task/move_task 等）是 Space 版接口，
面板模式对应关系见 START-HERE §2 对照表。

## 复刻验收清单（逐项打勾才算装好）

- [ ] 面板启动，首屏四层办公室可见，无横滚
- [ ] `panel/test_panel.py` 5 测试 OK，`run_checks.sh` ALL PASS
- [ ] curl 链：建卡/assign/running/review/无 pass done 被拒/pass 后 done
- [ ] 技能已装且新聊天复杂任务能触发建卡（首条回复带卡号）
- [ ] config.local.yaml 已填绑定，无密钥明文
- [ ] dispatch_check 对自己的状态文件能跑并给出问题清单
- [ ] 定时巡检已接（cron 或平台定时），消费记录有 trigger 来源
