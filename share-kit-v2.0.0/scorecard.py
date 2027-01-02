#!/usr/bin/env python3
"""员工打分工具：记录每次派活结果，近10次均分自动标记降级/停用。

用法:
  scorecard.py record --employee Beam --model beam-contributor --task "写检查器" \
      --completion 0 --quality 0 --tools 20 --stability 0 --minutes 15 [--zero] [--timeout] [--source real]
  scorecard.py report [--employee Beam]
  scorecard.py selftest

总分 = 完成率*0.4 + 质量*0.3 + 工具使用*0.15 + 稳定性*0.15（各 0-100）
标记: 近10次均分 <60 降级；<40 停用观察；连续3次零产出/超时直接停用观察。
记录文件默认同目录 scores.jsonl，可用 SCORECARD_FILE 环境变量覆盖（自测用临时文件）。
"""
import argparse, json, os, sys, tempfile
from datetime import datetime, timezone

DEFAULT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scores.jsonl")

def store_path():
    return os.environ.get("SCORECARD_FILE", DEFAULT_FILE)

def load(path=None):
    path = path or store_path()
    rows = []
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

def total(r):
    return round(r["completion"] * 0.4 + r["quality"] * 0.3 + r["tools"] * 0.15 + r["stability"] * 0.15, 1)

def record(args, path=None):
    r = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "employee": args.employee, "model": args.model, "task": args.task,
        "completion": args.completion, "quality": args.quality,
        "tools": args.tools, "stability": args.stability,
        "minutes": args.minutes, "zero": bool(args.zero), "timeout": bool(args.timeout),
        "source": args.source,
    }
    r["total"] = total(r)
    with open(path or store_path(), "a", encoding="utf-8") as f:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"recorded {r['employee']} total={r['total']} task={r['task']}")
    return r

def flag(rows):
    """rows: 该员工全部记录（时间序）。返回 (标记, 近10均分, 趋势)。"""
    if not rows:
        return "无记录", None, "-"
    last10 = rows[-10:]
    avg = round(sum(r["total"] for r in last10) / len(last10), 1)
    # 趋势：后半均分 vs 前半均分
    if len(last10) >= 4:
        h = len(last10) // 2
        d = sum(r["total"] for r in last10[h:]) / (len(last10) - h) - sum(r["total"] for r in last10[:h]) / h
        trend = "↑" if d > 5 else ("↓" if d < -5 else "→")
    else:
        trend = "-"
    streak = 0
    for r in reversed(rows):
        if r.get("zero") or r.get("timeout"):
            streak += 1
        else:
            break
    if streak >= 3:
        return f"停用观察（连续{streak}次零产出/超时）", avg, trend
    if avg < 40:
        return "停用观察", avg, trend
    if avg < 60:
        return "降级", avg, trend
    return "正常", avg, trend

def report(employee=None, path=None):
    rows = load(path)
    names = sorted({r["employee"] for r in rows})
    if employee:
        names = [n for n in names if n == employee]
    if not names:
        print("无记录"); return
    for n in names:
        mine = [r for r in rows if r["employee"] == n]
        mark, avg, trend = flag(mine)
        last = mine[-1]
        print(f"{n}: 共{len(mine)}次 近10均分={avg} 趋势={trend} 标记={mark} "
              f"最近={last['total']}({last['task']})")

def selftest():
    fd, path = tempfile.mkstemp(suffix=".jsonl"); os.close(fd)
    class A: pass
    def rec(emp, comp, qual, tools, stab, zero=False, timeout=False):
        a = A(); a.employee, a.model, a.task = emp, "test-model", "selftest"
        a.completion, a.quality, a.tools, a.stability = comp, qual, tools, stab
        a.minutes, a.zero, a.timeout, a.source = 5, zero, timeout, "test"
        record(a, path)
    # 好员工：10次高分
    for _ in range(10): rec("Good", 100, 90, 90, 100)
    # 差员工：10次低分 -> 停用观察
    for _ in range(10): rec("Bad", 30, 30, 30, 30)
    # 中员工：均分 50 -> 降级
    for _ in range(10): rec("Mid", 50, 50, 50, 50)
    # 连续3次零产出 -> 直接停用（哪怕之前高分）
    for _ in range(5): rec("Streak", 100, 100, 100, 100)
    for _ in range(3): rec("Streak", 0, 0, 0, 0, zero=True)
    # 近10窗口：前10次差、后10次好 -> 只看近10，正常
    for _ in range(10): rec("Recovered", 10, 10, 10, 10)
    for _ in range(10): rec("Recovered", 90, 90, 90, 90)
    rows = load(path)
    expect = {"Good": "正常", "Bad": "停用观察", "Mid": "降级",
              "Streak": "停用观察", "Recovered": "正常"}
    ok = True
    for n, want in expect.items():
        mark, avg, trend = flag([r for r in rows if r["employee"] == n])
        got = mark.split("（")[0]
        status = "OK" if got == want else "FAIL"
        if got != want: ok = False
        print(f"selftest {n}: avg10={avg} trend={trend} flag={mark} expect={want} {status}")
    report(path=path)
    os.unlink(path)
    print("selftest", "ALL PASS" if ok else "FAILED")
    return 0 if ok else 1

def main():
    p = argparse.ArgumentParser(description="员工打分")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--employee", required=True); r.add_argument("--model", default="")
    r.add_argument("--task", required=True)
    for k in ("completion", "quality", "tools", "stability"):
        r.add_argument(f"--{k}", type=float, required=True)
    r.add_argument("--minutes", type=float, default=0)
    r.add_argument("--zero", action="store_true"); r.add_argument("--timeout", action="store_true")
    r.add_argument("--source", default="real")
    rp = sub.add_parser("report"); rp.add_argument("--employee", default=None)
    sub.add_parser("selftest")
    a = p.parse_args()
    if a.cmd == "record": record(a)
    elif a.cmd == "report": report(a.employee)
    elif a.cmd == "selftest": sys.exit(selftest())

if __name__ == "__main__":
    main()
