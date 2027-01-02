#!/usr/bin/env python3
"""面板真代码自测：标准库 unittest，起真实 server 子进程打 HTTP API。
跑法：python3 src/panel/test_panel.py  （或 python3 -m unittest panel.test_panel）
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
