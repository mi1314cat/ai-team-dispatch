# Changelog

## 2027-01-01 落地版（commit 487d8501）相对 0.7.0 基本盘的差异

- 通用化：本地绑定名全部换成主人/总管/联邦协作者示例，config.local 不入包，工单日志不入包。
- 可见性防复发：派活同轮建子卡（owner=实际执行者）+ move running + heartbeat 登记；交回同轮更新状态；汇报带成员表。
- 调度室首屏：在跑卡条、陈旧告警（backlog 有进度/running 超时无活动/review 超限/Ready 不足）、成员状态按心跳派生、move running 自动登记心跳、总经理包办 warning。
- 一键派活工具 `tools/dispatch_employee.py`：一条命令派 API 员工并自动留工单，密钥样式任务拒绝。
- 接手包 `START-HERE.md` + 自检 `tools/dispatch_check.py`：换 AI 先读接手包、跑自检抓陈旧卡/无心跳/包办。
- 3D 定版：浅等距阶梯剖面 + SVG + HTML 名牌，调研见 `docs/3d-design-research.md`。
- 资产仓库提议：统一台账管账号/API/连接器/服务器/工具，开工先查不重复注册（见 `docs/lessons.md`）。
- 顾问绑定：网页顾问自有免费账号在职，规划先咨询留证据，独立复核交叉验证。
- 许可证 MIT。
