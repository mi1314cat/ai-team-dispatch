#!/usr/bin/env python3
"""调度面板过时卡判定器（纯标准库）。

读取一个 JSON 状态文件，输出疑似过时的调度卡。退出码：
  0 无疑似卡
  1 输入非法
  2 存在疑似卡
"""

import argparse
import json
import sys
from datetime import datetime, timezone


TERMINAL_STATUSES = {"done", "cancelled", "archived", "canceled"}


def _parse_dt(value):
    """把时间值解析为带时区的 datetime；空值返回 None。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    if not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if s[-1] in ("Z", "z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        raise ValueError("invalid timestamp: %r" % value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _is_nonempty(value):
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) > 0
    return bool(value)


def _norm_status(value):
    if value is None:
        return ""
    return str(value).strip().lower()


def _alive_is_false(value):
    if value is False:
        return True
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip().lower() in ("false", "0", "no", "off")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value == 0
    return False


def _validate(data):
    if not isinstance(data, dict):
        raise ValueError("top-level JSON must be an object")
    tasks = data.get("tasks", [])
    projects = data.get("projects", [])
    if not isinstance(tasks, list):
        raise ValueError("'tasks' must be an array")
    if not isinstance(projects, list):
        raise ValueError("'projects' must be an array")
    for t in tasks:
        if not isinstance(t, dict) or "id" not in t:
            raise ValueError("each task must be an object with 'id'")
    for p in projects:
        if not isinstance(p, dict) or "id" not in p:
            raise ValueError("each project must be an object with 'id'")
    return tasks, projects


def analyze(data, now=None, running_hours=2.0, todo_days=7.0):
    """分析状态数据，返回 {'suspected': [...], 'counts': {...}}。"""
    tasks, projects = _validate(data)

    if now is None and "now" in data:
        now = data.get("now")
    if now is None:
        now_dt = datetime.now(timezone.utc)
    elif isinstance(now, datetime):
        now_dt = now
        if now_dt.tzinfo is None:
            now_dt = now_dt.replace(tzinfo=timezone.utc)
    else:
        parsed = _parse_dt(now)
        now_dt = parsed if parsed is not None else datetime.now(timezone.utc)

    running_threshold = float(running_hours) * 3600.0
    todo_threshold = float(todo_days) * 86400.0

    projects_by_id = {p.get("id"): p for p in projects}

    suspected = []
    by_reason = {
        "project_completed": 0,
        "stale_running": 0,
        "owner_gone": 0,
        "old_todo": 0,
    }

    for task in tasks:
        tid = task.get("id")
        status = _norm_status(task.get("status"))
        project = projects_by_id.get(task.get("project"))
        project_completed = (
            project is not None and _is_nonempty(project.get("completed_at"))
        )

        reason = None
        age_ref = None

        if project_completed and status not in TERMINAL_STATUSES:
            reason = "project_completed"
            age_ref = (
                _parse_dt(project.get("completed_at"))
                or _parse_dt(task.get("updated_at"))
                or _parse_dt(task.get("last_event_at"))
            )
        elif status == "running":
            gone = _alive_is_false(task.get("owner_session_alive"))
            last_event = _parse_dt(task.get("last_event_at"))
            if gone:
                reason = "owner_gone"
                age_ref = last_event or _parse_dt(task.get("updated_at"))
            elif (
                last_event is not None
                and (now_dt - last_event).total_seconds() > running_threshold
            ):
                reason = "stale_running"
                age_ref = last_event
        elif status in ("backlog", "ready"):
            updated = _parse_dt(task.get("updated_at"))
            if updated is not None and (now_dt - updated).total_seconds() > todo_threshold:
                reason = "old_todo"
                age_ref = updated

        if reason is not None:
            if age_ref is not None:
                age_hours = (now_dt - age_ref).total_seconds() / 3600.0
            else:
                age_hours = 0.0
            suspected.append(
                {"id": tid, "reason": reason, "age_hours": round(age_hours, 2)}
            )
            by_reason[reason] = by_reason.get(reason, 0) + 1

    counts = {
        "total": len(suspected),
        "suspected": len(suspected),
        "project_completed": by_reason["project_completed"],
        "stale_running": by_reason["stale_running"],
        "owner_gone": by_reason["owner_gone"],
        "old_todo": by_reason["old_todo"],
        "by_reason": by_reason,
    }

    return {"suspected": suspected, "counts": counts}


def _read_input(path):
    if path is None or path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="调度面板过时卡判定器"
    )
    parser.add_argument("input", nargs="?", help="输入 JSON 状态文件路径")
    parser.add_argument("--input", "-i", dest="input_opt", help="输入 JSON 状态文件路径")
    parser.add_argument("--file", "-f", dest="file_opt", help="输入 JSON 状态文件路径")
    parser.add_argument("--now", help="注入当前时间（ISO8601 或时间戳）")
    parser.add_argument("--running-hours", type=float, default=2.0,
                        help="running 卡判定过时的小时阈值（默认 2）")
    parser.add_argument("--todo-days", type=float, default=7.0,
                        help="backlog/ready 卡判定过时的天数阈值（默认 7）")
    parser.add_argument("--output", "-o", help="把 JSON 结果写入文件")
    args = parser.parse_args(argv)

    input_path = args.input or args.input_opt or args.file_opt

    try:
        raw = _read_input(input_path)
        data = json.loads(raw)
        result = analyze(
            data,
            now=args.now,
            running_hours=args.running_hours,
            todo_days=args.todo_days,
        )
    except (OSError, ValueError, json.JSONDecodeError, TypeError) as exc:
        print("input error: %s" % exc, file=sys.stderr)
        return 1

    text = json.dumps(result, ensure_ascii=False, indent=2)
    print(text)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")

    return 2 if result["suspected"] else 0


if __name__ == "__main__":
    sys.exit(main())
