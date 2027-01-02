# AI 团队编排调度工作站（Multi-Agent Orchestration）

装工具 → 在自己目录建工作区 → 填自己的员工配置。分享的是工具与架构，不含任何人的员工/关系/密钥/项目数据，更新不覆盖你已有的配置与总账。

主管 Muse 只拆活/派活/验收/打分，员工模型在 OpenCode 工位沙箱用自己的工具干完整单。整套含驾驶舱：3D 工位场景、成员连线、任务卡看板、项目专区、打分榜。

## 一键开始（现行版 v2.1）
```bash
git clone https://github.com/mi1314cat/ai-team-dispatch.git
cd ai-team-dispatch/current
bash install.sh   # OpenCode 1.19.6 钉版装本地 tools，不全局污染
bash accept.sh    # mock循环+权限拦截+打分+面板+NEXUS完整包，8项全PASS
python3 panel/serve.py . 18787   # 打开 http://127.0.0.1:18787/ 看调度室
```
装完读 `current/ONBOARDING.md`：先盘点资产仓库，再一个一个问主人（只问缺口），形成自己的员工与配置。架构照抄、资产各用各的：包内无任何人的员工/关系/密钥/真实项目数据。

第一次装照 `current/BUILD-GUIDE.md` 一步步走（资产盘点→问答→安装→配接口→验收→面板→首派→打分归档）；这套借鉴了什么、改了什么、哪些没做到，见 `current/CREDITS.md`。

## 目录地图
| 目录 | 是什么 |
|---|---|
| `current/` | 现行版整套（引擎+驾驶舱）：工位/面板3D连线任务卡/NEXUS完整后端/工作流/问答建制/回流/打分/模板/验收 |
| `archive/` | 历史版本指针（旧目录原地保留只读）：根旧布局、`nexus-dispatch-kit-1.0.0/`、`share-kit-v2.0.0/`，新部署不要照旧版装 |
| `CHANGELOG.md` | 每版改什么/迁移/回滚 |
| `LICENSE` | MIT |

## 版本
现行 v2.1（整套详细版）。更新一版一推；拉取后跑 accept.sh 全过才算升级成功，失败回滚上一版（archive/ 或 git 历史）。
