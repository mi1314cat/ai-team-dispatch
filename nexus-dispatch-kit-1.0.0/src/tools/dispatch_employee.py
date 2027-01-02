#!/usr/bin/env python3
"""外部员工一键派活（通用版）：一条命令把小任务派给 OpenAI 兼容 API 员工。

⚠️ 适配点（开箱不自带任何账号/通道，须接你自己的）：
  本工具只认环境变量，不内置任何服务商地址与凭据：
    DISPATCH_API_BASE   OpenAI 兼容 base URL，如 https://api.example.com/v1
    DISPATCH_API_KEY    你的 API key（只从环境读，不进命令行/日志/产物）
    DISPATCH_MODEL      默认模型名（也可用 --model 覆盖）
  多员工：用不同 env 前缀跑多次，或改 EMPLOYEE_PRESETS 填你自己的
  base/model（key 仍走环境变量，禁止写进代码）。
  若你的平台有连接器/保险库代持凭据，把 call_employee() 换成平台的
  代持调用即可，其余工单/护栏逻辑不变。

用法：
  DISPATCH_API_BASE=... DISPATCH_API_KEY=... DISPATCH_MODEL=... \
  python3 src/tools/dispatch_employee.py --card T-001 \
    --task-file task.md --out out.md
  # 或 --task "审查这段代码：..."

边界：不建卡/不推进状态/不登记心跳，调用方先建子卡+running+心跳再跑，交回 move review 写证据；无工具循环，任务须自包含文本。
护栏：
- 任务文本疑似含密钥/token/密码样式直接拒绝派发（退出 2）。
- max_tokens 默认 8192，防推理模型 reasoning 吃空 content；
  content 为空判失败不假成功。
- 工单日志默认 src/tools/dispatch-log.jsonl：时间/模型/卡号/产物/用量
  （无数据写不明）/成败/耗时；不记任务原文，只记字数与 sha256 前 12 位。
- 数据边界：任务所需内容可给员工，密钥本身永不外给。
"""
import argparse, hashlib, json, os, re, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone
from pathlib import Path

# 适配点：可在此填你自己的员工预设（base_url/model 可写，key 禁止写这里）。
EMPLOYEE_PRESETS = {
    # "daily": {"base_url": "https://api.example.com/v1", "model": "your-model"},
}

SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_-]{16,}", r"ghp_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}",
    r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"(?i)(api[_-]?key|token|password|passwd|secret)\s*[:=]\s*\S{8,}",
]

def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

def write_log(log_path, record):
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def call_employee(base_url, api_key, model, task, max_tokens, timeout):
    """适配点：平台代持凭据时替换本函数；接口为 OpenAI chat/completions。"""
    payload = {"model": model,
               "messages": [{"role": "user", "content": task}],
               "max_tokens": max_tokens}
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions",
                                 data=json.dumps(payload).encode(), method="POST")
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:800]

def main():
    p = argparse.ArgumentParser(description="外部员工一键派活（OpenAI 兼容，env 通道）")
    p.add_argument("--employee", default="default", help="EMPLOYEE_PRESETS 中的预设名")
    p.add_argument("--model", default=None, help="覆盖默认模型")
    p.add_argument("--task", default=None, help="任务文本")
    p.add_argument("--task-file", default=None, help="任务文件路径")
    p.add_argument("--out", required=True, help="产物路径")
    p.add_argument("--card", default="未标卡", help="任务卡号，如 T-001")
    p.add_argument("--max-tokens", type=int, default=8192)
    p.add_argument("--timeout", type=int, default=300)
    p.add_argument("--log", default=str(Path(__file__).parent / "dispatch-log.jsonl"))
    args = p.parse_args()

    preset = EMPLOYEE_PRESETS.get(args.employee, {})
    base_url = preset.get("base_url") or os.environ.get("DISPATCH_API_BASE", "")
    api_key = os.environ.get("DISPATCH_API_KEY", "")
    model = args.model or preset.get("model") or os.environ.get("DISPATCH_MODEL", "")
    if not base_url or not api_key or not model:
        print("error: 未配置通道。设 DISPATCH_API_BASE / DISPATCH_API_KEY / "
              "DISPATCH_MODEL 环境变量，或在 EMPLOYEE_PRESETS 填 base/model"
              "（key 只走环境变量）。本工具不自带账号。", file=sys.stderr)
        return 2
    if bool(args.task) == bool(args.task_file):
        print("error: --task 与 --task-file 必须二选一", file=sys.stderr); return 2
    task = args.task if args.task else Path(args.task_file).expanduser().read_text(encoding="utf-8")
    if not task.strip():
        print("error: 任务为空", file=sys.stderr); return 2
    for pat in SECRET_PATTERNS:
        if re.search(pat, task):
            print("error: 任务文本疑似含密钥/token/密码，拒绝派发；先脱敏再派", file=sys.stderr)
            return 2

    out = Path(args.out).expanduser()
    log_path = Path(args.log).expanduser()
    record = {"time": now_iso(), "employee": args.employee, "model": model,
              "card": args.card, "out": str(out),
              "task_chars": len(task),
              "task_sha256_12": hashlib.sha256(task.encode()).hexdigest()[:12],
              "usage": "不明", "ok": False}
    t0 = time.time()
    try:
        status, resp = call_employee(base_url, api_key, model, task,
                                     args.max_tokens, args.timeout)
    except Exception as e:
        record.update({"seconds": round(time.time() - t0, 1),
                       "error": f"{type(e).__name__}: {e}"[:300]})
        write_log(log_path, record)
        print(f"FAIL {model} 卡 {args.card}：{record['error']}（已记日志）", file=sys.stderr)
        return 1
    record["seconds"] = round(time.time() - t0, 1)
    record["http"] = status
    if status != 200 or not isinstance(resp, dict):
        record["error"] = str(resp)[:300]
        write_log(log_path, record)
        print(f"FAIL {model} 卡 {args.card} HTTP {status}：{record['error']}（已记日志）",
              file=sys.stderr)
        return 1
    choice = (resp.get("choices") or [{}])[0]
    content = ((choice.get("message") or {}).get("content") or "").strip()
    record["returned_model"] = resp.get("model")
    record["finish_reason"] = choice.get("finish_reason")
    if resp.get("usage"):
        record["usage"] = resp["usage"]
    if not content:
        record["error"] = "content 为空（可能 reasoning 吃满 max_tokens），判失败"
        write_log(log_path, record)
        print(f"FAIL {model} 卡 {args.card}：{record['error']}（已记日志）", file=sys.stderr)
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"<!-- 工单：卡 {args.card}｜员工 {args.employee}｜模型 {record['returned_model'] or model}"
        f"｜{record['time']}｜用量 {json.dumps(record['usage'], ensure_ascii=False)}"
        f"｜待总管验收，执行者不自标 done -->\n\n{content}\n", encoding="utf-8")
    record["ok"] = True
    record["out_chars"] = len(content)
    write_log(log_path, record)
    print(f"OK 卡 {args.card} {record['returned_model'] or model} {record['seconds']}s "
          f"用量={json.dumps(record['usage'], ensure_ascii=False)} 产物={out} 日志={log_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
