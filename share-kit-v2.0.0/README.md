# AI 团队主管派活制 share-kit v2.0.0
主管 Muse 只拆活/派活/验收/打分，员工模型在 OpenCode 工位沙箱用自己的工具干完一整单。不转述、不代干。
## 30分钟装好
1. `bash install.sh`（OpenCode 1.19.6 钉版装本地 tools，不全局污染；建工位+总账+指定表+资产仓库骨架）
2. `bash accept.sh` 验收：mock 工具循环+三项权限拦截+打分自检，全 PASS 才继续
3. 读 ONBOARDING.md：第0步先盘点资产仓库 ASSETS.md，再一个一个问主人（只问缺口），生成自己的指定表/工位配置
4. 配自己的 provider：workstation/opencode.json 复制 provider 块改模型名；密钥只走 env 占位或本地桥（bridge_template.py，key 在保险库/环境，不落盘）
5. 首派真活：`workstation/dispatch.sh <provider/model> sandbox/<任务> 600 "<任务>"`，验收看产物/diff（deny 时 exit 也是0），打分 scorecard.py，更新总账归档
## 文件
- WORKFLOW-V2.md 完整流程（角色/分级/派活七步/打分/状态防脱节/默认工位派活）
- ONBOARDING.md 主人问答建制（资产仓库+10问）
- UPDATE-FEEDBACK.md 双向更新回流
- minimal-core/ 最小核心（规则/总账卡模板/agent_worker）
- workstation/ 工位（dispatch.sh/权限配置/mock/桥模板）
- scorecard.py 打分工具（近10次低分自动标记）
- templates/ 指定表/资产仓库/总账模板
## 铁律
密钥不进文件/日志/聊天；员工只在沙箱干活，核心工具不给；交付五件同轮关账；更新一版一推、拉取后验收才算升级。
