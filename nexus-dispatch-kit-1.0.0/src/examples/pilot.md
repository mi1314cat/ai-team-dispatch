# 合成试点一：批量规范化
目标：把 `pilot-data.json` 的 30 条合成记录清洗为符合 `pilot.schema.json` 的 JSON。数据全合成，不含真实个人信息。
## 分工
父卡管目标、总预算与 parent_acceptance；三张子卡各处理 10 条，owner 为执行槽位，reviewer 为独立验收槽位。permission_level=T1，quota_cap=20 步/10 分钟，input_snapshot 记录数据文件版本与哈希，data_classification=public，taint_status=clean。
## 清洗规则
- id 保留原值且不得重复；name 去首尾空格，空字符串转 null 并加 missing_name 标记。
- email 小写化；格式无效转 null 并加 invalid_email 标记，不猜测补全。
- score 转数字并限制在 0-100；无法解析转 null 并加 invalid_score 标记。
- tags 去重、去空、排序；缺失字段用 null，不编造。
- 每条输出保留 source_index，便于机检追溯。
## 机检
条数=30；id 唯一；全部通过 schema；缺失/无效字段均有标记；与封存期望值比对一致；evidence_map 逐条映射，untested 不标完全通过。
## 指标
总耗时、每片 quota_used、首验通过率、rework_count、blocked 时长、advisor_consult_count。未知额度写“不明”。
## 一键复验
封存期望 `pilot-expected.json`（跑试点前生成，验收只比对不修改）+ 哈希清单 `pilot-expected.sha256.json` 防改期望蒙混。机检器零依赖：
- `python3 src/examples/check_pilot.py --self-test` 参考实现清洗原始数据并机检，开箱先跑这条。
- `python3 src/examples/check_pilot.py 你的输出.json` 机检执行者/外部模型产物：条数、id 唯一、schema 字段/类型/范围、flags 自洽、与封存期望逐条一致；全过退出码 0，失败逐项列明退出码 1。
- 分片执行时每片产物先自检字段与 flags，合并后再跑全量机检对封存期望。
