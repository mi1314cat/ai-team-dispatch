#!/usr/bin/env bash
# share-kit v2.0.0 一键安装：OpenCode 钉版装本地 tools（不全局），建工位/总账/指定表/资产仓库骨架。
# 用法: bash install.sh [目标目录，默认 ~/workspace/ai-team-installed]
set -eu
KIT="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/workspace/ai-team-installed}"
OC_VER="1.19.6"
mkdir -p "$DEST"/{workstation/sandbox,workstation/logs,tools}
if [ ! -x "$DEST/tools/opencode/node_modules/.bin/opencode" ]; then
  echo "安装 opencode-ai@$OC_VER 到 $DEST/tools/opencode ..."
  mkdir -p "$DEST/tools/opencode"
  (cd "$DEST/tools/opencode" && npm init -y >/dev/null 2>&1 && npm install --prefix . "opencode-ai@$OC_VER" "@ai-sdk/openai-compatible" >/dev/null)
fi
"$DEST/tools/opencode/node_modules/.bin/opencode" --version
cp -r "$KIT"/{minimal-core,templates,panel,nexus-full,WORKFLOW-V2.md,ONBOARDING.md,UPDATE-FEEDBACK.md,MANIFEST.md,scorecard.py} "$DEST/"
cp "$KIT"/workstation/{dispatch.sh,mock_server.py,bridge_template.py} "$DEST/workstation/"
[ -f "$DEST/workstation/opencode.json" ] || cp "$KIT/opencode.json.example" "$DEST/workstation/opencode.json"
chmod +x "$DEST/workstation/dispatch.sh"
[ -f "$DEST/LEDGER.md" ] || cp "$KIT/LEDGER.md.example" "$DEST/LEDGER.md"
[ -f "$DEST/TRUSTED-MODELS.md" ] || cp "$KIT/TRUSTED-MODELS.md.example" "$DEST/TRUSTED-MODELS.md"
[ -f "$DEST/ASSETS.md" ] || cp "$KIT/ASSETS.md.example" "$DEST/ASSETS.md"
cp -n "$KIT/.gitignore" "$DEST/.gitignore" 2>/dev/null || true
cp "$KIT/update.sh" "$DEST/update.sh" 2>/dev/null || true
echo "装好: $DEST"
echo "面板: python3 $DEST/panel/serve.py $DEST 18787"
echo "下一步: 读 ONBOARDING.md，先盘点 ASSETS.md 再一个一个问主人；跑 accept.sh 验收（在包目录）。"
