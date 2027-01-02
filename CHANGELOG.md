# CHANGELOG
## v2.0.0 (2027-01-02)
- 主管派活制：OpenCode 工位默认派活，废弃转述式派活
- 四件套：最小核心+工位+打分+问答建制/双向回流
- 第0步资产仓库盘点再问主人；状态防脱节机制
- install.sh 一键 + accept.sh 验收（mock循环/三拦截/打分自检）

## v2.1（待审批）
- 仓库重组：根目录橱窗 README + current/ 现行整套 + archive/ 历史只读，旧三套并存结束。
- current/ = v2.0 引擎 + 面板驾驶舱（3D/连线/任务卡/项目专区/打分榜）+ nexus-full 完整后端，91 文件。
- 迁移：新装照根 README；旧部署拉取后跑 current/accept.sh，配置（指定表/资产仓库/总账）沿用自己的不覆盖。
- 回滚：git checkout 上一 commit 或用 archive/v2.0-share-kit。
