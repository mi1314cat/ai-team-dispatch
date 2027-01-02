# tools — 一键派活与调度自检

## dispatch_employee.py（外部员工一键派活）

一条命令把小任务派给 OpenAI 兼容 API 员工，产物落文件、工单记 jsonl，
总管验收后才算 done。

⚠️ 边界（正确用法）：本工具**不建卡、不推进状态、不登记心跳/事件**，只调用 API 并写本地工单日志。调用方必须先在调度室建子卡（owner=该员工）→ move running → 登记心跳，再跑本工具；交回后同轮 move review 并把工单号/产物写 gates.api_review 或 evidence。跳过建卡直接跑=账外干活，面板看不见。密钥只走环境变量 DISPATCH_API_KEY（或平台保险库代持替换 call_employee），禁止写进命令行参数、代码、任务文本。**无工具循环**：模型不能读文件/写文件/执行命令，任务须自包含文本；需读写隔离目录用带工具循环的执行层（docs/external-api.md）。适合：审查、第二意见、总结、草稿。不适合：改代码库、连服务器、多步操作。

⚠️ 本工具不自带任何账号/通道。先接你自己的：

```bash
export DISPATCH_API_BASE="https://api.example.com/v1"   # 你的服务商
export DISPATCH_API_KEY="..."                            # 只走环境变量
export DISPATCH_MODEL="your-model"
python3 src/tools/dispatch_employee.py \
  --card T-001 --task-file task.md --out out.md
# 或 --task "审查这段代码：..."；--model 覆盖默认模型
```

多员工：在脚本 `EMPLOYEE_PRESETS` 填各员工 base/model 后用
`--employee <名>` 选（key 仍只走环境变量，禁止写进代码）。
平台有连接器/保险库代持凭据时，替换脚本内 `call_employee()` 适配点。

- 参数：`--task` 文本或 `--task-file` 文件（二选一）、`--out` 产物、
  `--card` 卡号、`--max-tokens` 默认 8192（防推理吃空）、
  `--log` 默认同目录 `dispatch-log.jsonl`。
- 退出码：0 成功、1 API/空产物失败（已记日志）、2 未配置通道/用法错误/
  任务疑似含密钥被拒。
- 密钥不进命令行/日志/产物；任务含密钥样式直接拒绝。
- 日志每行一工单：时间/员工/模型/卡号/产物/用量（无数据写「不明」）/
  成败/耗时，不记任务原文（只记字数+sha256 前 12 位）。
- 产物文件头带工单元信息并标「待总管验收」；模型输出不可信，复核后使用。
- 本工具只做单轮问答式派活（审查/总结/草稿/第二意见）；需要读/写
  隔离目录文件的活，用带工具循环的执行层（见 docs/external-api.md）。

## dispatch_check.py（调度自检）

```bash
python3 src/tools/dispatch_check.py <state.json> [--stale-minutes 30]
```

输入调度室 `get_state` 导出的 JSON，检查：running 无新鲜心跳、
backlog 已有进度/结论（陈旧）、复杂卡 owner=总管且无子卡、review>2、
ready<3、成员全待命却有 running、工单为空但名册有外部员工。
退出码 0 无问题 / 1 有问题 / 2 用法错误。开工前与轮末各跑一次。

## agent_worker.py（外部模型工具循环执行）

带文件/终端工具循环的执行层：模型只能在任务目录牢笼内 list/read/write/edit/run_command，DENY 正则拦 ssh/sudo/git push/密钥路径，命令 120s 超时。通用 OpenAI 兼容 env 通道，不自带账号/厂商/模型：

```bash
export DISPATCH_API_BASE="https://api.example.com/v1"
export DISPATCH_API_KEY=...   # 只走环境变量
export DISPATCH_MODEL="your-model"
python3 src/tools/agent_worker.py --workdir <任务目录> --task-file task.md
python3 src/tools/agent_worker.py --selftest   # 无 env 也可跑，只测路径牢笼
python3 src/tools/agent_worker.py --help
```

日志写在任务目录旁 `<workdir>.agent-log.jsonl`（已 gitignore）。

## check_trusted_share.py（放心员工占比机检）

```bash
python3 src/tools/check_trusted_share.py <dispatch-log.jsonl> --trusted employee-a,employee-b
# 或环境变量 DISPATCH_TRUSTED_EMPLOYEES=employee-a,employee-b
```

放心名单不写死，默认示例名，换成你自己的员工名。

## run_checks.sh（统一自检）

```bash
bash src/tools/run_checks.sh
```

一条命令跑 8 项：panel 测试、pilot 自检、advisor 自检、agent_worker 牢笼自检、dispatch_check 合成样例、patrol_push 样例、federation_lease 防双停自检、patrol_federation 巡检真跑自检，逐条 PASS/FAIL，汇总退出码。

## 其余工具（无自检，验收条目见包根 TEACHING.md）

- `patrol_push.py <cards.json> [--now ISO]`：巡检推进动作（wake/assign/escalate/gate_red），退出码 0 无动作/2 有动作。
- `advisor_trigger.py`：顾问触发判定，`--self-test` 自检。
- `stale_check.py <state.json>`：过时卡判定，退出码 0 无/1 输入非法/2 有疑似。
- `intake_check.py <任务描述>`：入口判定，输出 JSON {consult,card,hits,rule}。
- `rate_calc.py --rpm N --tpm N --avg-tokens N --avg-seconds N`：按限额算派发并发。

## federation_lease.py（联邦工单防双停巡检）

输入联邦工单状态 JSON，输出催办/并行切片/降级接管/双停报警动作清单，
实现 docs/federation-receipts.md「球权防双停」：传球未 ACK 球归原方、
持球租约过期催进展、二次催办无进展降级接管、双方互等双停报警。
与 patrol_push.py 分工：patrol_push 管本方任务卡，federation_lease 管跨队工单，
巡检每轮两个都跑。执行动作后须回写工单 chaseCount/lastChaseAt。

```bash
python3 src/tools/federation_lease.py tickets.json [--now ISO]
python3 src/tools/federation_lease.py --selftest
```

## patrol_federation.py（巡检真跑防双停+回写）

federation_lease 的执行者：读工单 JSON 真调用判定，输出动作清单，
并把 chaseCount+1/lastChaseAt=now 原子回写工单文件，下轮据此升级
催办->降级接管。`--dry-run` 只看动作不回写。退出码 0=正常 2=输入错。
巡检 cron 每轮先跑它，再按 actions 逐条执行催办/并行切片/降级。

```bash
python3 src/tools/patrol_federation.py tickets.json [--now ISO] [--dry-run]
python3 src/tools/patrol_federation.py --selftest
```
