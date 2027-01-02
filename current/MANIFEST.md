# 区分清单：整套原版进包，只剔私人资产

原则：架构成果原样放进（真代码给真代码，只有规格的标明+构建提示），不以简化为由砍功能；只剔主人自己的资产。

## 放进（架构成果）
| 内容 | 位置 | 形态 |
|---|---|---|
| NEXUS 面板可视化：3D voxel 工位/名牌/状态动作、成员连线带卡号、任务卡四列、项目专区、打分榜 | panel/index.html | 真代码零依赖单文件 |
| 面板数据生成（总账+打分+指定表→JSON，无数据示例演示明示） | panel/gen_panel_data.py | 真代码 |
| 面板一条命令启动 | panel/serve.py | 真代码 |
| NEXUS 完整后端：硬门禁/审查门/巡检防假/派单/事件线 | nexus-full/panel/server.py + test_panel.py | 真代码+测试 |
| 调度技能全文（自动触发/建卡/派活/验收规则） | nexus-full/skill/SKILL.md | 原文 |
| 工具集：巡检/失效核销/派活检查/限频计算/顾问触发/联邦租约等 | nexus-full/tools/*.py | 真代码 |
| 规格与设计：3D 实现/治理/双队协议/记忆联动/项目线/经验教训 | nexus-full/docs/*.md | 原文 |
| Space 托管版构建提示（80+接口无法导出源码，照提示重建） | nexus-full/docs/space-build-prompt.md、space-import.md | 规格+构建提示（标明） |
| 工作流全部规则 v2（分级/七步/打分/防脱节/工位派活） | WORKFLOW-V2.md | 原文 |
| 工位：OpenCode 钉版安装/dispatch/权限/mock/桥模板 | workstation/ + install.sh | 真代码 |
| 问答建制（第0步资产仓库+10问）/双向回流 | ONBOARDING.md、UPDATE-FEEDBACK.md | 原文 |
| 最小核心/打分工具 | minimal-core/、scorecard.py | 真代码 |
| 模板：总账/指定表/资产仓库/任务卡/名册示例 | templates/、nexus-full/templates/ | 模板 |
| 验收脚本（mock/拦截/打分/面板/NEXUS完整包） | accept.sh | 真代码 |

## 剔除（主人私人资产）
| 内容 | 理由 |
|---|---|
| 具体员工名册与分数记录（真实模型名/分数/任务） | 主人资产；包内只给模板+示例数据 |
| 好友关系/连接（谁的 Muse、连接 ID） | 私人关系 |
| 密钥/账号/邮箱/IP/域名 | 凭据与私人标识，密钥只走 env/保险库 |
| 真实项目数据（总账内容/任务卡/面板运行 state.json） | 主人项目；包内示例数据明示演示 |
| 私人偏好原文（记忆/AGENTS 个人条目） | 只保留通用规则部分 |
| 本地运行残留（__pycache__/截图/.tmp） | 非成果 |

## 脱敏口径
上传前 grep 扫描：密钥样式/邮箱/IP/私人姓名与项目名零命中（127.0.0.1 本地桥除外）；示例数据全部标「示例」。
