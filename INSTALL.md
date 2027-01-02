# 拎包入住
1. 填 templates/org-hierarchy.json 里的人名（老板/总经理/执行者）
2. 建调度室 Space：照 docs/space-build-prompt.md 一键生成，层级按模板
3. 工具全在 tools/：agent_worker.py(放心模型执行) patrol_push.py(巡检推进) stale_check.py intake_check.py advisor_trigger.py rate_calc.py
4. 按 START-HERE 构建顺序 L0→L3→联邦→视觉，每层真实数据非空再进下一层
