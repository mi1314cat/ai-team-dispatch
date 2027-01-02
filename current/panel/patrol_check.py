#!/usr/bin/env python3
"""巡查 panel-data.json 一致性。用法: python3 patrol_check.py panel-data.json
退出码 1: 有 working 员工缺 owner=本人的 doing 卡 / 出现已结束人员 / done 卡标题撞 working 员工的 doing; 否则打印 OK。"""
import json, re, sys
from pathlib import Path

ENDED = ("已结束", "离职")
ENDED_RE = re.compile(r"停用(?!观察)")
SUPERVISORS = ("主管", "gm")

def main(path, events_path=None):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cards = data.get("cards", [])
    people = data.get("people", [])
    working = [p for p in people if p.get("state") == "working"]
    errors = []
    card_state = {c.get("id"): c.get("state") for c in cards if c.get("id")}
    for c in cards:
        if c.get("title"):
            card_state.setdefault(c.get("title"), c.get("state"))
        if c.get("ref"):
            card_state.setdefault(c.get("ref"), c.get("state"))

    for p in working:
        name = p.get("name", "")
        if name in SUPERVISORS:
            continue
        wires = data.get("wires", [])
        if not any(w.get("from") == name and card_state.get(w.get("card")) == "doing" for w in wires):
            errors.append(f"working 员工缺真实事件线(doing卡): {name}")

    for p in people:
        fields = [str(p.get("status", "")), str(p.get("state", ""))]
        if any(x in f for f in fields for x in ENDED) or any(ENDED_RE.search(f) for f in fields):
            errors.append(f"出现已结束人员: {p.get('name', '?')}")

    doing_titles = {p.get("doing", "") for p in working if p.get("doing")}
    for c in cards:
        if c.get("state") == "done" and c.get("title") in doing_titles:
            errors.append(f"done 卡标题撞 working 员工的 doing: {c.get('title')}")

    names = {p.get("name", "") for p in people}

    for w in data.get("wires", []):
        ref = w.get("card")
        state = card_state.get(ref)
        if state in ("done", "shelved"):
            errors.append(f"wire 指向已结束卡: {ref} ({state})")
        if w.get("flow") is True:
            age = w.get("age_min")
            if age is None:
                errors.append(f"flow=true 但缺 age_min: {w.get('from')}->{w.get('to')} {ref}")
            elif age > 30:
                errors.append(f"flow=true 但 age_min>30: {w.get('from')}->{w.get('to')} {ref} age={age}")
        for side in ("from", "to"):
            if w.get(side) not in names:
                errors.append(f"wire {side} 不在名册: {w.get(side)}")

    for p in working:
        if p.get("event_fresh") is not True:
            errors.append(f"working 员工 event_fresh!=true: {p.get('name', '?')}")

    # 未登记拦截:总账干中卡必须有真实事件线,事件不得过期(>4h无新事件)
    wires = data.get("wires", [])
    for c in cards:
        if c.get("state") != "doing":
            continue
        cw = [w for w in wires if w.get("card") in (c.get("id"), c.get("title"), c.get("ref"))]
        if not cw:
            errors.append(f"未登记拦截: 干中卡无真实事件登记 {c.get('id')} {c.get('title')}")
        else:
            ages = [w["age_min"] for w in cw if isinstance(w.get("age_min"), (int, float))]
            if ages and min(ages) > 240:
                errors.append(f"事件过期: 干中卡最新事件 {min(ages):.0f} 分钟前 {c.get('id')} {c.get('title')}")

    for e in data.get("errors", []):
        errors.append(f"数据源对账报错: {e}")

    if len(people) < 19:
        errors.append(f"people 席位不足 19: 实际 {len(people)}")

    if events_path:
        import os
        ep = Path(events_path)
        if ep.exists() and ep.stat().st_mtime > Path(path).stat().st_mtime + 1:
            errors.append("事件与面板不一致: events.jsonl 比 panel-data.json 新,面板未刷新")
        if ep.exists():
            wire_keys = {(w.get("from"), w.get("to"), w.get("card")) for w in wires}
            for line in ep.read_text(encoding="utf-8").splitlines():
                if not line.strip(): continue
                try: ev = json.loads(line)
                except Exception: continue
                if ev.get("action") == "完成": continue
                ref = ev.get("card")
                if card_state.get(ref) == "doing" and (ev.get("actor"), ev.get("target"), ref) not in wire_keys:
                    # 同 from/to/card 去重后仍应有线;缺失即不一致
                    errors.append(f"事件与面板不一致: 事件 {ev.get('actor')}->{ev.get('target')} {ref} 无对应线")
    if errors:
        for e in errors:
            print(e)
        return 1
    print("OK")
    return 0

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        print("用法: python3 patrol_check.py panel-data.json [events.jsonl]")
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) == 3 else None))
