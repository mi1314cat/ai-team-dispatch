#!/usr/bin/env python3
"""Advisor trigger: decide whether a task description should consult an advisor."""

import json
import re
import sys
from typing import Dict, List, Tuple


THRESHOLD = 3

# (label, pattern, weight)  -- positive planning signals
SIGNALS: List[Tuple[str, str, int]] = [
    ("新机制/新协议/新流程", r"新(机制|协议|流程)", 2),
    ("设计", r"设计|规划", 2),
    ("架构", r"架构", 2),
    ("选型", r"选型|选哪个|哪个更好", 2),
    ("方案对比", r"方案对比|对比", 2),
    ("协作", r"协作|协作方式", 2),
    ("重大决策/定版挑错", r"重大决策|决策|定版|挑错|评审", 2),
    ("疑难卡住", r"疑难|卡住|卡了|搞不定|不会", 2),
    ("主人想法需专业补全", r"怎么|如何|有没有更好|应该|方式", 1),
    ("影响面大", r"长期|团队|对外|不可逆|影响面|影响大", 2),
    ("不确定性高", r"可能|也许|不确定|大概|似乎", 1),
]

# (label, pattern, weight)  -- negative anti-signals
ANTI_SIGNALS: List[Tuple[str, str, int]] = [
    ("单步执行", r"单步|执行一下|跑一下|改个|修改一个|typo|错别字|小修", -3),
    ("查状态", r"查.*状态|状态|面板|进度查询", -2),
    ("简单问答", r"是什么|简单问答|解释一下|介绍一下", -1),
    ("已拍板照做", r"已拍板|照做|按之前|按原计划|直接做", -2),
]


def _match(text: str, patterns: List[Tuple[str, str, int]]) -> List[Tuple[str, int]]:
    hits = []
    for label, pattern, weight in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            hits.append((label, weight))
    return hits


def analyze(text: str) -> Dict:
    text = (text or "").strip()
    score = 0
    reasons: List[str] = []

    for label, weight in _match(text, SIGNALS):
        score += weight
        reasons.append(f"信号：{label}")

    for label, weight in _match(text, ANTI_SIGNALS):
        score += weight
        reasons.append(f"反信号：{label}")

    consult = score >= THRESHOLD

    if text:
        question_draft = (
            "背景：" + text + "\n"
            "约束：请结合现有系统、时间、资源与不可逆影响等限制。\n"
            "要什么：请给出方案对比、推荐选项、风险与下一步行动。"
        )
    else:
        question_draft = (
            "背景：（未提供任务描述）\n"
            "约束：请结合现有系统、时间、资源与不可逆影响等限制。\n"
            "要什么：请给出方案对比、推荐选项、风险与下一步行动。"
        )

    return {
        "consult": bool(consult),
        "score": int(score),
        "reasons": reasons,
        "question_draft": question_draft,
    }


EXAMPLES = [
    ("今晚协作方式", True),
    ("查面板状态", False),
    ("新协议设计", True),
    ("改个错别字", False),
    ("选型对比", True),
]


def run_self_test(verbose: bool = True) -> bool:
    all_ok = True
    results = []
    for text, expected in EXAMPLES:
        got = analyze(text)["consult"]
        ok = got == expected
        all_ok = all_ok and ok
        results.append((text, expected, got, ok))
        if verbose:
            print(json.dumps({"input": text, "expected": expected, "got": got, "pass": ok}, ensure_ascii=False))
    if verbose:
        print(json.dumps({"self_test": "PASS" if all_ok else "FAIL", "passed": sum(r[3] for r in results), "total": len(results)}, ensure_ascii=False))
    return all_ok


def _read_text_from_args(argv: List[str]) -> str:
    if "--text" in argv:
        idx = argv.index("--text")
        if idx + 1 < len(argv):
            return argv[idx + 1]
    # drop flags
    parts = [a for a in argv if not a.startswith("--")]
    return " ".join(parts).strip()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    test_flags = {"--self-test", "--test", "self-test", "test", "--selftest"}
    if any(a in test_flags for a in argv):
        return 0 if run_self_test(verbose=True) else 1

    text = _read_text_from_args(argv)
    if not text and not sys.stdin.isatty():
        text = sys.stdin.read().strip()

    if not text and not argv:
        # default: run self-test when invoked without input
        return 0 if run_self_test(verbose=True) else 1

    print(json.dumps(analyze(text), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
