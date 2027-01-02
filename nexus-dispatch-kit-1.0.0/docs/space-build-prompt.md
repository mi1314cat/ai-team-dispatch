# 调度室空间构建提示词规格包（可选，非主入口）

> 主入口是包内真代码 `src/panel/`：`python3 src/panel/server.py --port 8765` 一条命令启动，`python3 src/panel/test_panel.py` 验收。本文只是可选路径：当你的平台支持全栈 Space、且你想在平台里再建一份调度室时，才用下面的构建提示词。

用途：把下面整段提示词发给你的 Muse（或任何能建全栈空间/网页应用的构建器），它就能在**你自己的账号里**建出调度室。不需要原作者的空间、数据或权限。建之前先读 `docs/space-import.md` 的数据表与门禁；本文件是可直接粘贴的构建指令 + 建完自检清单。

## 一、直接粘贴的构建提示词

```text
请为我新建一个全栈空间「团队调度室」，作为 AI 团队任务的运营真相源。要求如下，逐条实现，不要用假数据冒充真实状态：

【定位】技能管规则、空间服务端管门禁、本地绑定管真实成员。空间里不存任何凭据明文，只存引用标签。

【数据表】
1. slots 槽位定义：slot_id、角色名、职责、必填/可选、默认开关、权限上限、能力标签、reports_to、模板版本。种子槽位：决策者/总管/执行/验收/审查司/巡检岗（必填启用），顾问常驻席位（绑定启用，未绑灰显），联邦/外部员工/运营/HR（可选默认关）。
2. bindings 本地绑定：slot_id、成员显示名、渠道、预算、工位、批准人、批准时间。导入时为空，由我逐个绑定；模板升级不覆盖绑定。
3. members 运行状态：成员引用、接入状态（pending/active/paused/quota_exhausted/left）、健康检查日期与有效期、能力探针版本、额度与重置时间；另存三维状态的成员维（待命/工作中/等主人/离线）与可信度维（正常/逾期/未确认）、observability（observable/partial/unavailable）、last_updated_at、heartbeat_at。名册（谁存在）与状态（现在发生什么）分开存；健康检查过期自动降回 pending，回报超时只降可信度为未确认，不自动判离线。
4. tasks 任务卡：id、标题、目标、owner、reviewer、scope/文件锁/禁区、state、acceptance、evidence（实测/模拟/未测三分 + 来源/方法/链接或命令/输出摘要四项）、merge_gate、next、blocked_reason、blocked_from、unlock_condition、depends_on、parent_id、priority、data_classification、permission_level(T0-T3)、quota_cap、input_snapshot（版本/哈希）、tool_log 摘要、duration、quota_used、rework_count、claimed_result/verified_result/review_decision、gates（分工门/顾问咨询/脱敏快照/证据三分/非自验收逐项留痕）、evidence_map、evidence_scope、residual_risk、parent_acceptance、taint_status、data_lineage、budget_blocked、expected_benefit、advisor_consult_limit/count、guest_invite（好友租约包络：可见任务/指定附件、工具白名单、子 agent 是否明授权、lease_id、lease_expiry、生命周期 INVITED→CONFIRMED→WORKING→BLOCKED→COMPLETED→LEFT/REVOKED）、任务维状态（待派/已派/进行中/阻塞/待验收/完成/取消，与看板列映射）、状态证据（sequence_number、input_fingerprint、stage_breadcrumb）、history、last_activity、resume_count、archived。
5. dispatches 派发工单：job_id、关联卡、目标、已完成、剩余、验收、owner/reviewer、状态（待派发/派发中/执行中/待验收/完成/blocked/failed）、事件历史、idempotency_key、lease_id、fencing_token（重新认领递增、写回只收最新）、ACK 接单回执（ACK≠DONE）、服务端回调校验令牌（只进派发消息，不回显 UI）。task_id 由派单方生成。
6. activities 现在谁在干什么：谁、哪个窗口、在做什么、关联卡、等谁、下一步、更新时间；同 window_id 心跳更新，关闭保留归档；等主人处理的置顶提醒。
7. inbox 审批/异常收件箱：类型、来源卡、待批事项、截止、处理结果。

【服务端门禁，非法操作返回明确原因，不静默修正】
- 状态机 backlog→ready→running→review→done；review 不过回 running 返工（同卡，rework_count+1，返工两次升级总管）；任一非终态可 blocked（必填卡点/已试/解锁条件/等谁，记 blocked_from，解锁回原状态）；done 重开须原因+新验收；cancelled/archived 终态不复活。
- ready 必填：目标、acceptance、owner、reviewer、scope，depends_on 已 done 或标明可并行；owner≠reviewer。
- WIP：running 叶子卡 3–5、review≤2、Ready≥3（父卡是容器不占执行 WIP）；超限拒绝，expedite 须批准人+原因留痕，总管不自批。
- done 门：evidence 四项齐全且三分标注，gates 逐项有记录，evidence_map 每条验收有证据，untested 不许标完全通过，conditional 须绑风险责任人+截止、过期回 blocked；执行者不能把自己的卡标 done；父卡 done 须子卡全终态+parent_acceptance 组合验证。
- 外派门：data_classification=sensitive 拒绝外派；internal 须脱敏快照确认记录；permission_level=T3 永不外给；T2 审批绑工单/动作/目标/参数哈希/有效期；预算按父卡聚合，禁止拆单绕预算，超限进 budget_blocked；顾问咨询超 advisor_consult_limit 拒绝。
- 必填槽位未绑定时派发被拦并点名缺哪个槽位；可选未配置路由跳过不报错。
- 继续干活：卡片上有「▶ 继续干活」按钮，点击先过分工门（owner/reviewer 独立、目标验收齐全，缺项列明拒绝），生成正式工单并唤醒总管带全上下文；重复点击返回原工单不重复派发；进度回写须回调令牌校验；卡未 done 工单不能完成；复制指令作兜底。
- 硬门：无有效 task_id 或卡缺目的/范围/禁止事项/完成证据任一项，API 直接拒绝派工（简单聊天/查询不建卡）；任务 API 是唯一写入入口，3D 只读投影永不回写；量三数可查（触发机会、自动建卡率、未建卡派工成功率）。
- 好友租约门禁：好友默认只见受邀任务及指定附件、工具白名单、子 agent 默认禁止（卡上明授权才可带）、不读完整名册、不可转派；离开/撤销/逾期即撤好友及子 agent 授权、旧 fencing_token 失效、未完成转阻塞或待重派、证据保留。
- 协作者最小权限：可查看、建待确认 backlog 卡、评论、提议成员；不能批准/归档成员、改预算/范围、建 running 卡、改 owner、伪造证据/进度、自验收 done、改主人/总管状态。凭据引用对非主人抹除。

【界面】
- 首屏简洁：只放 3D 动画办公室主视觉（默认开 stepped_svg，见下）+ 找人条（全员名字/状态签，点谁定位谁）+ 等你处理计数提醒 + 今日指挥一行摘要；看板/收件箱详情/档案/组织图/指标折叠或下钻，不在首屏堆密。窄屏 3D 在上、找人条换行全显（顾问与访客座不得挤出首屏）。
- 六列看板 backlog/ready/running/review/done/blocked（+cancelled 归档视图），卡片显示 owner/reviewer/优先级/停留时长/继续干活按钮；窄屏横滑不截断文字。
- 任务档案：永久保存不物理删除，状态筛选、关键词搜索、日期排序、「接着做」生成续做指令并记 resume_count。
- 成员页：槽位三层（定义/绑定/运行状态）分开显示，空工位标未配置不冒充员工，额度 80% 警告 100% 暂停派活。
- 组织图简版四面（治理/编排/执行/联邦）；3D 动画办公室是核心可视化、默认开启（stepped_svg 浅等距阶梯，旧名 voxel 兼容别名）且首屏可见，按 docs/3d-visualization.md 实现：全员常驻工位（决策者/总管单间、顾问固定位带浏览器屏标识、执行工位组、验收位、外部员工位、好友访客接待座；离线/未配置/未进场灰显占位，工位数与名册+预留座一致）、每人一个 derivedState 八态，它是三维状态（成员×任务×可信度）的展示投影、由状态计算统一派生而非独立状态源，名牌/气泡/姿势/2D/找人条只读投影同源（说工作中就打字、等主人停手挥手、心跳超30分钟过期降未实报停手、陈旧卡衰减）；多态同时成立时投影先后序：等主人＞等别人/卡住＞验收中＞工作中＞就绪＞待命，离线·未实报是覆盖标记（灰化+未确认标签与主态同时显示，不替换主态）；无真实回报不显工作中，不可观测明写「中间不可观测」、名牌只显名字+状态+卡号且不遮挡人物、真实卡与活动事件驱动走动与交接光弧（派发交文件、review 走近、blocked 警告停步、done 回位）、未登记标「未实报」不演忙；voxel/pixel/flat2d/off 可切换并记住选择、升级一次性重置默认 stepped_svg，手机自动降级 pixel 不关闭且全员首屏可见，拖拽平移、滚轮滚页面、按钮/双指缩放、双击复位。借鉴开源只借方法（等距体素精致度、台账驱动状态、像素寻路、交接光弧），逐个核许可证，不抄未授权资产。
- 演示数据标「演示」可一键清除；导出 JSON 备份；页面自动刷新活动面板。
- 手机端：收件箱与谁在干什么首屏可用，底部导航，看板横滑。

【验收，建完逐条自测并报实测/模拟/未测】
1. 全新导入无真实人名/账号/任务；必填未绑派发被拦点名；可选未配置跳过。
2. 门禁拒绝三例：无卡开工（无验收进 ready）、owner=reviewer、无证据进 done，均被服务端拒绝并给原因。
3. 继续干活只生成一单，重复点击返回原单；伪造进度回写被拒；协作者越权被拒。
4. 试点卡 backlog→done 全程 gates/evidence 齐全；父卡子卡未终态不能 done。
5. A–F 检查句要点：A 名册有效成员数=3D 人物数且一人一 member_id；B 状态可追溯来源与时间、超时显未确认、无回报不显工作中、完成必有证据；C 无 task_id 或卡缺四项 API 拒派、派工必有 ACK、重复派工不重复执行、旧租约提交被拒；D 好友读不到未授权任务与完整名册、子 agent 不自动获权、离开后旧授权失效且证据可追溯；E 首屏只有 3D/当前任务/等主人、每卡一行、颜色与文字对应、无装饰人物；F 每卡先定 3–5 条验收、验收者≠执行者、缺证据不标已验收。
6. 手机宽度无横向溢出（看板横滑除外），收件箱可达；简洁 3D 默认开首屏可见不堆密，全员（含顾问/访客座）工位齐全可定位、手机首屏可见，四模式可切换，标签/姿势同源一致，心跳过期衰减，真实卡派发/review/blocked/done 各一例动画一致，未登记标未实报，演示标模拟。
```

## 二、建完后你要做的三件事

1. **绑槽位**：决策者=你，总管=你的 Muse，执行/验收先绑子代理或你已有的执行者；顾问/外部员工没账号就保持未配置，不要填假名。
2. **写回配置**：空间标识填进本地 `config/config.local.yaml` 的 `space_slug`（local 文件不提交）。
3. **跑试点**：按 `src/examples/pilot.md` 建父卡+三子卡，`python3 src/examples/check_pilot.py --self-test` 先验机检器，再真跑一遍对封存期望。

## 三、常见坑

- 构建器把门禁只做在前端：要求服务端校验，前端绕过测试（直接调 action 传非法状态）必须被拒。
- 种子数据混入真实信息：导入后全文搜你自己的名字/邮箱/账号，应为零（演示数据除外且可清）。
- 协作者权限过宽：分享给好友 Muse 前，先用协作者身份试建 running 卡、改预算、自验收，三例都应被拒。好友是临时进场干重要活（见 `docs/friend-muse.md`），权限按任务包络给，不常驻全开。
- 3D 做成装饰、默认藏起来或首屏堆密：它是主人看谁在干活的简洁核心可视化，必须默认开、首屏只放主视觉+找人条+等你提醒；全员常驻工位别漏顾问与访客座；标签与姿势必须同源一个状态；不许随机游走冒充工作，未登记标未实报，动画与卡不一致以卡为准。
