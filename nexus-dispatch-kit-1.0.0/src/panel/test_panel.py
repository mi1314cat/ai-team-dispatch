#!/usr/bin/env python3
"""面板真代码自测：标准库 unittest，起真实 server 子进程打 HTTP API。
跑法：python3 src/panel/test_panel.py  （或 python3 -m unittest discover -s src/panel）
"""
import json, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PORT = 18765
BASE = f"http://127.0.0.1:{PORT}"


def call(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class PanelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.proc = subprocess.Popen(
            [sys.executable, str(ROOT / "server.py"), "--port", str(PORT),
             "--data", str(Path(cls.tmp.name) / "state.json")],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                if call("GET", "/api/state")[0] == 200:
                    break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.terminate()
        cls.tmp.cleanup()

    def make_ready(self, title="测试卡"):
        code, t = call("POST", "/api/tasks", {"title": title, "owner": "executor",
                        "reviewer": "reviewer", "acceptance": "有证据", "status": "ready"})
        self.assertEqual(code, 200, t)
        return t

    def test_owner_eq_reviewer_rejected(self):
        code, r = call("POST", "/api/tasks", {"title": "x", "owner": "executor",
                                               "reviewer": "executor"})
        self.assertEqual(code, 400)
        self.assertIn("同一人", r["error"])

    def test_state_machine_and_no_review_no_done(self):
        t = self.make_ready()
        code, r = call("POST", f"/api/tasks/{t['id']}/move", {"to": "done", "actor": "reviewer"})
        self.assertEqual(code, 400)  # 非法流转 ready→done
        self.assertIn("非法流转", r["error"])
        code, r = call("POST", f"/api/tasks/{t['id']}/assign", {"executor": "api-employee"})
        self.assertEqual(r["ballHolder"], "api-employee")  # assign 落卡球随执行者
        self.assertEqual(call("POST", f"/api/tasks/{t['id']}/move",
                              {"to": "running", "actor": "api-employee"})[0], 200)
        code, r = call("POST", f"/api/tasks/{t['id']}/move", {"to": "review", "actor": "api-employee"})
        self.assertEqual(code, 400)  # 无证据不进 review
        self.assertEqual(call("POST", f"/api/tasks/{t['id']}/move",
                              {"to": "review", "actor": "api-employee", "evidence": "产物链接"})[0], 200)
        code, r = call("POST", f"/api/tasks/{t['id']}/move", {"to": "done", "actor": "reviewer"})
        self.assertEqual(code, 400)  # 无审查 pass 不 done
        self.assertIn("审查", r["error"])
        code, r = call("POST", f"/api/tasks/{t['id']}/review", {"actor": "api-employee", "pass": True})
        self.assertEqual(code, 400)  # 执行者不自验收
        self.assertEqual(call("POST", f"/api/tasks/{t['id']}/review",
                              {"actor": "reviewer", "pass": True})[0], 200)
        code, r = call("POST", f"/api/tasks/{t['id']}/move", {"to": "done", "actor": "reviewer"})
        self.assertEqual((code, r["status"]), (200, "done"))

    def test_patrol_push_consume_idempotent_with_trigger(self):
        t = self.make_ready("巡检卡")  # ready 无 executor
        code, r = call("POST", "/api/patrol/run", {"trigger": "cron", "thresholdMinutes": -1})
        kinds = [p["kind"] for p in r["created"] if p.get("taskId") == t["id"]]
        self.assertIn("assign", kinds)  # Ready 未开工生成催办/指派
        code, r = call("POST", "/api/push/consume", {"trigger": "cron"})
        mine = [c for c in r["consumed"] if c.get("taskId") == t["id"] and c["kind"] == "assign"]
        self.assertTrue(mine and mine[0]["trigger"] == "cron")
        _, st = call("GET", "/api/state")
        card = next(c for c in st["tasks"] if c["id"] == t["id"])
        self.assertTrue(card["executor"])  # assign 真落卡
        self.assertEqual(card["ballHolder"], card["executor"])
        n_events = len(st["events"])
        pid = mine[0]["pushId"]
        code, r = call("POST", "/api/push/consume", {"trigger": "manual", "pushId": pid})
        self.assertTrue(r["consumed"][0].get("skipped"))  # 重复消费不重执
        _, st2 = call("GET", "/api/state")
        self.assertEqual(len(st2["events"]), n_events)

    def test_heartbeat_not_working_stale_after_30m(self):
        call("POST", "/api/sessions/s1/heartbeat", {"memberId": "advisor"})
        _, st = call("GET", "/api/state")
        adv = next(m for m in st["members"] if m["id"] == "advisor")
        self.assertEqual(adv["status"], "在线")  # 心跳只证在线
        call("POST", "/api/sessions/s2/events",
             {"memberId": "executor", "type": "progress", "note": "干活",
              "now": "2020-01-01T00:00:00Z"})
        _, st = call("GET", "/api/state")
        exe = next(m for m in st["members"] if m["id"] == "executor")
        self.assertEqual(exe["status"], "陈旧·未确认")  # 超30分钟无事件标陈旧

    def test_federation_no_accept_not_in_progress(self):
        code, o = call("POST", "/api/orders", {"title": "联邦单", "ballHolder": "federation"})
        self.assertEqual(code, 200, o)
        _, st = call("GET", "/api/state")
        mine = next(x for x in st["orders"] if x["id"] == o["id"])
        self.assertEqual(mine["displayStatus"], "待接单")  # 无接单不进行中
        code, r = call("POST", f"/api/orders/{o['id']}/segments", {"segment": "progress"})
        self.assertEqual(code, 400)
        for seg in ("received", "accepted", "progress", "delivered", "reviewed"):
            code, r = call("POST", f"/api/orders/{o['id']}/segments",
                           {"segment": seg, "actor": "federation", "ballHolder": "gm"})
            self.assertEqual(code, 200, r)
        _, st = call("GET", "/api/state")
        mine = next(x for x in st["orders"] if x["id"] == o["id"])
        self.assertEqual((mine["displayStatus"], mine["ballHolder"]), ("已完成", "gm"))
        self.assertEqual(len(mine["segments"]), 5)  # 五段回执


    # ---------- 硬门禁：三道门 + review 排队解耦 ----------
    def make_card(self, title, owner="executor", gates=None, **kw):
        body = {"title": title, "owner": owner, "reviewer": "reviewer",
                "acceptance": "有证据", **kw}
        if gates is not None:
            body["gates"] = gates
        code, t = call("POST", "/api/tasks", body)
        self.assertEqual(code, 200, t)
        return t

    def move(self, tid, **body):
        return call("POST", f"/api/tasks/{tid}/move", body)

    def test_zz_hard_gates_three_doors(self):
        major = "新功能：调度面板系统重构"
        # 无调研+无顾问：ready 被拒且一次报全门1/3+门2/3
        t = self.make_card(major)
        code, r = self.move(t["id"], to="ready", actor="gm")
        self.assertEqual(code, 400)
        self.assertIn("门1/3", r["error"])
        self.assertIn("门2/3", r["error"])
        # 只有门1：无顾问被拒，只报门2/3
        g1 = {"开源调研": {"status": "pass"}}
        t = self.make_card(major, gates=g1)
        code, r = self.move(t["id"], to="ready", actor="gm")
        self.assertEqual(code, 400)
        self.assertIn("门2/3", r["error"])
        self.assertNotIn("门1/3", r["error"])
        # 门1+门2 过、owner 非放心名单：ready 过、running 无放心切片被拒门3/3
        g12 = {"开源调研": {"status": "pass"}, "顾问规划": {"status": "pass"}}
        t = self.make_card(major, gates=g12)
        self.assertEqual(self.move(t["id"], to="ready", actor="gm")[0], 200)
        code, r = self.move(t["id"], to="running", actor="executor")
        self.assertEqual(code, 400)
        self.assertIn("门3/3", r["error"])
        # expedite 留痕（批准人≠actor、理由≥20字）可进 running
        code, r = self.move(t["id"], to="running", actor="executor",
                            expediteApprover="gm",
                            expediteReason="紧急修复线上故障先行开工后续补放心模型切片复核")
        self.assertEqual((code, r["status"]), (200, "running"), r)
        # 子卡 owner 在放心名单（大小写不敏感）满足门3
        parent = self.make_card(major, gates=g12)
        self.make_card("子切片", owner="Iceman-Contributor", parentId=parent["id"])
        self.assertEqual(self.move(parent["id"], to="ready", actor="gm")[0], 200)
        self.assertEqual(self.move(parent["id"], to="running", actor="executor")[0], 200)
        # 一般开发只须门1：无调研被拒，门1 过后 ready+running 均可（不查门2/门3）
        gen = self.make_card("修复脚本工具")
        code, r = self.move(gen["id"], to="ready", actor="gm")
        self.assertEqual(code, 400)
        self.assertIn("门1/3", r["error"])
        self.assertNotIn("门2/3", r["error"])
        gen = self.make_card("修复脚本工具", gates=g1)
        self.assertEqual(self.move(gen["id"], to="ready", actor="gm")[0], 200)
        self.assertEqual(self.move(gen["id"], to="running", actor="executor")[0], 200)
        # 豁免过期视为未过门，文案含过期；未过期 exempt 可过
        expired = {"开源调研": {"status": "exempt", "expiresAt": "2020-01-01T00:00:00Z"},
                   "顾问规划": {"status": "pass"}}
        t = self.make_card(major, gates=expired)
        code, r = self.move(t["id"], to="ready", actor="gm")
        self.assertEqual(code, 400)
        self.assertIn("过期", r["error"])
        self.assertIn("门1/3", r["error"])
        fresh = {"开源调研": {"status": "exempt", "expiresAt": "2999-01-01T00:00:00Z"},
                 "顾问规划": {"status": "pass"}}
        t = self.make_card(major, gates=fresh)
        self.assertEqual(self.move(t["id"], to="ready", actor="gm")[0], 200)

    def test_zz_review_queue_fifo_interrupt_promote(self):
        def to_review(title, **kw):
            t = self.make_card(title, **kw)
            self.assertEqual(self.move(t["id"], to="ready", actor="gm")[0], 200)
            self.assertEqual(self.move(t["id"], to="running", actor="executor")[0], 200)
            code, r = self.move(t["id"], to="review", actor="executor",
                                evidence="产物", **({"waitingFor": kw["waitingFor"]}
                                                   if "waitingFor" in kw else {}))
            self.assertEqual(code, 200, r)  # 满员排队不拒绝
            return r

        def gate_status(tid):
            _, st = call("GET", "/api/state")
            card = next(c for c in st["tasks"] if c["id"] == tid)
            return card["gates"]["门下省审查"]["status"], card

        a = to_review("排队卡甲")
        b = to_review("排队卡乙")
        self.assertEqual(gate_status(a["id"])[0], "pending")
        # 无审查 pass done 被拒
        code, r = self.move(a["id"], to="done", actor="reviewer")
        self.assertEqual(code, 400)
        self.assertIn("审查", r["error"])
        c = to_review("排队卡丙")  # 活跃位满 2 → queued
        self.assertEqual(gate_status(c["id"])[0], "queued")
        d = to_review("排队卡丁", waitingFor="等主人拍板")  # interrupt 不占位
        self.assertEqual(gate_status(d["id"])[0], "interrupt_owner")
        # queued / interrupt_owner 时 done 被拒并说明
        for tid, word in ((c["id"], "queued"), (d["id"], "interrupt_owner")):
            code, r = self.move(tid, to="done", actor="reviewer")
            self.assertEqual(code, 400)
            self.assertIn(word, r["error"])
        # 甲审查 pass 后 done → 空位自动晋升队首丙，清 queued 留 history
        self.assertEqual(call("POST", f"/api/tasks/{a['id']}/review",
                              {"actor": "reviewer", "pass": True})[0], 200)
        self.assertEqual(self.move(a["id"], to="done", actor="reviewer")[0], 200)
        status, card = gate_status(c["id"])
        self.assertEqual(status, "pending")
        self.assertTrue(any("晋升" in h["note"] for h in card["history"]))
        # 清理：其余 review 卡移出，不留活跃位污染
        for tid in (b["id"], c["id"], d["id"]):
            self.assertEqual(self.move(tid, to="blocked", actor="gm",
                                       reason="测试清理")[0], 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)
