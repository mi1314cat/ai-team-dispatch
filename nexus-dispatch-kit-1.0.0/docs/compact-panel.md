# 紧凑全局面板规格（拎包）
首屏一屏看全：顶部办公室占40%高（当前 `src/panel/` 实现为 2D 分层办公室+真实事件线，3D 为设计说明），层级按org-hierarchy模板；中部巡检条一行；下部指标分现在/今日累计两行；项目卡横排可点聚焦。
紧凑原则：名牌字号11-12px，层高≤90px，成员头像32px，线条聚合≥6路折叠+badge，手机底部抽屉。
数据同源：卡/事件/心跳/巡检一处真相，线由真实事件画，无事件不画线。

## 数值表
3D区高桌面420px/手机300px；层高84px；头像36px；名牌12px；巡检条36px；指标行28px；项目卡宽220px。
断点：≥1024三栏，768-1023两栏，<768单栏+底部抽屉。
联邦：L2平级侧栏同高（定版，不压底层）。
验收：首屏不滚动见3D+巡检+指标；层级与模板一致；线带卡号；手机390无横滚。
agent_worker shell风险：DENY正则拦ssh/sudo/git push/密钥路径，任务目录牢笼，120s超时。

定版：peerOf联邦tier=2平级侧栏；巡检push消费契约：调度室读actions逐条执行wake/assign/escalate并登记事件，无执行API时由总经理会话消费；`src/panel/` 已是真代码（`python3 src/panel/server.py --port 8765` 启动，`python3 src/panel/test_panel.py` 验收），`src/templates/panel.html` 只是指向 `src/panel/` 的入口说明，不再是存根。
