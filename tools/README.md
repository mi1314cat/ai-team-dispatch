# tools — 一键派活与调度自检

## dispatch_employee.py（外部员工一键派活）

一条命令把小任务派给 OpenAI 兼容 API 员工，产物落文件、工单记 jsonl，
总管验收后才算 done。

⚠️ 本工具不自带任何账号/通道。先接你自己的：

```bash
export DISPATCH_API_BASE="https://api.example.com/v1"   # 你的服务商
export DISPATCH_API_KEY="..."                            # 只走环境变量
export DISPATCH_MODEL="your-model"
python3 tools/dispatch_employee.py \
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
python3 tools/dispatch_check.py <state.json> [--stale-minutes 30]
```

输入调度室 `get_state` 导出的 JSON，检查：running 无新鲜心跳、
backlog 已有进度/结论（陈旧）、复杂卡 owner=总管且无子卡、review>2、
ready<3、成员全待命却有 running、工单为空但名册有外部员工。
退出码 0 无问题 / 1 有问题 / 2 用法错误。开工前与轮末各跑一次。
