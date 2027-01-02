#!/usr/bin/env bash
# 更新：只更新工具/文档，只补缺失，永不覆盖个人文件（员工配置/总账/资产/分数/工位配置）。
# 用法: bash update.sh [工作区目录，默认 ~/workspace/ai-team-installed]
set -eu
KIT="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/workspace/ai-team-installed}"
[ -d "$DEST" ] || { echo "工作区不存在: $DEST，先跑 install.sh"; exit 1; }
# 工具与文档：可更新
cp -r "$KIT"/{minimal-core,templates,panel,nexus-full,WORKFLOW-V2.md,ONBOARDING.md,UPDATE-FEEDBACK.md,MANIFEST.md,CREDITS.md,BUILD-GUIDE.md,scorecard.py,accept.sh,update.sh} "$DEST/" 2>/dev/null || true
cp "$KIT"/workstation/{dispatch.sh,mock_server.py,bridge_template.py} "$DEST/workstation/"
chmod +x "$DEST/workstation/dispatch.sh" "$DEST/update.sh" 2>/dev/null || true
# 个人文件：只补缺失，已有永不覆盖
for pair in "LEDGER.md.example LEDGER.md" "TRUSTED-MODELS.md.example TRUSTED-MODELS.md" "ASSETS.md.example ASSETS.md"; do
  set -- $pair
  if [ -f "$DEST/$2" ]; then echo "保留个人文件（不覆盖）: $2";
  else cp "$KIT/$1" "$DEST/$2"; echo "补缺失个人文件: $2（照模板填自己的）"; fi
done
if [ -f "$DEST/workstation/opencode.json" ]; then echo "保留个人文件（不覆盖）: workstation/opencode.json";
else cp "$KIT/opencode.json.example" "$DEST/workstation/opencode.json"; echo "补缺失: workstation/opencode.json"; fi
[ -f "$DEST/scores.jsonl" ] || : > "$DEST/scores.jsonl"
cp -n "$KIT/.gitignore" "$DEST/.gitignore" 2>/dev/null || true
echo "更新完成: $DEST（个人员工配置/总账未动）下一步: bash accept.sh 验收"
