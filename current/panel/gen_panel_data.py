#!/usr/bin/env python3
"""总账+打分+指定表 -> panel-data.json。零依赖。
用法: python3 gen_panel_data.py [数据目录] [输出]
数据目录默认上级(装好的 ai-team 目录,含 LEDGER.md/scores.jsonl/TRUSTED-MODELS.md);
找不到真实数据时生成示例数据(标 sample=true,页面明示演示,不演忙)。"""
import json, re, sys
from pathlib import Path
from collections import defaultdict

SECTIONS = {"干中": "doing", "等主人": "waiting", "等": "waiting",
            "搁置": "shelved", "已完成": "done", "常驻运行": "recurring"}
COLORS = ["#38bdf8", "#a78bfa", "#34d399", "#fbbf24", "#f472b6", "#fb923c", "#22d3ee", "#e879f9"]

def parse_ledger(text):
    cards, state = [], None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("## "):
            head = line[3:].strip()
            state = next((v for k, v in SECTIONS.items() if head.startswith(k)), None)
            continue
        if not state or state == "recurring":
            continue
        m = re.match(r"^(?:\d+[.、]|[-*])\s*(.+)$", line)
        if not m or m.group(1).strip() in ("", "-"):
            continue
        body = m.group(1).strip()
        title = re.split(r"\s*[—–-]{1,2}\s*|\s*[:：]\s*", body, maxsplit=1)[0].strip()[:60]
        owner = ""
        mo = re.search(r"负责人[:：]\s*([^—\-，,；;]+)", body)
        if mo: owner = mo.group(1).strip()
        cards.append({"id": f"C-{len(cards)+1:03d}", "title": title, "detail": body,
                      "state": state, "owner": owner})
    return cards

def parse_scores(text):
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if line:
            try: rows.append(json.loads(line))
            except json.JSONDecodeError: pass
    by = defaultdict(list)
    for r in rows: by[r.get("employee", "?")].append(r)
    board = []
    for emp, rs in by.items():
        last = rs[-10:]
        avg = round(sum(r.get("total", 0) for r in last) / len(last), 1) if last else 0
        streak = 0
        for r in reversed(rs):
            if r.get("zero") or r.get("timeout"): streak += 1
            else: break
        mark = "停用观察" if avg < 40 or streak >= 3 else ("降级" if avg < 60 else "正常")
        board.append({"employee": emp, "model": rs[-1].get("model", ""), "avg10": avg,
                      "count": len(rs), "mark": mark, "last_task": rs[-1].get("task", "")})
    return sorted(board, key=lambda x: -x["avg10"]), rows

def parse_trusted(text):
    members, section = [], ""
    for line in text.splitlines():
        if line.startswith("## "): section = line[3:].strip(); continue
        if line.startswith("|") and "---" not in line and "厂商" not in line:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) >= 3 and cells[0] and "示例" not in cells[0]:
                members.append({"vendor": cells[0], "model": cells[1], "role": cells[2],
                                "status": cells[3] if len(cells) > 3 else "", "section": section})
    return members

def build(datadir):
    d = Path(datadir)
    ledger = next((d / n for n in ("LEDGER.md",) if (d / n).exists()), None)
    scores_f = d / "scores.jsonl"
    trusted_f = d / "TRUSTED-MODELS.md"
    if not ledger:
        return sample()
    cards = parse_ledger(ledger.read_text(encoding="utf-8"))
    board, _ = parse_scores(scores_f.read_text(encoding="utf-8")) if scores_f.exists() else ([], [])
    members = parse_trusted(trusted_f.read_text(encoding="utf-8")) if trusted_f.exists() else []
    # 员工名牌:指定表模型 + 打分榜合并;状态由卡推导,不演忙
    people = []
    seen = set()
    for i, m in enumerate(members):
        name = m["model"].split("（")[0].split("(")[0].strip() or m["vendor"]
        if name in seen: continue
        seen.add(name)
        score = next((b for b in board if b["model"] == m["model"] or b["employee"] in name), None)
        people.append({"name": name, "vendor": m["vendor"], "role": m["role"],
                       "color": COLORS[i % len(COLORS)], "avg10": score["avg10"] if score else None,
                       "mark": score["mark"] if score else "", "doing": "", "state": "idle"})
    # 卡 owner/标题命中员工 -> 干中;等主人卡 -> 主管举手
    for c in cards:
        c["color"] = COLORS[hash(c["title"]) % len(COLORS)]
        for p in people:
            if p["name"] and (p["name"] in c["owner"] or p["name"] in c["detail"]) and c["state"] == "doing":
                p["state"], p["doing"], c["owner"] = "working", c["title"], p["name"]
    return {"sample": False, "cards": cards, "people": people, "board": board,
            "counts": {s: sum(1 for c in cards if c["state"] == s) for s in ("doing", "waiting", "shelved", "done")}}

def sample():
    cards = [
        {"id": "C-001", "title": "示例:工位派活验证", "detail": "负责人:模型A — 沙箱真派一单验收", "state": "doing", "owner": "模型A", "color": COLORS[0]},
        {"id": "C-002", "title": "示例:等主人指定付费模型", "detail": "指定后派重活", "state": "waiting", "owner": "", "color": COLORS[3]},
        {"id": "C-003", "title": "示例:旧项目搁置", "detail": "不催不派活", "state": "shelved", "owner": "", "color": COLORS[5]},
        {"id": "C-004", "title": "示例:首派已交付", "detail": "产物验收打分归档", "state": "done", "owner": "模型B", "color": COLORS[2]},
    ]
    people = [
        {"name": "主管", "vendor": "Muse", "role": "拆活/派活/验收/打分", "color": COLORS[1], "avg10": None, "mark": "", "doing": "示例:工位派活验证", "state": "working"},
        {"name": "模型A", "vendor": "厂商A", "role": "重活主力", "color": COLORS[0], "avg10": 86.0, "mark": "正常", "doing": "示例:工位派活验证", "state": "working"},
        {"name": "模型B", "vendor": "厂商A", "role": "跑量小活", "color": COLORS[2], "avg10": 52.0, "mark": "降级", "doing": "", "state": "idle"},
    ]
    board = [{"employee": "模型A", "model": "model-a", "avg10": 86.0, "count": 12, "mark": "正常", "last_task": "示例任务"},
             {"employee": "模型B", "model": "model-b", "avg10": 52.0, "count": 10, "mark": "降级", "last_task": "示例任务"}]
    return {"sample": True, "cards": cards, "people": people, "board": board,
            "counts": {s: sum(1 for c in cards if c["state"] == s) for s in ("doing", "waiting", "shelved", "done")}}

if __name__ == "__main__":
    datadir = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "panel-data.json"
    data = build(datadir)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"panel-data: cards={len(data['cards'])} people={len(data['people'])} board={len(data['board'])} sample={data['sample']} -> {out}")
