#!/usr/bin/env python3
"""总账+打分+指定表 -> panel-data.json。零依赖。
用法: python3 gen_panel_data.py [数据目录] [输出]
数据目录默认上级(装好的 ai-team 目录,含 LEDGER.md/scores.jsonl/TRUSTED-MODELS.md);
找不到真实数据时生成示例数据(标 sample=true,页面明示演示,不演忙)。"""
import hashlib, json, re, sys, time
from datetime import datetime
from pathlib import Path
from collections import defaultdict

SECTIONS = {"干中": "doing", "等主人": "waiting", "等": "waiting",
            "搁置": "shelved", "已完成": "done", "常驻运行": "recurring"}
COLORS = ["#00bfff", "#b388ff", "#00e676", "#ffaa00", "#ff4081", "#ff6d00", "#00e5ff", "#e040fb"]

# 线型按动作映射(SPEC 2)
WIRE_STYLE = {"派活": "solid", "执行": "solid", "交回": "solid", "阻塞": "solid",
              "审查": "longdash", "等拍板": "longdash",
              "等复测": "dotdash",
              "顾问": "dotted", "巡检": "dotted",
              "联邦": "double"}
ACTIONS = set(WIRE_STYLE) | {"完成"}
FLOW_ACTIONS = {"派活", "执行", "交回", "审查", "联邦"}
WORK_ACTIONS = {"派活", "执行", "交回", "审查"}
FRESH_MIN = 30

# 标题关键词 -> (project, abbr);否则取标题前段(SPEC 4)
PROJECT_KEYS = [("HY2", "HY2", "HY2"), ("WARP", "WARP", "WARP"),
                ("工作流", "工作流", "WF"), ("调度", "调度", "DISP"),
                ("羊毛", "羊毛", "WOOL"), ("记忆", "记忆", "MEM"),
                ("调查", "调查", "INV"), ("内核", "内核", "KRNL")]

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
        mo = re.search(r"负责人[:：]\s*([^—，,；;]+)", body)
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

def parse_ts(ts):
    """ISO 或 epoch -> epoch 秒;解析失败返回 None(SPEC 1)。"""
    if isinstance(ts, (int, float)):
        return float(ts)
    if not isinstance(ts, str) or not ts.strip():
        return None
    s = ts.strip()
    try:
        return float(s)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None

def project_of(title):
    """从标题识别项目名与缩写,否则取标题前段(SPEC 4)。"""
    for kw, proj, abbr in PROJECT_KEYS:
        if kw in title:
            return proj, abbr
    head = re.split(r"[\s:：—–\-]+", title.strip())[0]
    head = head[:8] or title[:8] or "其他"
    return head, head[:4]

def project_color(project):
    """按项目名 md5 确定性取色,修 hash() 随机(SPEC 4)。"""
    h = hashlib.md5(project.encode("utf-8")).hexdigest()
    return COLORS[int(h, 16) % len(COLORS)]

def parse_events(text, errors, now):
    """解析 events.jsonl,返回 valid 事件列表(SPEC 1)。坏行进 errors。"""
    events, seen_keys = [], set()
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"events.jsonl 第{lineno}行不是合法 JSON")
            continue
        if not isinstance(ev, dict):
            errors.append(f"events.jsonl 第{lineno}行不是对象")
            continue
        if ev.get("valid", True) is False:
            continue
        if ev.get("action") not in ACTIONS:
            errors.append(f"events.jsonl 第{lineno}行未知 action: {ev.get('action')!r}")
            continue
        ts = parse_ts(ev.get("ts"))
        if ts is None:
            errors.append(f"events.jsonl 第{lineno}行 ts 无法解析: {ev.get('ts')!r}")
            continue
        key = (ev.get("actor"), ev.get("target"), ev.get("card"))
        ev2 = dict(ev)
        ev2["_ts"] = ts
        ev2["_age"] = max(0.0, (now - ts) / 60.0)
        # 同一 from/to/card 只保留最新一条(SPEC 2)
        if key in seen_keys:
            prev = next(e for e in events if (e.get("actor"), e.get("target"), e.get("card")) == key)
            if ts > prev["_ts"]:
                events[events.index(prev)] = ev2
        else:
            seen_keys.add(key)
            events.append(ev2)
    return events

def build(datadir):
    d = Path(datadir)
    ledger = next((d / n for n in ("LEDGER.md",) if (d / n).exists()), None)
    scores_f = d / "scores.jsonl"
    trusted_f = d / "TRUSTED-MODELS.md"
    events_f = d / "events.jsonl"
    if not ledger:
        return sample()
    cards = parse_ledger(ledger.read_text(encoding="utf-8"))
    board, _ = parse_scores(scores_f.read_text(encoding="utf-8")) if scores_f.exists() else ([], [])
    members = parse_trusted(trusted_f.read_text(encoding="utf-8")) if trusted_f.exists() else []
    # 员工名牌:指定表模型 + 打分榜合并;状态由卡推导,不演忙
    people = []
    seen = set()
    for i, m in enumerate(members):
        st=m.get("status","")
        if any(x in st for x in ("已结束","离职")) or re.search(r"停用(?!观察)",st):
            continue
        name = m["model"].split("（")[0].split("(")[0].strip() or m["vendor"]
        if name in seen: continue
        seen.add(name)
        score = next((b for b in board if b["model"] == m["model"] or b["employee"] in name), None)
        people.append({"name": name, "vendor": m["vendor"], "role": m["role"],
                       "color": COLORS[i % len(COLORS)], "avg10": score["avg10"] if score else None,
                       "mark": score["mark"] if score else "", "doing": "", "state": "idle"})
    first_doing = next((c for c in cards if c["state"] == "doing"), None)
    if first_doing:
        people.insert(0, {"name": "主管", "vendor": "Muse", "role": "拆活/派活/验收",
                           "color": "#b388ff", "avg10": None, "mark": "",
                           "doing": first_doing["title"], "state": "working"})
    else:
        people.insert(0, {"name": "主管", "vendor": "Muse", "role": "拆活/派活/验收",
                           "color": "#b388ff", "avg10": None, "mark": "",
                           "doing": "", "state": "idle"})
    errors = []
    # 项目/缩写/确定性颜色(SPEC 4)
    for c in cards:
        proj, abbr = project_of(c["title"])
        c["project"], c["abbr"] = proj, abbr
        c["color"] = project_color(proj)
    # 卡 owner/标题命中员工 -> 干中;等主人卡 -> 主管举手
    for c in cards:
        for p in people:
            if p["name"] == "主管":
                continue
            if c["state"] == "doing" and p["name"] and c["owner"] == p["name"]:
                p["state"], p["doing"], c["owner"] = "working", c["title"], p["name"]
    # events -> wires(SPEC 1,2,5)
    now = time.time()
    raw_events = events_f.read_text(encoding="utf-8") if events_f.exists() else ""
    events = parse_events(raw_events, errors, now) if raw_events else []
    names = {p["name"] for p in people} | {s[0] for s in FIXED_SEATS}
    card_by_title = {c["title"]: c for c in cards}
    card_by_ref = {}
    for c in cards:
        card_by_ref[c["id"]] = c
        card_by_ref[c["title"]] = c
        # 总账行内标注的真实卡号(如 （卡 HY2-UI）)可被事件引用
        for ref in re.findall(r"卡\s*([A-Za-z][A-Za-z0-9_-]*)", c.get("detail", "")):
            card_by_ref.setdefault(ref, c); c.setdefault("ref", ref)
    wires = []
    for ev in events:
        actor, target, cid = ev.get("actor"), ev.get("target"), ev.get("card")
        action = ev.get("action")
        card = card_by_ref.get(cid)
        if actor not in names:
            errors.append(f"事件 actor 不在名册: {actor} (card={cid})")
            continue
        if target not in names:
            errors.append(f"事件 target 不在名册: {target} (card={cid})")
            continue
        if card is None:
            errors.append(f"事件指向不存在的卡: {cid}")
            continue
        if action == "完成" or card["state"] in ("done", "shelved"):
            continue
        age = ev["_age"]
        flow = age <= FRESH_MIN and action in FLOW_ACTIONS
        ref = card.get("ref", card["id"])
        wires.append({"from": actor, "to": target, "card": ref,
                      "action": action, "label": f"{ref}·{action}",
                      "color": card["color"], "style": WIRE_STYLE.get(action, "solid"),
                      "flow": flow, "age_min": round(age, 1)})
    # 对账:doing 卡 owner 不在名册(SPEC 5)
    for c in cards:
        if c["state"] == "doing" and c["owner"] and c["owner"] not in names:
            errors.append(f"doing 卡 owner 不在名册: {c['owner']} (card={c['id']} {c['title']})")
    # people 新鲜度与状态(SPEC 2,5);心跳只证在线不证干活
    last_ev = {}
    for ev in events:
        a = ev.get("actor")
        if a in names:
            last_ev[a] = max(last_ev.get(a, 0.0), ev["_ts"])
    people=finish_seats(people,cards,events,now)
    return {"sample": False, "cards": cards, "people": people, "board": board,
            "wires": wires, "errors": errors,
            "counts": {s: sum(1 for c in cards if c["state"] == s) for s in ("doing", "waiting", "shelved", "done")}}

FIXED_SEATS=[("顾问·网页GPT","顾问","规划/挑错",0),("子代理","平台","平台工具活",1),("巡检","系统","巡检防假/核销",2),
 ("验收","系统","独立验收",2),("联邦访客","联邦","跨队协作",3),("访客座","访客","待入场",3)]
WORK_ACTIONS={"派活","执行","交回","审查"}
def finish_seats(people,cards,events,now):
    names={p["name"] for p in people}
    for p in people:
        p.setdefault("tier",0 if p["name"]=="主管" else 1)
        p.setdefault("seat","主管" if p["name"]=="主管" else "执行")
    for name,vendor,role,tier in FIXED_SEATS:
        if name not in names:
            people.append({"name":name,"vendor":vendor,"role":role,"color":"#64748b",
             "avg10":None,"mark":"","doing":"","state":"idle","tier":tier,"seat":vendor});names.add(name)
    n=1
    while len(people)<19:
        nm=f"执行槽位{n}·未配置";n+=1
        if nm in names: continue
        people.append({"name":nm,"vendor":"未配置","role":"占位灰显","color":"#475569",
         "avg10":None,"mark":"","doing":"","state":"idle","tier":3,"seat":"占位"});names.add(nm)
    card_by={c["id"]:c for c in cards};card_by.update({c["title"]:c for c in cards})
    for c in cards:
        for ref in re.findall(r"卡\s*([A-Za-z][A-Za-z0-9_-]*)", c.get("detail","")): card_by.setdefault(ref,c)
    last={};fresh_work={};fresh_block=set()
    for ev in events:
        a=ev.get("actor");ts=ev.get("_ts")
        if a in names and ts: last[a]=max(last.get(a,0),ts)
        card=card_by.get(ev.get("card"))
        if a in names and ev.get("_age",999)<=FRESH_MIN and card and card["state"]=="doing":
            if ev.get("action") in WORK_ACTIONS: fresh_work[a]=card["title"]
            if ev.get("action")=="阻塞": fresh_block.add(a)
    for p in people:
        ts=last.get(p["name"])
        p["heartbeat_age_min"]=round(max(0.0,(now-ts)/60.0),1) if ts else None
        p["event_fresh"]=bool(ts and (now-ts)/60.0<=FRESH_MIN)
        if p["name"] in fresh_block: p["state"]="blocked"
        elif p["name"] in fresh_work: p["state"],p["doing"]="working",fresh_work[p["name"]]
        elif p.get("doing"): p["state"],p["doing"]="standby",p["doing"].split("·卡面推断")[0]+"·卡面推断未实报"
        else: p["state"]="idle"
    people.sort(key=lambda p:(p["tier"],0 if p["name"]=="主管" else 1,p["name"]))
    return people

def sample():
    cards = [
        {"id": "C-001", "title": "示例:工位派活验证", "detail": "负责人:模型A — 沙箱真派一单验收", "state": "doing", "owner": "模型A", "color": COLORS[0]},
        {"id": "C-002", "title": "示例:等主人指定付费模型", "detail": "指定后派重活", "state": "waiting", "owner": "", "color": COLORS[3]},
        {"id": "C-003", "title": "示例:旧项目搁置", "detail": "不催不派活", "state": "shelved", "owner": "", "color": COLORS[5]},
        {"id": "C-004", "title": "示例:首派已交付", "detail": "产物验收打分归档", "state": "done", "owner": "模型B", "color": COLORS[2]},
    ]
    for c in cards:
        proj, abbr = project_of(c["title"])
        c["project"], c["abbr"] = proj, abbr
        c["color"] = project_color(proj)
    wires = [
        {"from": "主管", "to": "模型A", "card": "C-001", "action": "派活",
         "label": "C-001·派活", "color": cards[0]["color"], "style": "solid",
         "flow": True, "age_min": 3.0},
        {"from": "模型A", "to": "主管", "card": "C-001", "action": "审查",
         "label": "C-001·审查", "color": cards[0]["color"], "style": "longdash",
         "flow": False, "age_min": 45.0},
    ]
    errors = []
    people = [
        {"name": "主管", "vendor": "Muse", "role": "拆活/派活/验收/打分", "color": COLORS[1], "avg10": None, "mark": "", "doing": "示例:工位派活验证", "state": "working"},
        {"name": "模型A", "vendor": "厂商A", "role": "重活主力", "color": COLORS[0], "avg10": 86.0, "mark": "正常", "doing": "示例:工位派活验证", "state": "working"},
        {"name": "模型B", "vendor": "厂商A", "role": "跑量小活", "color": COLORS[2], "avg10": 52.0, "mark": "降级", "doing": "", "state": "idle"},
    ]
    board = [{"employee": "模型A", "model": "model-a", "avg10": 86.0, "count": 12, "mark": "正常", "last_task": "示例任务"},
             {"employee": "模型B", "model": "model-b", "avg10": 52.0, "count": 10, "mark": "降级", "last_task": "示例任务"}]
    now=time.time()
    sev=[{"actor":"主管","target":"模型A","card":"C-001","action":"派活","_ts":now-180,"_age":3.0},
         {"actor":"模型A","target":"主管","card":"C-001","action":"执行","_ts":now-120,"_age":2.0}]
    people=finish_seats(people,cards,sev,now)
    return {"sample": True, "cards": cards, "people": people, "board": board,
            "wires": wires, "errors": errors,
            "counts": {s: sum(1 for c in cards if c["state"] == s) for s in ("doing", "waiting", "shelved", "done")}}

if __name__ == "__main__":
    datadir = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent)
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent / "panel-data.json"
    data = build(datadir)
    out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"panel-data: cards={len(data['cards'])} people={len(data['people'])} board={len(data['board'])} sample={data['sample']} -> {out}")
