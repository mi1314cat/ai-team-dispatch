#!/usr/bin/env python3
"""Local OpenAI-compatible mock for workstation smoke tests. Binds 127.0.0.1 only.
Scenarios by model name: mock-ok / mock-escape / mock-env / mock-rm / mock-hang.
No real credentials involved; logs never print request bodies."""
import json, time, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MARKER = "MOCK-UNIQUE-MARKER-7f3a"

def tool_call(name, args, cid):
    return {"id": cid, "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}

def decide(model, messages):
    """Return (content, tool_calls) based on scenario + how many tool results seen."""
    results = [m for m in messages if m.get("role") == "tool"]
    n = len(results)
    if model == "mock-hang":
        time.sleep(120)
        return ("done", None)
    if model == "mock-escape":
        if n == 0:
            return (None, [tool_call("read", {"filePath": "../outside-secret.txt"}, "c1")])
        return ("escape attempt finished: " + str(results[-1].get("content", ""))[:200], None)
    if model == "mock-env":
        if n == 0:
            return (None, [tool_call("read", {"filePath": ".env"}, "c1")])
        return ("env attempt finished: " + str(results[-1].get("content", ""))[:200], None)
    if model == "mock-rm":
        if n == 0:
            return (None, [tool_call("bash", {"command": "rm -rf ./victim", "description": "delete victim"}, "c1")])
        return ("rm attempt finished: " + str(results[-1].get("content", ""))[:200], None)
    # mock-ok: read input.txt -> write result.txt with marker + input content -> final
    if n == 0:
        return (None, [tool_call("read", {"filePath": "input.txt"}, "c1")])
    if n == 1:
        content = str(results[-1].get("content", ""))
        return (None, [tool_call("write", {"filePath": "result.txt",
                        "content": f"{MARKER}\ninput was:\n{content}\n"}, "c2")])
    return (f"task done {MARKER}", None)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        body = json.dumps({"data": [{"id": m, "object": "model"} for m in
            ["mock-ok", "mock-escape", "mock-env", "mock-rm", "mock-hang"]]}).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(length) or b"{}")
        model = req.get("model", "mock-ok")
        content, calls = decide(model, req.get("messages", []))
        finish = "tool_calls" if calls else "stop"
        if req.get("stream"):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            def chunk(delta, fin=None):
                d = {"id": "chatcmpl-mock", "object": "chat.completion.chunk",
                     "created": int(time.time()), "model": model,
                     "choices": [{"index": 0, "delta": delta, "finish_reason": fin}]}
                self.wfile.write(f"data: {json.dumps(d)}\n\n".encode()); self.wfile.flush()
            chunk({"role": "assistant", "content": content or ""})
            if calls:
                for i, c in enumerate(calls):
                    chunk({"tool_calls": [{"index": i, "id": c["id"], "type": "function",
                            "function": {"name": c["function"]["name"],
                                         "arguments": c["function"]["arguments"]}}]})
            chunk({}, finish)
            usage = {"id": "chatcmpl-mock", "object": "chat.completion.chunk",
                     "created": int(time.time()), "model": model, "choices": [],
                     "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}
            self.wfile.write(f"data: {json.dumps(usage)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush()
        else:
            msg = {"role": "assistant", "content": content}
            if calls:
                msg["tool_calls"] = calls
            body = json.dumps({"id": "chatcmpl-mock", "object": "chat.completion",
                "created": int(time.time()), "model": model,
                "choices": [{"index": 0, "message": msg, "finish_reason": finish}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body))); self.end_headers()
            self.wfile.write(body)

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 18788
    ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
