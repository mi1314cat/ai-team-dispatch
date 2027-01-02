#!/usr/bin/env bash
# 统一自检入口：一条命令跑包内全部开箱自检，逐条打印 PASS/FAIL 与退出码汇总。
# 用法（在仓库根目录）：bash src/tools/run_checks.sh
set -u
cd "$(dirname "$0")/../.." || exit 2

fail=0
run() {
  name="$1"; shift
  echo "=== $name: $* ==="
  "$@"
  code=$?
  if [ "$code" -eq 0 ]; then
    echo "PASS $name (exit 0)"
  else
    echo "FAIL $name (exit $code)"
    fail=1
  fi
  echo
}

run panel-test python3 src/panel/test_panel.py
run pilot-self-test python3 src/examples/check_pilot.py --self-test
run advisor-self-test python3 src/tools/advisor_trigger.py --self-test
run agent-worker-selftest python3 src/tools/agent_worker.py --selftest
run dispatch-check-sample python3 src/tools/dispatch_check.py src/examples/state.sample.json
run patrol-push-sample bash -c 'python3 src/tools/patrol_push.py src/examples/patrol-cards.sample.json --now 2027-01-01T01:00:00Z; test $? -eq 2' 
run federation-lease-selftest python3 src/tools/federation_lease.py --selftest
run patrol-federation-selftest python3 src/tools/patrol_federation.py --selftest

if [ "$fail" -eq 0 ]; then
  echo "ALL CHECKS PASS (exit 0)"
else
  echo "SOME CHECKS FAILED (exit 1)"
fi
exit "$fail"
