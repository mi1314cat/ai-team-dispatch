#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""派活配额检查器：统计派活日志中"放心员工"占比与玩具任务占比。

用法:
    python3 check_trusted_share.py <dispatch-log.jsonl> [--min-share 0.3] [--toy-chars 200] [--trusted employee-a,employee-b]

放心员工名单不写死：用 --trusted 传逗号分隔名单，或设环境变量
DISPATCH_TRUSTED_EMPLOYEES；都不给时用示例名 employee-a,employee-b。

日志为 JSONL，每行一个 JSON 对象，字段包括:
    employee / model / card / task_chars / ok / out

仅使用 Python 标准库。

退出码:
    0 -- 检查通过
    2 -- 检查未通过（打印警告）；或日志文件不存在/不可读；或无成功派活记录
"""

import argparse
import json
import os
import sys
from collections import Counter

# 放心员工名单：参数/环境变量传入，默认只是示例名，换成你自己的员工名
DEFAULT_TRUSTED = ("employee-a", "employee-b")
# 玩具任务占比上限（固定）
TOY_RATIO_LIMIT = 0.5


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="check_trusted_share.py",
        description="检查派活日志：放心员工成功占比与玩具任务占比是否达标。",
    )
    parser.add_argument("log", help="派活日志文件路径（JSONL，每行一个 JSON 对象）")
    parser.add_argument(
        "--min-share",
        type=float,
        default=0.3,
        help="放心员工成功占比下限，低于该值报警（默认 0.3）",
    )
    parser.add_argument(
        "--trusted",
        default=None,
        help="放心员工名单，逗号分隔；缺省读环境变量 DISPATCH_TRUSTED_EMPLOYEES，"
             "再缺省用示例名 employee-a,employee-b",
    )
    parser.add_argument(
        "--toy-chars",
        type=int,
        default=200,
        help="玩具任务判定阈值：task_chars 低于该值视为玩具任务（默认 200）",
    )
    args = parser.parse_args(argv)
    if not 0.0 <= args.min_share <= 1.0:
        parser.error("--min-share 必须在 [0, 1] 区间内")
    if args.toy_chars < 0:
        parser.error("--toy-chars 不能为负数")
    return args


def load_log(path):
    """逐行读取 JSONL 日志。

    返回 (records, bad_lines):
        records   -- 解析成功的 dict 记录列表
        bad_lines -- 无法解析（非法 JSON / 非 JSON 对象）的行数
    """
    if not os.path.isfile(path):
        print("错误: 日志文件不存在: %s" % path, file=sys.stderr)
        sys.exit(2)

    records = []
    bad_lines = 0
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue  # 忽略空行
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    bad_lines += 1
                    continue
                if isinstance(rec, dict):
                    records.append(rec)
                else:
                    bad_lines += 1
    except OSError as exc:
        print("错误: 无法读取日志文件 %s: %s" % (path, exc), file=sys.stderr)
        sys.exit(2)
    return records, bad_lines


def task_chars_of(rec):
    """取 task_chars；缺失或非数值按 0 处理（即会被算作玩具任务）。"""
    raw = rec.get("task_chars", 0)
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 0


def summarize(records, toy_chars, trusted=DEFAULT_TRUSTED):
    """统计成功派活数据。仅统计 ok 为真（成功）的记录。"""
    total = 0
    trusted = 0
    toy = 0
    per_emp = Counter()
    trusted_set = set(trusted)

    for rec in records:
        if not rec.get("ok"):
            continue
        total += 1
        emp = str(rec.get("employee", "未知"))
        per_emp[emp] += 1
        if emp in trusted_set:
            trusted += 1
        if task_chars_of(rec) < toy_chars:
            toy += 1

    return {"total": total, "trusted": trusted, "toy": toy, "per_emp": per_emp}


def pct(num, den):
    """返回百分比数值（0-100），den 为 0 时返回 0。"""
    return (num / den) * 100.0 if den else 0.0


def main(argv=None):
    args = parse_args(argv)
    raw_trusted = args.trusted or os.environ.get("DISPATCH_TRUSTED_EMPLOYEES", "")
    trusted = tuple(x.strip() for x in raw_trusted.split(",") if x.strip()) or DEFAULT_TRUSTED
    records, bad_lines = load_log(args.log)
    st = summarize(records, args.toy_chars, trusted)

    if bad_lines:
        print("注意: 跳过 %d 行无法解析或格式错误的日志。" % bad_lines, file=sys.stderr)

    if st["total"] == 0:
        print("错误: 未发现成功的派活记录（ok=true 的行数为 0），无法计算占比。",
              file=sys.stderr)
        sys.exit(2)

    trusted_frac = st["trusted"] / st["total"]
    toy_frac = st["toy"] / st["total"]

    print("===== 派活配额检查汇总 =====")
    print("日志文件: %s" % args.log)
    print("总成功派活数: %d" % st["total"])
    print("放心员工名单: %s" % ", ".join(trusted))
    print("放心员工成功数: %d (占比 %.1f%%)" % (st["trusted"], pct(st["trusted"], st["total"])))
    print("玩具任务数 (task_chars < %d): %d (占比 %.1f%%)"
          % (args.toy_chars, st["toy"], pct(st["toy"], st["total"])))
    print("各员工成功数:")
    if st["per_emp"]:
        trusted_set = set(trusted)
        for emp, cnt in sorted(st["per_emp"].items(), key=lambda kv: (-kv[1], kv[0])):
            tag = "（放心）" if emp in trusted_set else ""
            print("  - %s%s: %d" % (emp, tag, cnt))
    else:
        print("  （无）")

    warnings = []
    if trusted_frac < args.min_share:
        warnings.append("警告: 放心员工成功占比 %.1f%% 低于阈值 %.1f%% (--min-share %g)。"
                        % (trusted_frac * 100.0, args.min_share * 100.0, args.min_share))
    if toy_frac > TOY_RATIO_LIMIT:
        warnings.append("警告: 玩具任务占比 %.1f%% 超过上限 %.1f%%。"
                        % (toy_frac * 100.0, TOY_RATIO_LIMIT * 100.0))

    if warnings:
        for w in warnings:
            print(w)
        print("检查未通过，退出码 2。")
        sys.exit(2)

    print("检查通过，退出码 0。")
    sys.exit(0)


if __name__ == "__main__":
    main()
