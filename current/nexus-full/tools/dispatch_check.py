#!/usr/bin/env python3
"""调度室 调度自检：输入 get_state 导出的 JSON，报调度维护问题。

用法: python3 dispatch_check.py <state.json> [--stale-minutes 30]
退出码: 0=无问题 1=有问题 2=用法/读取错误
兼容 camelCase/snake_case 字段与 {"data": {...}} 包装。
"""
import json
import sys
from datetime import datetime, timezone

GM_NAMES = {"总管", "总经理", "主 Muse", "主Claude", "coordinator"}
EXTERNAL_HINTS = ("external", "api", "employee", "worker")  # 按你的名册改
ACTIVE = {"ready", "running", "review", "blocked"}
STANDBY = {"standby", "待命", "idle", "off", "offline", "离线", ""}


def get(d, *keys, default=None):
    for k in keys:
        if isinstance(d, dict) and d.get(k) not in (None, ""):
            return d[k]
    return default


def parse_ts(v):
    if not v:
        return None
    if isinstance(v, (int, float)):
        return datetime.fromtimestamp(v / 1000 if v > 1e12 else v, timezone.utc)
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    stale_min = 30
    for a in argv[1:]:
        if a.startswith("--stale-minutes="):
            stale_min = float(a.split("=", 1)[1])
    if any(a in ("-h", "--help") for a in argv[1:]):
        print(__doc__.strip())
        return 0
    if len(args) != 1:
        print(__doc__.strip())
        return 2
    try:
        with open(args[0], encoding="utf-8") as f:
            state = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"读取失败: {e}")
        return 2
    if isinstance(state, dict) and isinstance(state.get("data"), dict):
        state = state["data"]

    tasks = state.get("tasks") or []
    members = state.get("members") or []
    # 兼容面板状态: events=真实事件, pushConsumptions/push=派工消费记录
    activities = state.get("activities") or state.get("events") or []
    dispatches = state.get("dispatches") or state.get("pushConsumptions") or state.get("push") or []
    if not dispatches:  # 面板模式: assign 事件即派工记录
        dispatches = [a for a in activities if isinstance(a, dict) and a.get("kind") == "assign"]
    now = datetime.now(timezone.utc)
    issues = []

    def code(t):
        return get(t, "code", "taskCode", "task_code", "id", default="?")

    def state_of(t):
        return str(get(t, "state", "status", default="")).lower()

    live = [t for t in tasks if not t.get("archived")
            and state_of(t) not in ("archived", "cancelled", "done")]
    running = [t for t in live if state_of(t) == "running"]
    review = [t for t in live if state_of(t) == "review"]
    ready = [t for t in live if state_of(t) == "ready"]
    backlog = [t for t in live if state_of(t) == "backlog"]

    # 心跳索引: taskCode/memberId -> 最新时间
    hb_by_task, hb_by_member = {}, {}
    for a in activities:
        ts = parse_ts(get(a, "heartbeatAt", "heartbeat_at", "createdAt", "updatedAt"))
        if not ts:
            continue
        for key, idx in ((get(a, "taskCode", "task_code", "taskId", "task_id"), hb_by_task),
                         (get(a, "memberId", "member_id", "member"), hb_by_member)):
            if key and (key not in idx or ts > idx[key]):
                idx[key] = ts
    for m in members:
        ts = parse_ts(get(m, "heartbeatAt", "heartbeat_at"))
        mid = get(m, "memberId", "member_id", "displayName", "name")
        if ts and mid and (mid not in hb_by_member or ts > hb_by_member[mid]):
            hb_by_member[mid] = ts

    def fresh(ts):
        return ts is not None and (now - ts).total_seconds() <= stale_min * 60

    # 1. running 卡无新鲜心跳
    for t in running:
        owner = get(t, "owner", "ownerId", "owner_id", default="")
        if not (fresh(hb_by_task.get(code(t))) or fresh(hb_by_task.get(t.get("id")))
                or fresh(hb_by_member.get(owner))):
            issues.append(f"[无心跳] {code(t)} running 但无 {stale_min:g} 分钟内活动登记"
                          f"（owner={owner or '?'}）→ 调度室看不见人在干活，先 heartbeat")

    # 2. backlog 卡已有 claimedResult/progress（陈旧状态）
    for t in backlog:
        claimed = get(t, "claimedResult", "claimed_result")
        progress = get(t, "progress", default=0) or 0
        if claimed or (isinstance(progress, (int, float)) and progress > 0):
            issues.append(f"[陈旧] {code(t)} 停在 backlog 却已有 claimedResult/progress={progress}"
                          " → 状态没维护，move_task 到真实状态")

    # 3. 复杂卡 owner=总经理且无子卡（包办嫌疑）
    parent_ids = {get(t, "parentId", "parent_id") for t in tasks} - {None, ""}
    for t in live:
        owner = str(get(t, "owner", "ownerId", "owner_id", default=""))
        is_child = bool(get(t, "parentId", "parent_id"))
        has_children = t.get("id") in parent_ids or code(t) in parent_ids
        complex_signal = (state_of(t) in ACTIVE
                          or len(str(get(t, "acceptance", default=""))) > 40
                          or bool(get(t, "deliverable")))
        if owner in GM_NAMES and not is_child and not has_children and complex_signal:
            issues.append(f"[包办嫌疑] {code(t)} owner=总经理且无子卡 → 拆子卡派真执行者，"
                          "或在卡上记亲自执行理由")

    # 4/5. WIP: review>2, ready<3
    if len(review) > 2:
        issues.append(f"[WIP] review {len(review)} 张 >2（{', '.join(map(code, review))}）"
                      " → 先验收后派新")
    if len(ready) < 3:
        issues.append(f"[WIP] Ready 仅 {len(ready)} 张 <3 → 当轮拆分补齐，无合格候选明说收口")

    # 6. 成员全 standby 但有 running 卡
    if running and members:
        states = {str(get(m, "memberState", "member_state", "state", "status",
                           default="")).lower() for m in members}
        if states <= STANDBY:
            issues.append(f"[状态脱节] 成员全 standby 却有 {len(running)} 张 running 卡"
                          " → update_member_status + heartbeat 同步真实状态")

    # 7. dispatches 为空但有外部员工名册
    external = [m for m in members
                if any(h in str(get(m, "memberId", "member_id", "displayName", "name",
                                    "slotId", "slot", "dept", default="")).lower()
                       for h in EXTERNAL_HINTS)
                and str(get(m, "accessStatus", "status", default="")).lower()
                not in ("unconfigured", "disabled")]
    if external and not dispatches:
        names = ", ".join(str(get(m, "displayName", "name", "memberId", default="?"))
                          for m in external)
        issues.append(f"[外部员工未用] 名册有外部员工（{names}）但 dispatches 为空"
                      " → 派工走 dispatch_task 留工单，别只在汇报里提名")

    print(f"调度自检: tasks={len(tasks)} live={len(live)} running={len(running)} "
          f"review={len(review)} ready={len(ready)} backlog={len(backlog)} "
          f"members={len(members)} activities={len(activities)} dispatches={len(dispatches)}")
    if issues:
        print(f"发现 {len(issues)} 个问题:")
        for i in issues:
            print(" -", i)
        return 1
    print("无问题 ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
