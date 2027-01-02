# 拎包入住

1. **启动面板真代码**（一条命令，零依赖，Python 3 标准库）：

   ```bash
   python3 panel/server.py --port 8765
   ```

   浏览器打开 `http://127.0.0.1:8765/`。状态写到 `panel/data/state.json`（已 gitignore，不提交真实账本）。

2. **验收**：

   ```bash
   python3 panel/test_panel.py
   bash tools/run_checks.sh
   ```

3. 填 `templates/org-hierarchy.json` 里的人名（老板/总经理/执行者），或直接改 panel 种子成员为你的通用角色名。
4. 工具全在 `tools/`：`agent_worker.py`（外部模型工具循环执行，env 通道）、`dispatch_employee.py`（一条命令派 API 员工）、`dispatch_check.py`（账本自检）、`check_trusted_share.py`（放心员工占比/玩具任务机检）、`patrol_push.py`（巡检推进）、`stale_check.py`、`intake_check.py`、`advisor_trigger.py`、`rate_calc.py`、`run_checks.sh`（统一自检入口）。
5. 按 `START-HERE.md` 构建顺序 L0→L3→联邦→视觉，每层真实数据非空再进下一层。
6. 可选：若你的平台支持全栈 Space，可再照 `docs/space-build-prompt.md` 建 Space 版调度室；那是可选构建提示词，不是主入口。主入口是上面的 `panel/` 真代码。
