#!/usr/bin/env python3
"""团队调度室面板：零依赖（Python 3 标准库）可独立运行的真代码。

启动：python3 src/panel/server.py --port 8765
状态：src/panel/data/state.json（首次自动种子；可用 --data 指定路径，测试隔离用）
真相源原则：卡/事件/心跳/巡检一处状态；前端线只由真实事件画；
心跳只证在线，工作中认事件；执行者不自验收；无审查 pass 不 done。
"""
import argparse, json, os, threading
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
LOCK = threading.Lock()
DATA_PATH = ROOT / "data" / "state.json"

SEED_MEMBERS = [
    {"id": "owner", "name": "老板", "tier": 0, "role": "owner", "note": "拍板"},
    {"id": "gm", "name": "总经理", "tier": 1, "role": "gm", "note": "拆解派活验收"},
    {"id": "advisor", "name": "顾问", "tier": 2, "role": "advisor", "note": "规划挑错"},
    {"id": "reviewer", "name": "审查验收", "tier": 2, "role": "review", "note": "独立验收"},
    {"id": "federation", "name": "联邦协作者", "tier": 2, "role": "federation",
     "peerOf": "gm", "note": "平级侧栏"},
    {"id": "executor", "name": "执行子代理", "tier": 3, "role": "executor", "note": "有界执行"},
    {"id": "api-employee", "name": "API员工", "tier": 3, "role": "api_employee", "note": "模型员工池"},
    {"id": "patrol", "name": "巡检运营", "tier": 3, "role": "ops", "note": "超时催办"},
]
TRANSITIONS = {
    "backlog": {"ready", "blocked", "archived"},
    "ready": {"running", "blocked", "backlog"},
    "running": {"review", "blocked"},
    "review": {"done", "running", "blocked"},
    "blocked": {"backlog", "ready", "running", "review"},
    "done": {"running"},
    "archived": set(),
}
SEGMENTS = ["received", "accepted", "progress", "delivered", "reviewed"]
SEGMENT_LABEL = {"received": "收到", "accepted": "接单", "progress": "进度",
                 "delivered": "交回", "reviewed": "审核"}


def now_iso(dt=None):
    return (dt or datetime.now(timezone.utc)).isoformat().replace("+00:00", "Z")


def parse(t):
    if not t:
        return None
    try:
        return datetime.fromisoformat(str(t).replace("Z", "+00:00"))
    except ValueError:
        return None


def seed():
    return {"members": [dict(m) for m in SEED_MEMBERS], "tasks": [], "events": [],
            "sessions": {}, "pushes": [], "consumptions": [], "orders": [],
            "seq": {"task": 0, "event": 0, "push": 0, "order": 0},
            "lastPatrol": None}


def load():
    if DATA_PATH.exists():
        try:
            return json.loads(DATA_PATH.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            pass
    st = seed()
    save(st)
    return st


def save(st):
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA_PATH)


def member(st, mid):
    return next((m for m in st["members"] if m["id"] == mid), None)


def task(st, tid):
    return next((t for t in st["tasks"] if str(t["id"]) == str(tid)), None)


def add_event(st, kind, actor=None, target=None, task_id=None, note="", at=None):
    st["seq"]["event"] += 1
    ev = {"id": st["seq"]["event"], "kind": kind, "actor": actor, "target": target,
          "taskId": task_id, "note": note, "at": at or now_iso()}
    st["events"].append(ev)
    return ev


class ApiError(Exception):
    def __init__(self, msg, code=400):
        super().__init__(msg)
        self.code = code


def derived_state(st, at=None):
    """成员状态三维投影：心跳证在线，事件证工作中，超30分钟无事件标陈旧。"""
    at = at or datetime.now(timezone.utc)
    members = []
    for m in st["members"]:
        last_ev = max((parse(e["at"]) for e in st["events"]
                       if e.get("actor") == m["id"] and parse(e["at"])), default=None)
        beats = [parse(s.get("heartbeatAt")) for s in st["sessions"].values()
                 if s.get("memberId") == m["id"] and parse(s.get("heartbeatAt"))]
        last_beat = max(beats, default=None)
        fresh_ev = last_ev and (at - last_ev) <= timedelta(minutes=30)
        fresh_beat = last_beat and (at - last_beat) <= timedelta(minutes=30)
        if fresh_ev:
            status = "工作中"
        elif fresh_beat:
            status = "在线"
        elif last_ev or last_beat:
            status = "陈旧·未确认"
        else:
            status = "离线·未实报"
        cur = next((t["id"] for t in st["tasks"]
                    if t.get("executor") == m["id"] and t["status"] in ("ready", "running")), None)
        members.append({**m, "status": status, "currentCardId": cur,
                        "lastEventAt": now_iso(last_ev) if last_ev else None,
                        "heartbeatAt": now_iso(last_beat) if last_beat else None})
    today = at.date().isoformat()
    tasks = st["tasks"]
    metrics = {
        "now": {s: sum(1 for t in tasks if t["status"] == s)
                for s in ("backlog", "ready", "running", "review", "blocked", "done")},
        "today": {"done": sum(1 for t in tasks if t["status"] == "done"
                              and str(t.get("doneAt", "")).startswith(today)),
                  "events": sum(1 for e in st["events"] if str(e["at"]).startswith(today)),
                  "patrols": sum(1 for e in st["events"] if e["kind"] == "patrol"
                                 and str(e["at"]).startswith(today))},
    }
    orders = []
    for o in st["orders"]:
        done_segs = [s["segment"] for s in o["segments"]]
        if "reviewed" in done_segs:
            disp = "已完成"
        elif "delivered" in done_segs:
            disp = "待审核"
        elif "accepted" in done_segs:
            disp = "进行中"
        else:
            disp = "待接单"  # 无接单回执不显示进行中
        orders.append({**o, "displayStatus": disp})
    return {"members": members, "tasks": tasks, "events": st["events"][-100:],
            "pushes": st["pushes"], "consumptions": st["consumptions"],
            "orders": orders, "metrics": metrics, "lastPatrol": st["lastPatrol"],
            "pendingPush": sum(1 for p in st["pushes"] if p["status"] == "pending")}


# ---------- 业务动作（全部真落状态 + 登记事件） ----------

def create_task(st, body):
    title = (body.get("title") or "").strip()
    if not title:
        raise ApiError("title 必填")
    owner, reviewer = body.get("owner"), body.get("reviewer")
    if owner and reviewer and owner == reviewer:
        raise ApiError("owner 与 reviewer 不能是同一人（执行者不自验收）")
    status = body.get("status", "backlog")
    if status not in ("backlog", "ready"):
        raise ApiError("建卡只能进 backlog 或 ready")
    t = {"id": st["seq"]["task"] + 1, "title": title, "status": "backlog",
         "owner": owner, "reviewer": reviewer, "executor": body.get("executor"),
         "ballHolder": body.get("executor") or owner,
         "acceptance": body.get("acceptance", ""), "scope": body.get("scope", ""),
         "project": body.get("project", "默认项目"),
         "priority": body.get("priority", "normal"), "evidence": body.get("evidence", ""),
         "reviewPass": False, "escalated": False,
         "createdAt": now_iso(), "updatedAt": now_iso(), "doneAt": None}
    if status == "ready":
        check_ready(t)
        t["status"] = "ready"
    st["seq"]["task"] = t["id"]
    st["tasks"].append(t)
    add_event(st, "create", actor=body.get("actor", "gm"), target=owner,
              task_id=t["id"], note=f"建卡 #{t['id']} {title}")
    return t


def check_ready(t):
    missing = [k for k in ("acceptance", "owner", "reviewer") if not t.get(k)]
    if missing:
        raise ApiError(f"进 ready 必填：{', '.join(missing)}")
    if t["owner"] == t["reviewer"]:
        raise ApiError("owner 与 reviewer 不能是同一人")


def move_task(st, tid, body):
    t = task(st, tid)
    if not t:
        raise ApiError("卡不存在", 404)
    to, actor = body.get("to"), body.get("actor")
    if to not in TRANSITIONS.get(t["status"], set()):
        raise ApiError(f"非法流转 {t['status']} → {to}")
    for k in ("acceptance", "owner", "reviewer", "evidence"):
        if body.get(k):
            t[k] = body[k]
    if body.get("reviewPass") is not None:
        t["reviewPass"] = bool(body["reviewPass"])
    if to == "ready":
        check_ready(t)
    if to == "running" and t["status"] != "done" and not (t.get("executor") or t.get("owner")):
        raise ApiError("进 running 须先 assign 执行者")
    if to == "running" and t["status"] == "done" and not body.get("reason"):
        raise ApiError("done 重开须写 reason")
    if to == "review" and not t.get("evidence"):
        raise ApiError("进 review 须附证据 evidence")
    if to == "done":
        if not t.get("evidence"):
            raise ApiError("done 须有证据")
        if not t.get("reviewPass"):
            raise ApiError("无审查 pass 不 done")
        if not actor:
            raise ApiError("done 须写验收人 actor")
        if actor in (t.get("executor"), t.get("owner")):
            raise ApiError("执行者不自验收")
        if t.get("reviewer") and actor != t["reviewer"]:
            raise ApiError("须由 reviewer 验收")
    if to == "blocked":
        t["blockedFrom"] = t["status"]
        t["blockedReason"] = body.get("reason", "")
    t["status"] = to
    t["updatedAt"] = now_iso()
    if to == "done":
        t["doneAt"] = now_iso()
        t["ballHolder"] = t.get("reviewer")
    elif to == "review":
        t["ballHolder"] = t.get("reviewer")
    elif to == "running":
        t["ballHolder"] = t.get("executor") or t.get("owner")
    add_event(st, "move", actor=actor or "gm", target=t.get("ballHolder"),
              task_id=t["id"], note=f"#{t['id']} → {to}")
    return t


def review_task(st, tid, body):
    t = task(st, tid)
    if not t:
        raise ApiError("卡不存在", 404)
    actor = body.get("actor")
    if actor in (t.get("executor"), t.get("owner")):
        raise ApiError("执行者不自验收")
    t["reviewPass"] = bool(body.get("pass"))
    if body.get("evidence"):
        t["evidence"] = body["evidence"]
    t["updatedAt"] = now_iso()
    add_event(st, "review", actor=actor, target=t.get("executor"), task_id=t["id"],
              note=f"#{t['id']} 审查 {'pass' if t['reviewPass'] else 'fail'} {body.get('note','')}")
    return t


def assign_task(st, tid, body):
    t = task(st, tid)
    if not t:
        raise ApiError("卡不存在", 404)
    executor = body.get("executor")
    if not executor or not member(st, executor):
        raise ApiError("executor 须是名册成员")
    t["executor"] = executor
    t["ballHolder"] = executor  # 球随执行者
    t["updatedAt"] = now_iso()
    add_event(st, "assign", actor=body.get("actor", "gm"), target=executor,
              task_id=t["id"], note=f"指派 #{t['id']} → {executor}，球随执行者")
    return t


def run_patrol(st, body):
    """巡检：查停滞/Ready未开工/review积压，生成 wake/assign/escalate/gate_red push。"""
    at = parse(body.get("now")) or datetime.now(timezone.utc)
    threshold = float(body.get("thresholdMinutes", 30))
    created = []

    def push(kind, t, target, reason):
        if any(p["status"] == "pending" and p["kind"] == kind
               and p.get("taskId") == (t["id"] if t else None) for p in st["pushes"]):
            return
        st["seq"]["push"] += 1
        p = {"id": st["seq"]["push"], "kind": kind, "taskId": t["id"] if t else None,
             "target": target, "reason": reason, "status": "pending",
             "createdAt": now_iso(at), "trigger": body.get("trigger", "manual")}
        st["pushes"].append(p)
        created.append(p)

    for t in st["tasks"]:
        age = (at - parse(t["updatedAt"])).total_seconds() / 60 if parse(t["updatedAt"]) else 999
        if t["status"] == "ready" and age > threshold:
            push("assign" if not t.get("executor") else "wake", t,
                 t.get("executor") or t.get("ballHolder"), f"Ready {age:.0f}分钟未开工")
        if t["status"] == "running" and age > threshold:
            push("wake", t, t.get("ballHolder"), f"Running {age:.0f}分钟无事件")
            if age > threshold * 2:
                push("escalate", t, "gm", f"Running {age:.0f}分钟超时升级")
        if t["status"] == "review" and age > threshold:
            push("wake", t, t.get("reviewer"), f"Review {age:.0f}分钟无人验收")
    if sum(1 for t in st["tasks"] if t["status"] == "review") > 2:
        push("escalate", None, "gm", "review 积压超过 2，先验收后派新")
    if st["tasks"] and not any(t["status"] == "done" for t in st["tasks"]):
        push("gate_red", None, "gm", "0完成，时效门禁红，不许全绿")
    st["lastPatrol"] = {"at": now_iso(at), "checked": len(st["tasks"]),
                        "created": len(created), "trigger": body.get("trigger", "manual")}
    add_event(st, "patrol", actor="patrol", note=f"巡检 {len(st['tasks'])} 卡，生成 {len(created)} 条 push",
              at=now_iso(at))
    return {"created": created, "pending": [p for p in st["pushes"] if p["status"] == "pending"]}


def consume_push(st, body):
    """逐条消费 push：assign 真落卡、escalate 升级、重复消费不重执，记录触发来源。"""
    trigger = body.get("trigger", "manual")
    if trigger not in ("cron", "manual"):
        raise ApiError("trigger 只能是 cron 或 manual")
    wanted = body.get("pushId")
    results = []
    for p in st["pushes"]:
        if wanted and str(p["id"]) != str(wanted):
            continue
        if p["status"] != "pending":
            results.append({"pushId": p["id"], "skipped": True, "reason": "已消费，不重执"})
            continue
        t = task(st, p["taskId"]) if p.get("taskId") else None
        if p["kind"] == "assign" and t:
            executor = p.get("target") if member(st, p.get("target") or "") else None
            if not executor:
                executor = next((m["id"] for m in st["members"] if m["tier"] == 3
                                 and m["role"] in ("api_employee", "executor")), "executor")
            assign_task(st, t["id"], {"executor": executor, "actor": "patrol"})
            result = f"assign 真落卡 #{t['id']} → {executor}"
        elif p["kind"] == "escalate":
            if t:
                t["escalated"] = True
                t["priority"] = "urgent"
                t["updatedAt"] = now_iso()
            add_event(st, "escalate", actor="patrol", target="gm",
                      task_id=t["id"] if t else None, note=f"升级：{p['reason']}")
            result = "已升级总经理"
        elif p["kind"] == "wake":
            add_event(st, "wake", actor="patrol", target=p.get("target"),
                      task_id=t["id"] if t else None, note=f"唤醒持球方：{p['reason']}")
            result = f"已唤醒 {p.get('target')}"
        else:  # gate_red
            add_event(st, "gate_red", actor="patrol", target="gm", note=p["reason"])
            result = "门禁红已登记"
        p["status"] = "done"
        rec = {"pushId": p["id"], "kind": p["kind"], "taskId": p.get("taskId"),
               "trigger": trigger, "result": result, "at": now_iso()}
        st["consumptions"].append(rec)
        results.append(rec)
    return {"consumed": results}


def create_order(st, body):
    if not (body.get("title") or "").strip():
        raise ApiError("title 必填")
    o = {"id": st["seq"]["order"] + 1, "title": body["title"],
         "fromTeam": body.get("fromTeam", "本队"), "toTeam": body.get("toTeam", "联邦队"),
         "ballHolder": body.get("ballHolder", "federation"),
         "deadline": body.get("deadline"), "segments": [], "createdAt": now_iso()}
    st["seq"]["order"] = o["id"]
    st["orders"].append(o)
    add_event(st, "order", actor="gm", target=o["ballHolder"], note=f"联邦工单 #{o['id']} {o['title']}")
    return o


def order_segment(st, oid, body):
    o = next((x for x in st["orders"] if str(x["id"]) == str(oid)), None)
    if not o:
        raise ApiError("工单不存在", 404)
    seg = body.get("segment")
    if seg not in SEGMENTS:
        raise ApiError(f"segment 只能是 {SEGMENTS}")
    done = [s["segment"] for s in o["segments"]]
    idx = SEGMENTS.index(seg)
    if seg != "progress" and seg in done:
        raise ApiError(f"{SEGMENT_LABEL[seg]}回执已存在")
    if idx > 0 and SEGMENTS[idx - 1] not in done and seg != "progress":
        raise ApiError(f"须先有「{SEGMENT_LABEL[SEGMENTS[idx-1]]}」回执")
    if seg == "progress" and "accepted" not in done:
        raise ApiError("无接单回执不能报进度（不显示进行中）")
    if body.get("ballHolder"):
        o["ballHolder"] = body["ballHolder"]
    o["segments"].append({"segment": seg, "label": SEGMENT_LABEL[seg],
                          "actor": body.get("actor"), "note": body.get("note", ""),
                          "ballHolder": o["ballHolder"], "at": now_iso()})
    add_event(st, "order_segment", actor=body.get("actor"), target=o["ballHolder"],
              note=f"工单 #{o['id']} {SEGMENT_LABEL[seg]}回执，球在 {o['ballHolder']}")
    return o


# ---------- HTTP ----------

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            raw = (ROOT / "index.html").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        elif path == "/api/state":
            with LOCK:
                self.send_json(derived_state(load()))
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self.send_json({"error": "JSON 无效"}, 400)
        parts = [p for p in path.split("/") if p]
        try:
            with LOCK:
                st = load()
                if parts == ["api", "tasks"]:
                    out = create_task(st, body)
                elif len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "move":
                    out = move_task(st, parts[2], body)
                elif len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "assign":
                    out = assign_task(st, parts[2], body)
                elif len(parts) == 4 and parts[:2] == ["api", "tasks"] and parts[3] == "review":
                    out = review_task(st, parts[2], body)
                elif len(parts) == 4 and parts[:2] == ["api", "sessions"] and parts[3] in ("heartbeat", "events"):
                    sid = parts[2]
                    sess = st["sessions"].setdefault(sid, {"id": sid, "memberId": body.get("memberId")})
                    if body.get("memberId"):
                        sess["memberId"] = body["memberId"]
                    at = body.get("now") or now_iso()
                    if parts[3] == "heartbeat":
                        sess["heartbeatAt"] = at
                        out = {"session": sess, "note": "心跳只证在线，工作中认事件"}
                    else:
                        sess["lastEventAt"] = at
                        out = add_event(st, body.get("type", "progress"), actor=sess.get("memberId"),
                                        target=body.get("target"), task_id=body.get("taskId"),
                                        note=body.get("note", ""), at=at)
                elif parts == ["api", "patrol", "run"]:
                    out = run_patrol(st, body)
                elif parts == ["api", "push", "consume"]:
                    out = consume_push(st, body)
                elif parts == ["api", "orders"]:
                    out = create_order(st, body)
                elif len(parts) == 4 and parts[:2] == ["api", "orders"] and parts[3] == "segments":
                    out = order_segment(st, parts[2], body)
                else:
                    raise ApiError("not found", 404)
                save(st)
            self.send_json(out)
        except ApiError as e:
            self.send_json({"error": str(e)}, e.code)


def main():
    global DATA_PATH
    ap = argparse.ArgumentParser(description="团队调度室面板（零依赖）")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--data", default=str(DATA_PATH), help="状态文件路径")
    args = ap.parse_args()
    DATA_PATH = Path(args.data)
    with LOCK:
        load()
    print(f"团队调度室面板 http://{args.host}:{args.port}  状态 {DATA_PATH}")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
