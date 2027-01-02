# AI Team Dispatch — Implementation Details

This document is the implementation contract for `ai-team-dispatch`. A new implementer must be able to build a non-empty, auditable system from it without private context. All examples use generic roles (`dispatcher`, `worker`, `advisor`, `inspector`) and generic IDs.

> Implementation status: `panel/server.py` already implements the core loop in runnable code (four-tier panel, task state machine and gates, assign, review, heartbeat/events, patrol push consumption, federation five-segment receipts; run `python3 panel/server.py --port 8765`, test `python3 panel/test_panel.py`). The rest of this document remains the specification for fuller implementations; where code and spec differ, the spec is the target and the gap must be stated, not hidden.

## 0. Global Conventions

- IDs: opaque strings (`proj_...`, `mem_...`, `task_...`, `evt_...`).
- Time: ISO-8601 UTC in storage and API; UI may localize.
- State changes are only valid through the server actions in Section 2.
- Every state change writes one `Event` (Section 1.4) in the same transaction.
- Multi-entity updates in one action are atomic (all or none).
- Default page size: 50; max: 200.
- All list endpoints return `{ items, total, cursor }`.

### Fields

| Field | Type | Required | Notes |
|---|---|---:|---|
| `request_id` | string | yes | Client-generated idempotency key |
| `correlation_id` | string | no | Groups related actions |
| `actor_id` | string | yes | Authenticated member ID |
| `actor_role` | enum | yes | `dispatcher|worker|advisor|inspector|system` |

### Judgment

- An action without `request_id` is rejected (`400 INVALID_REQUEST`).
- Duplicate `request_id` within 24h returns the original result (`200`), not a duplicate write.
- Missing/invalid actor is rejected (`401/403`).

### Acceptance

- Replay the same request twice; database row counts do not increase.
- Every response includes `request_id` and `correlation_id`.

---

## 1. Data Model

### 1.1 Project

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `name` | string | yes | - | 1-120 chars |
| `color` | string | yes | `#64748B` | Hex used for all project lines |
| `status` | enum | yes | `active` | `active|paused|archived` |
| `priority` | enum | yes | `P2` | `P0|P1|P2|P3` |
| `owner_id` | string | yes | - | FK Member |
| `description` | string | no | `""` | |
| `created_at` | timestamp | yes | now | |
| `updated_at` | timestamp | yes | now | |
| `metadata` | json | no | `{}` | |

### Judgment

- Archived projects cannot receive new tasks or dispatches.
- `color` must be unique among active projects when possible; duplicate colors are allowed only if `metadata.color_override=true`.
- Deleting a project is forbidden; use `archived`.

### Acceptance

- Seed contains at least 2 active projects with distinct colors.
- Creating a task in an archived project returns `409 PROJECT_ARCHIVED`.
- Project color appears unchanged in API and UI.

### 1.2 Member

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `display_name` | string | yes | - | 1-80 chars |
| `role` | enum | yes | `worker` | `dispatcher|worker|advisor|inspector` |
| `status` | enum | yes | `offline` | `online|idle|offline` |
| `capacity` | integer | yes | 3 | Max concurrent in-progress tasks |
| `skills` | string[] | no | `[]` | |
| `project_ids` | string[] | no | `[]` | Allowed projects |
| `session_id` | string | no | null | Current active session |
| `last_heartbeat_at` | timestamp | no | null | |
| `heartbeat_interval_sec` | integer | yes | 30 | |
| `created_at` | timestamp | yes | now | |
| `updated_at` | timestamp | yes | now | |

### Judgment

- `capacity` must be 1-20.
- A member with `status=offline` cannot be dispatched to.
- `session_id` must reference an active session or be null.

### Acceptance

- Heartbeat updates `last_heartbeat_at` and `status`.
- Dispatch to offline member returns `409 MEMBER_OFFLINE`.
- Concurrent task count for a member never exceeds `capacity`.

### 1.3 Session

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `member_id` | string | yes | - | FK Member |
| `status` | enum | yes | `active` | `active|closed` |
| `started_at` | timestamp | yes | now | |
| `ended_at` | timestamp | no | null | |
| `last_seen_at` | timestamp | yes | now | |
| `client_info` | json | no | `{}` | Browser/runtime info |
| `dispatch_cursor` | integer | yes | 0 | Last processed dispatch sequence |

### Judgment

- Only one `active` session per member.
- Closing a session sets member `session_id=null` and status `offline` if no other active session.
- `dispatch_cursor` only increases.

### Acceptance

- Starting a second session closes the previous active session.
- `dispatch_cursor` is monotonic in tests.

### 1.4 Event (Audit)

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `occurred_at` | timestamp | yes | now | |
| `actor_id` | string | yes | - | |
| `actor_role` | enum | yes | - | |
| `action` | enum | yes | - | See Section 2 |
| `entity_type` | string | yes | - | `task|member|session|project|order|consult|group|inspection` |
| `entity_id` | string | yes | - | |
| `before` | json | no | null | |
| `after` | json | no | null | |
| `reason` | string | no | `""` | |
| `session_id` | string | no | null | |
| `request_id` | string | yes | - | |
| `correlation_id` | string | no | null | |
| `evidence_level` | enum | no | null | `L0|L1|L2|L3` |
| `project_id` | string | no | null | For filtering |

### Judgment

- Events are append-only; no update/delete endpoints.
- `before` and `after` are required for mutation actions.
- `action` must be one of the canonical server actions.

### Acceptance

- Count events after N mutations equals N (plus system events if explicitly logged).
- Attempted event deletion returns `405`.

### 1.5 Task (Card)

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `project_id` | string | yes | - | FK Project |
| `title` | string | yes | - | 1-200 chars |
| `description` | string | no | `""` | |
| `type` | enum | yes | `task` | `feature|bug|chore|research|incident` |
| `status` | enum | yes | `backlog` | See transitions |
| `priority` | enum | yes | `P2` | `P0|P1|P2|P3` |
| `assignee_id` | string | no | null | FK Member |
| `reporter_id` | string | yes | - | FK Member |
| `session_id` | string | no | null | Creation session |
| `evidence_level` | enum | yes | `L0` | `L0|L1|L2|L3` |
| `parallel_group_id` | string | no | null | FK ParallelGroup |
| `depends_on` | string[] | no | `[]` | Task IDs |
| `acceptance_criteria` | string | yes | - | Non-empty |
| `estimate_minutes` | integer | no | null | 1-10000 |
| `started_at` | timestamp | no | null | |
| `completed_at` | timestamp | no | null | |
| `last_activity_at` | timestamp | yes | now | |
| `stale_after_minutes` | integer | yes | 30 | |
| `source_action_id` | string | no | null | Request ID that created it |
| `created_at` | timestamp | yes | now | |
| `updated_at` | timestamp | yes | now | |
| `metadata` | json | no | `{}` | |

Status transitions:

| From | Allowed To |
|---|---|
| `backlog` | `ready`, `cancelled` |
| `ready` | `in_progress`, `blocked`, `cancelled` |
| `in_progress` | `review`, `blocked`, `cancelled` |
| `blocked` | `ready`, `in_progress`, `cancelled` |
| `review` | `done`, `in_progress`, `cancelled` |
| `done` | (none) |
| `cancelled` | (none) |

### Judgment

- `done` requires prior `review` and successful verification action.
- `acceptance_criteria` cannot be empty.
- `depends_on` tasks must be `done` before `ready -> in_progress`.
- `stale_after_minutes` must be 5-1440.

### Acceptance

- Invalid transition returns `409 INVALID_TRANSITION`.
- Task with unfinished dependency cannot be dispatched.
- Seed contains tasks in at least 4 different statuses.

### 1.6 Federation Order

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `source_team` | string | yes | - | |
| `target_team` | string | yes | - | |
| `title` | string | yes | - | |
| `payload` | json | yes | - | Order body |
| `status` | enum | yes | `draft` | See segments |
| `priority` | enum | yes | `P2` | `P0|P1|P2|P3` |
| `requester_id` | string | yes | - | FK Member |
| `assignee_id` | string | no | null | FK Member |
| `segment_sent_at` | timestamp | no | null | |
| `segment_received_at` | timestamp | no | null | |
| `segment_accepted_at` | timestamp | no | null | |
| `segment_delivered_at` | timestamp | no | null | |
| `segment_verified_at` | timestamp | no | null | |
| `segment_evidence` | json | no | `{}` | Per-segment proof |
| `sla_due_at` | timestamp | no | null | |
| `created_at` | timestamp | yes | now | |
| `updated_at` | timestamp | yes | now | |

Status mapping:

| Status | Required Segment |
|---|---|
| `draft` | none |
| `sent` | `segment_sent_at` |
| `received` | `segment_received_at` |
| `accepted` | `segment_accepted_at` |
| `delivered` | `segment_delivered_at` |
| `verified` | `segment_verified_at` |
| `closed` | verified + close action |
| `rejected` | rejection reason |

### Judgment

- Segments must occur in order: sent -> received -> accepted -> delivered -> verified.
- `delivered` and `verified` require non-empty evidence.
- `verified` must be performed by requester or inspector, not the deliverer.

### Acceptance

- Skipping a segment returns `409 SEGMENT_ORDER_VIOLATION`.
- Delivery without evidence returns `422 EVIDENCE_REQUIRED`.
- Seed contains at least one order in each of `sent`, `delivered`, and `verified`.

### 1.7 Advisor Consult

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `task_id` | string | no | null | FK Task |
| `project_id` | string | no | null | FK Project |
| `advisor_id` | string | yes | - | FK Member (role advisor) |
| `requester_id` | string | yes | - | FK Member |
| `question` | string | yes | - | |
| `advice` | string | no | null | |
| `status` | enum | yes | `requested` | `requested|in_progress|answered|closed` |
| `registered_at` | timestamp | yes | now | Same-round registration time |
| `response_due_at` | timestamp | yes | now+48h | |
| `evidence_level` | enum | yes | `L1` | |
| `created_at` | timestamp | yes | now | |
| `updated_at` | timestamp | yes | now | |

### Judgment

- Either `task_id` or `project_id` must be set, not both null.
- `advisor_id` must have role `advisor`.
- `advice` is required to move to `answered`.

### Acceptance

- Consult without task/project returns `422 CONSULT_TARGET_REQUIRED`.
- Non-advisor assignee returns `403 ROLE_MISMATCH`.
- Seed contains at least one `requested` and one `answered` consult.

### 1.8 Parallel Group

| Field | Type | Required | Default | Notes |
|---|---|---:|---|---|
| `id` | string | yes | generated | PK |
| `name` | string | yes | - | |
| `project_id` | string | yes | - | FK Project |
| `task_ids` | string[] | no | `[]` | FK Task |
| `max_concurrency` | integer | yes | 2 | 1-10 |
| `status` | enum | yes | `active` | `active|completed|cancelled` |
| `created_at` | timestamp | yes | now | |

### Judgment

- Count of group tasks with status `in_progress` must be <= `max_concurrency`.
- Completed group cannot receive tasks.
- A task can belong to at most one active group.

### Acceptance

- Dispatch exceeding group concurrency returns `409 GROUP_CAPACITY_EXCEEDED`.
- Seed contains one active group with at least 2 tasks.

---

## 2. Server Actions and Gates

All actions are `POST` unless noted. All require authentication.

### 2.1 CreateCard (`POST /tasks`)

Inputs: `project_id`, `title`, `type`, `priority`, `acceptance_criteria`, `reporter_id`, optional `assignee_id`, `depends_on`, `estimate_minutes`, `parallel_group_id`.

Gates:
1. Project exists and `status=active`.
2. Reporter exists.
3. `acceptance_criteria` non-empty.
4. Assignee, if provided, exists and `status != offline`.
5. All `depends_on` tasks exist in same project.
6. Parallel group, if provided, active and same project.

Side effects:
- Create Task with status `backlog` (or `ready` if no dependencies and assignee provided? Default `backlog`).
- If `assignee_id` provided, do not auto-dispatch; assignment occurs via Dispatch.
- Write Event `task.created`.
- Update project `updated_at`.

Judgment: Creation never sets status directly to `in_progress`.

Acceptance:
- Create with empty acceptance returns `422 ACCEPTANCE_REQUIRED`.
- Created task appears in `GET /tasks?project_id=...` within same request cycle.
- Event count increases by 1.

### 2.2 MoveCard (`POST /tasks/{id}/move`)

Inputs: `to_status`, `reason`.

Gates:
1. Task exists.
2. Transition allowed by table.
3. If `to_status=in_progress`: assignee present, capacity available, dependencies done, group capacity available.
4. If `to_status=review`: `evidence_level >= L2`.
5. If `to_status=done`: only via Verify action, not MoveCard. MoveCard to `done` returns `403 USE_VERIFY_ACTION`.
6. If `to_status=cancelled`: reason required.

Side effects:
- Update status and `last_activity_at`.
- Set `started_at` when first entering `in_progress`.
- Write Event `task.moved` with before/after.
- If leaving `in_progress`, free assignee capacity via same transaction (see Section 3).

Judgment: `done` is never a direct move target.

Acceptance:
- `review -> done` via MoveCard returns `403`.
- Moving without capacity returns `409 CAPACITY_EXCEEDED`.
- Event before/after contains status change.

### 2.3 Heartbeat (`POST /sessions/{id}/heartbeat`)

Inputs: `member_id`, `status`.

Gates:
1. Session exists and `status=active`.
2. Session belongs to member.
3. `status` in `online|idle`.

Side effects:
- Set session `last_seen_at=now`.
- Set member `last_heartbeat_at=now`, `status`.
- If member was offline, set `online` only if session active.
- Write Event `session.heartbeat` only when status changes or every 5th heartbeat (to avoid noise; implementation may log all if desired, but tests expect at least transitions).

Judgment: Heartbeat cannot revive a closed session.

Acceptance:
- Heartbeat to closed session returns `409 SESSION_CLOSED`.
- Member becomes `offline` after `3 * heartbeat_interval_sec` without heartbeat.
- `last_seen_at` updates on every successful call.

### 2.4 Dispatch (`POST /tasks/{id}/dispatch`)

Inputs: `assignee_id`, `dispatcher_id`, `parallel_group_id?`, `reason`.

Gates:
1. Task exists and status in `backlog|ready`.
2. Dispatcher exists and role in `dispatcher|inspector`.
3. Assignee exists, role `worker`, status `online`, capacity available.
4. Dependencies done.
5. If task has `parallel_group_id` or input provides one, group active and under capacity.
6. Assignee `project_ids` includes task project (unless role dispatcher override recorded).

Side effects (same round, atomic):
1. Set task `assignee_id`, `parallel_group_id`, status `in_progress`, `started_at` if null, `last_activity_at=now`.
2. Increment assignee active count (derived or cached).
3. Update session `dispatch_cursor`.
4. Write Event `task.dispatched` with before/after.
5. If parallel group used, add task to group `task_ids` if missing.

Judgment: Dispatch is the only action that moves a task from ready/backlog to in_progress with an assignee.

Acceptance:
- Dispatch response includes updated task and event ID.
- Capacity count decreases available slots; at capacity, next dispatch returns `409`.
- `dispatch_cursor` increments.

### 2.5 Inspection (`POST /inspections` or `GET /inspections/run`)

Inputs: `scope_type` (`project|team|global`), `scope_id?`, `inspector_id`.

Gates:
1. Inspector exists and role `inspector` or `dispatcher`.
2. Scope exists.

Side effects:
- Compute stale tasks, offline members, WIP overloads, evidence gaps, overdue federation segments, overdue consults.
- Persist an `InspectionReport` as Event `inspection.completed` with summary JSON.
- Do not mutate task/member state except status recomputation for offline members? Inspection may mark members offline if heartbeat timeout; this mutation must write Event `member.offlined` per member.

Judgment: Inspection is read-compute plus explicit timeout mutations; it never silently changes task status.

Acceptance:
- Report contains counts and IDs for each issue.
- Re-running with no changes returns same counts.
- Offline mutation events are present when applicable.

### 2.6 Verification / Nuclearization (`POST /tasks/{id}/verify`)

Inputs: `verifier_id`, `evidence` (array of `{type,url,note}`), `result` (`pass|fail`).

Gates:
1. Task status `review`.
2. Verifier exists and role in `inspector|dispatcher`.
3. Verifier != assignee.
4. Evidence non-empty and `evidence_level` after submission >= L3 (or L2 for low-priority? Rule: P0/P1 require L3; P2/P3 require L2).
5. If `result=fail`, reason required.

Side effects:
- If pass: set status `done`, `completed_at=now`, `evidence_level` upgraded, free capacity, write Event `task.verified`.
- If fail: set status `in_progress`, append failure reason to metadata, write Event `task.verification_failed`.
- Update member capacity in same transaction.

Judgment: `done` only occurs here.

Acceptance:
- Pass sets `completed_at` and frees capacity.
- Fail returns task to `in_progress`.
- Verifier=assignee returns `403 SELF_VERIFY_FORBIDDEN`.

### 2.7 Advisor Registration (`POST /consults`)

Inputs: `advisor_id`, `requester_id`, `task_id?`, `project_id?`, `question`.

Gates:
1. Advisor exists and role `advisor`.
2. Requester exists.
3. Exactly one of `task_id` or `project_id` provided and exists.
4. Advisor is not requester.

Side effects (same round):
1. Create AdvisorConsult.
2. Link consult ID to task/project metadata (e.g. `metadata.consult_ids`).
3. Write Event `consult.registered`.
4. Update advisor active consult count if cached.

Judgment: Registration is not advice; status starts `requested`.

Acceptance:
- Consult appears in task detail's consult list immediately.
- Missing target returns `422`.
- Event count increases by 1.

### 2.8 Advisor Update (`POST /consults/{id}/answer`)

Inputs: `advisor_id`, `advice`, `evidence_level?`.

Gates:
1. Consult exists and status in `requested|in_progress`.
2. Actor is the consult's advisor.
3. `advice` non-empty.

Side effects:
- Set `advice`, status `answered`, `updated_at`.
- Write Event `consult.answered`.

Acceptance:
- Non-advisor cannot answer (`403`).
- Empty advice returns `422`.

### 2.9 Federation Five-Segment Receipt (`POST /orders/{id}/segments/{segment}`)

Segment values: `sent`, `received`, `accepted`, `delivered`, `verified`.

Inputs: `actor_id`, `evidence?`, `note?`.

Gates:
1. Order exists.
2. Segment is next allowed (no skipping).
3. Actor role:
   - `sent`: requester or dispatcher
   - `received`: target team member
   - `accepted`: target owner/dispatcher
   - `delivered`: assignee
   - `verified`: requester or inspector (not deliverer)
4. `delivered` and `verified` require non-empty evidence.
5. SLA not already breached? Breach does not block, but records `sla_breached=true`.

Side effects:
- Set corresponding `segment_*_at=now`.
- Append evidence to `segment_evidence`.
- Update order status to segment name (and `closed` if close requested after verified).
- Write Event `order.segment_{segment}`.

Judgment: Segment timestamps are immutable once set.

Acceptance:
- `received` before `sent` returns `409 SEGMENT_ORDER_VIOLATION`.
- `verified` by deliverer returns `403`.
- Each segment writes exactly one event.

### 2.10 Parallel Group (`POST /groups`, `POST /groups/{id}/tasks`)

Create inputs: `name`, `project_id`, `max_concurrency`.

Add task inputs: `task_id`.

Gates:
1. Group active and same project.
2. Task not in another active group.
3. After add, group capacity still enforceable (task count no hard limit, but concurrency is).

Side effects:
- Create group or update `task_ids`.
- Set task `parallel_group_id`.
- Write Event `group.created` or `group.task_added`.

Acceptance:
- Adding task from different project returns `409 PROJECT_MISMATCH`.
- Task group field matches group.

### 2.11 Evidence Level (`POST /tasks/{id}/evidence`)

Inputs: `level`, `proof` (array), `actor_id`.

Gates:
1. Task exists.
2. `level` must be >= current level (no downgrade).
3. `proof` non-empty for L2/L3.
4. Actor is assignee, dispatcher, or inspector.

Side effects:
- Update `evidence_level`.
- Append proof to `metadata.evidence`.
- Write Event `task.evidence_updated` with before/after.

Judgment: Evidence level is monotonic per task.

Acceptance:
- Downgrade returns `409 EVIDENCE_DOWNGRADE_FORBIDDEN`.
- L2 without proof returns `422 EVIDENCE_REQUIRED`.

---

## 3. Registration Discipline

These rules are mandatory for implementation correctness.

### 3.1 Dispatch Same-Round Three Actions

When Dispatch succeeds, in one transaction:
1. Task assignment and status persisted.
2. Event `task.dispatched` persisted.
3. Member/session capacity/cursor updated.

Judgment: If any of the three fails, all fail and response is `500 DISPATCH_TRANSACTION_FAILED`.

Acceptance:
- Simulated failure in step 2 rolls back step 1 and 3.
- No partial task assignment remains.

### 3.2 Handoff Same-Round Update

When a task moves out of `in_progress` (to review/blocked/cancelled) or is verified:
1. Task status persisted.
2. Assignee capacity freed.
3. Event persisted.

Judgment: Capacity is derived from tasks with status `in_progress`, but cached counters must be updated in same round.

Acceptance:
- After move to review, member's available capacity increases by 1.
- Crash simulation leaves no inconsistent counter.

### 3.3 Consult Same-Round Registration

When Advisor Registration succeeds:
1. Consult row persisted.
2. Task/project link persisted.
3. Event persisted.

Judgment: Consult must be visible in task detail immediately after response.

Acceptance:
- GET task detail after POST consult includes consult ID.

### 3.4 Completion Signal Verification

A worker's "done" signal is not completion. Completion occurs only after Verify passes.

Rules:
- Worker may move `in_progress -> review` with L2 evidence.
- Only verifier can move `review -> done`.
- Capacity frees only at `done`.
- `completed_at` set only at `done`.

Judgment: Task in `review` still counts as in-progress for capacity.

Acceptance:
- Task in review keeps capacity occupied.
- Direct worker completion returns `403`.

---

## 4. First-Screen Layout

The first screen is the operational dashboard. It must render live data, not placeholders.

### 4.1 Layout Regions

| Region | Position | Height/Width | Content |
|---|---|---|---|
| 3D Top Canvas | Top, full width | 360px | 3D team/task visualization |
| Inspection Bar | Directly below 3D canvas | 48px | Alerts, stale/offline/overdue counts |
| Project Rail | Left | 240px | Project list with color swatches |
| Task Board | Center | Flexible | Cards grouped by status |
| Member Panel | Right | 320px | Members, capacity, heartbeat |
| Metrics Footer | Bottom | 120px | Now vs cumulative metrics |

### 4.2 3D Top Canvas

- Must be the topmost visual element (`z-index` highest among layout containers).
- Renders members as nodes and active dispatches as pass balls.
- Camera default: isometric, auto-rotate disabled.
- If no WebGL, show data table fallback with same counts.

Judgment: Canvas cannot be below the fold on 1080p.

Acceptance:
- Computed top offset of canvas is 0.
- Fallback renders when WebGL unavailable.

### 4.3 Pass Ball

- One ball per active dispatch (task status `in_progress`).
- Ball position maps to current assignee node.
- Ball color = project color.
- Animation duration 300ms on reassignment.
- Ball label shows task short ID.

Judgment: Ball count equals number of in-progress tasks.

Acceptance:
- With 3 in-progress tasks, exactly 3 balls render.
- Reassigning task moves ball to new member node within 500ms.

### 4.4 Project Color Lines

- Each project has a line connecting its active members and in-progress tasks.
- Stroke color = project.color.
- Stroke width 2px.
- Lines update when project filter changes.

Judgment: Line color must equal project color from API.

Acceptance:
- Changing project color updates lines after refresh.
- Hidden project removes its lines.

### 4.5 Action Line Types

| Action/Relation | Line Style | Width | Color |
|---|---|---:|---|
| Dispatch (member -> task) | solid | 2px | project color |
| Dependency (task -> task) | dashed | 1.5px | `#94A3B8` |
| Advisor consult (task -> advisor) | dotted | 1.5px | `#A855F7` |
| Federation order | dash-dot | 1.5px | `#F59E0B` |
| Blocked relation | solid | 2px | `#EF4444` |

Judgment: Line type is determined by relation type, not by CSS class name alone.

Acceptance:
- DOM/SVG contains `data-relation` attribute matching relation type.
- Count of solid dispatch lines equals in-progress task count.

### 4.6 Advisor Line

- Advisor consults render as dotted purple lines from task/project node to advisor node.
- Active consults (`requested|in_progress`) are animated; answered consults static.
- Advisor node has distinct icon/badge.

Judgment: Advisor line cannot be confused with dependency line.

Acceptance:
- Consult line has `data-relation="advisor"` and purple stroke.
- Answered consult line is not animated.

### 4.7 Inspection Bar

- Shows: stale task count, offline member count, WIP overload count, overdue federation count, overdue consult count.
- Red badge if any count > 0; green if all zero.
- Clicking a count filters the board to that issue set.
- Auto-refresh every 30s; manual refresh button.

Judgment: Counts come from latest inspection report or live query; no hardcoded zeros.

Acceptance:
- With one stale task, bar shows count 1 and red badge.
- Clicking count filters board to stale tasks.

### 4.8 Metrics: Now vs Cumulative

"Now" card:
- Active tasks (`backlog+ready+in_progress+review+blocked`)
- In progress count
- Blocked count
- Online members
- Open federation orders
- Active consults
- WIP utilization % (in-progress / total capacity)

"Cumulative" card:
- Tasks created (all time)
- Tasks completed (done)
- Dispatches (all time)
- Verifications passed
- Consults closed
- Inspections run
- Average lead time (completed tasks)

Judgment: Now and cumulative values must come from different aggregations; cumulative never decreases.

Acceptance:
- Completing a task increases cumulative completed by 1 and decreases now active by 1.
- Cumulative counters are monotonic in tests.

---

## 5. Inspection Rules and Thresholds

### 5.1 Stale Task

Rule: Task is stale if `status in (in_progress, review, blocked)` and `now - last_activity_at > stale_after_minutes` (default 30).

Thresholds:
- Default `stale_after_minutes=30`.
- P0 tasks: 15 minutes.
- P3 tasks: 60 minutes.
- Override allowed per task within 5-1440.

Judgment: Stale is computed, not stored, but inspection may cache report.

Acceptance:
- Task with last activity 31 minutes ago and default threshold appears in stale list.
- P0 task at 16 minutes appears; P3 at 16 minutes does not.

### 5.2 Offline Member

Rule: Member is offline if `now - last_heartbeat_at > 3 * heartbeat_interval_sec` (default 90s).

Thresholds:
- Default interval 30s; timeout 90s.
- If no heartbeat ever, member is offline.

Judgment: Inspection marks member offline and writes event.

Acceptance:
- Member with last heartbeat 91s ago is marked offline.
- Heartbeat resets status to online.

### 5.3 WIP and Capacity

Rule: Member overloaded if active in-progress task count > capacity.

Thresholds:
- Default capacity 3.
- Team overload if total in-progress > 80% of total capacity.

Judgment: Dispatch gate uses same calculation.

Acceptance:
- Member with 4 in-progress tasks and capacity 3 appears overloaded.
- Dispatch to overloaded member returns `409`.

### 5.4 Evidence Gate

Thresholds:
- Move to `review`: `evidence_level >= L2`.
- Verify pass for P0/P1: `evidence_level >= L3`.
- Verify pass for P2/P3: `evidence_level >= L2`.
- Federation `delivered`: evidence array non-empty.
- Federation `verified`: evidence array non-empty and verifier != deliverer.

Judgment: Evidence level cannot downgrade.

Acceptance:
- L1 task cannot move to review.
- P0 task with L2 cannot verify pass.

### 5.5 Federation SLA

Thresholds (from `segment_sent_at` or creation):
- Received within 24h.
- Accepted within 48h.
- Delivered within 7 days.
- Verified within 3 days after delivery.

Judgment: Breach is recorded and shown, but does not automatically reject.

Acceptance:
- Order sent 25h ago with no received segment has `sla_breached=true`.
- Inspection lists it in overdue federation count.

### 5.6 Advisor Response

Threshold: `now > response_due_at` and status not `answered|closed`.

Default due: 48h after registration.

Judgment: Overdue consults appear in inspection bar.

Acceptance:
- Consult registered 49h ago unanswered is overdue.

### 5.7 Parallel Group Concurrency

Threshold: Active in-progress tasks in group <= `max_concurrency`.

Default max: 2.

Judgment: Dispatch gate enforces threshold.

Acceptance:
- Third concurrent dispatch in group of max 2 returns `409 GROUP_CAPACITY_EXCEEDED`.

---

## 6. Acceptance Test List (Stranger Muse Self-Check)

A stranger implementer must pass all tests below.

### Data Non-Empty
1. `GET /projects` returns >= 2 active projects.
2. `GET /members` returns >= 3 members with at least one per role.
3. `GET /tasks` returns >= 5 tasks across >= 4 statuses.
4. `GET /orders` returns >= 3 orders across >= 3 statuses.
5. `GET /consults` returns >= 2 consults.
6. First screen renders non-empty lists for projects, members, tasks.

### Line Real
7. SVG/Canvas line count equals relation count from API.
8. Each line has `data-relation` in `{dispatch,dependency,advisor,federation,blocked}`.
9. Project line stroke equals project color.
10. Dispatch line count equals in-progress task count.

### Ball Display
11. Pass ball count equals in-progress task count.
12. Each ball maps to an existing member node.
13. Reassignment moves ball within 500ms.

### Stale Badge
14. Task with old `last_activity_at` shows stale badge.
15. Inspection bar stale count matches badge count.
16. Clicking stale count filters to stale tasks.

### Gates
17. Invalid transition returns 409.
18. Dispatch at capacity returns 409.
19. Verify by assignee returns 403.
20. Federation segment skip returns 409.

### Registration Discipline
21. Dispatch writes task, event, and session cursor in one transaction.
22. Consult registration visible in task detail same response cycle.
23. Verification frees capacity only after pass.

### Metrics
24. Completing task increases cumulative completed and decreases now active.
25. Cumulative counters never decrease.

### Empty-Shell Detection
26. No endpoint returns hardcoded mock data.
27. Restarting server retains data (persistence check).
28. Event count increases after each mutation.

---

## 7. Common Empty-Shell Pitfalls

1. **Mocked first screen**: UI renders static arrays instead of API data. Fix: all lists fetched from API; loading/empty states explicit.
2. **No persistence**: In-memory store resets on restart. Fix: use durable database and migrations.
3. **Actions without events**: Mutations do not write Event. Fix: transactional event write mandatory.
4. **No gates**: Move/dispatch accept any transition. Fix: implement transition table and capacity checks.
5. **Decorative lines**: SVG lines not tied to relations. Fix: generate lines from API relations and add `data-relation`.
6. **Ball not data-bound**: CSS animation only. Fix: ball count/position derived from in-progress tasks.
7. **Metrics duplicated**: Now and cumulative use same query. Fix: separate aggregations and monotonic cumulative store.
8. **No stale logic**: Badge always hidden or always shown. Fix: compute threshold per Section 5.1.
9. **Federation as one status**: No segment timestamps. Fix: implement five segment fields and ordered gates.
10. **Consult not linked**: Advisor consult stored but not attached to task/project. Fix: update task/project metadata same round.
11. **Capacity not freed**: Verification doesn't release capacity. Fix: free in same transaction.
12. **Evidence downgrade allowed**: Level can decrease. Fix: monotonic check.
13. **No idempotency**: Duplicate requests create duplicates. Fix: `request_id` deduplication.
14. **No role checks**: Any actor can verify/dispatch. Fix: role gates.
15. **Inspection mutates silently**: Status changes without events. Fix: event per mutation.
16. **Parallel group ignored**: Concurrency not enforced. Fix: count active group tasks in dispatch gate.
17. **Offline not computed**: Heartbeat timeout ignored. Fix: inspection marks offline with event.
18. **No seed data**: Empty database makes UI look broken. Fix: seed at least minimum data from Section 6.
19. **3D canvas buried**: Rendered below fold. Fix: top region 360px at top.
20. **No fallback**: WebGL failure leaves blank. Fix: table fallback with same data.

---

## Appendix A: Minimal Seed Data

- Projects: 2 active with distinct colors.
- Members: at least 1 dispatcher, 2 workers, 1 advisor, 1 inspector.
- Tasks: at least 5, statuses `backlog`, `ready`, `in_progress`, `review`, `done`.
- Sessions: at least 2 active.
- Federation orders: at least 3 across `sent`, `delivered`, `verified`.
- Advisor consults: at least 2 across `requested`, `answered`.
- Parallel groups: at least 1 active with 2 tasks.

## Appendix B: Error Codes

| Code | HTTP | Meaning |
|---|---:|---|
| `INVALID_REQUEST` | 400 | Missing request_id or malformed input |
| `UNAUTHORIZED` | 401 | Missing/invalid actor |
| `FORBIDDEN` | 403 | Role or ownership violation |
| `NOT_FOUND` | 404 | Entity missing |
| `INVALID_TRANSITION` | 409 | Bad status transition |
| `CAPACITY_EXCEEDED` | 409 | Member or group full |
| `MEMBER_OFFLINE` | 409 | Dispatch to offline member |
| `PROJECT_ARCHIVED` | 409 | Mutation on archived project |
| `SEGMENT_ORDER_VIOLATION` | 409 | Federation segment skip |
| `EVIDENCE_DOWNGRADE_FORBIDDEN` | 409 | Evidence level decreased |
| `ACCEPTANCE_REQUIRED` | 422 | Empty acceptance criteria |
| `EVIDENCE_REQUIRED` | 422 | Missing proof |
| `CONSULT_TARGET_REQUIRED` | 422 | Missing task/project |
| `SELF_VERIFY_FORBIDDEN` | 403 | Verifier is assignee |
| `USE_VERIFY_ACTION` | 403 | Direct move to done |
| `SESSION_CLOSED` | 409 | Heartbeat to closed session |
| `DISPATCH_TRANSACTION_FAILED` | 500 | Atomic dispatch failed |
| `GROUP_CAPACITY_EXCEEDED` | 409 | Parallel group full |
| `ROLE_MISMATCH` | 403 | Advisor role invalid |

---
RESULT.md placeholder should be created separately.

## 构建顺序（层层递进，不要跳级）
L0 名册与心跳 → L1 任务卡与状态机 → L2 派活登记与事件 → L3 巡检核销与门禁 → 联邦工单与防串话 → 3D/连线可视化。先有真实数据再做视觉；每层验收非空再进下一层。
