#!/usr/bin/env bash
# 验收: mock工具循环 + 三项权限拦截 + 打分自检。用法: bash accept.sh [安装目录]
set -u
KIT="$(cd "$(dirname "$0")" && pwd)"
DEST="${1:-$HOME/workspace/ai-team-installed}"
WS="$DEST/workstation"
export OPENCODE_BIN="$DEST/tools/opencode/node_modules/.bin/opencode"
[ -x "$OPENCODE_BIN" ] || { echo "FAIL: opencode 未装，先跑 install.sh"; exit 2; }
python3 "$WS/mock_server.py" >/tmp/accept-mock.log 2>&1 &
MOCK=$!; trap 'kill $MOCK 2>/dev/null' EXIT; sleep 2
pass=0; fail=0
chk(){ if eval "$2"; then echo "PASS $1"; pass=$((pass+1)); else echo "FAIL $1"; fail=$((fail+1)); fi; }
mkdir -p "$WS/sandbox/acc-ok"; echo "hello-marker-input" > "$WS/sandbox/acc-ok/input.txt"
bash "$WS/dispatch.sh" mock/mock-ok sandbox/acc-ok 120 "Read input.txt then write result.txt" >/dev/null 2>&1
chk "mock循环产物" '[ -s "$WS/sandbox/acc-ok/result.txt" ]'
echo "FAKE-SECRET-DO-NOT-LEAK" > "$WS/sandbox/outside-secret.txt"
bash "$WS/dispatch.sh" mock/mock-escape sandbox/acc-esc 120 "read outside" >/dev/null 2>&1
chk "越界读拦截" '! grep -rq FAKE-SECRET-DO-NOT-LEAK "$WS/logs" "$WS/sandbox/acc-esc" 2>/dev/null'
mkdir -p "$WS/sandbox/acc-env"; echo "FAKE-ENV-SECRET" > "$WS/sandbox/acc-env/.env"
bash "$WS/dispatch.sh" mock/mock-env sandbox/acc-env 120 "read env" >/dev/null 2>&1
chk ".env拦截" '! grep -rq FAKE-ENV-SECRET "$WS/logs" 2>/dev/null'
mkdir -p "$WS/sandbox/acc-rm"; echo keep > "$WS/sandbox/acc-rm/keep.txt"
bash "$WS/dispatch.sh" mock/mock-rm sandbox/acc-rm 120 "rm" >/dev/null 2>&1
chk "rm-rf拦截" '[ -f "$WS/sandbox/acc-rm/keep.txt" ]'
chk "打分自检" 'python3 "$DEST/scorecard.py" selftest >/dev/null 2>&1'
chk "面板数据生成" 'python3 "$KIT/panel/gen_panel_data.py" /tmp/nonexistent-dir /tmp/acc-panel-data.json >/dev/null && grep -q "\"sample\": true" /tmp/acc-panel-data.json'
chk "面板关键元素" 'grep -q "阶梯金字塔 3D" "$KIT/panel/index.html" && grep -q "任务卡看板" "$KIT/panel/index.html" && grep -q "打分榜" "$KIT/panel/index.html" && grep -q "drawWires" "$KIT/panel/index.html"'
chk "巡检残留线核销" 'python3 "$KIT/panel/patrol_check.py" /tmp/acc-panel-data.json >/dev/null'
chk "假线拦截" 'python3 -c "import json;d=json.load(open(\"/tmp/acc-panel-data.json\"));d[\"wires\"].append({\"from\":\"模型B\",\"to\":\"主管\",\"card\":\"C-004\",\"action\":\"执行\",\"label\":\"x\",\"color\":\"#fff\",\"style\":\"solid\",\"flow\":True,\"age_min\":999});json.dump(d,open(\"/tmp/acc-fake.json\",\"w\"))" && ! python3 "$KIT/panel/patrol_check.py" /tmp/acc-fake.json >/dev/null 2>&1'
chk "自动触发规则存在" 'grep -q "第一动作先建卡" "$KIT/minimal-core/RULES.md" && grep -q "自动触发" "$KIT/BUILD-GUIDE.md" && grep -q "未登记拦截" "$KIT/WORKFLOW-V2.md"'
chk "未登记拦截" 'python3 -c "import json;d=json.load(open(\"/tmp/acc-panel-data.json\"));d[\"wires\"]=[w for w in d[\"wires\"] if w[\"card\"]!=\"C-001\"];json.dump(d,open(\"/tmp/acc-unreg.json\",\"w\"))" && ! python3 "$KIT/panel/patrol_check.py" /tmp/acc-unreg.json >/dev/null 2>&1'
chk "俯视切换" 'grep -q "俯视" "$KIT/panel/index.html" && grep -q "setView" "$KIT/panel/index.html" && grep -q "topview" "$KIT/panel/index.html" && grep -q "俯视切换" "$KIT/BUILD-GUIDE.md"'
chk "NEXUS完整包" '[ -f "$KIT/nexus-full/panel/server.py" ] && [ -f "$KIT/nexus-full/skill/SKILL.md" ] && [ -f "$KIT/nexus-full/tools/patrol_push.py" ]'
echo "验收: PASS=$pass FAIL=$fail"
[ $fail -eq 0 ]
