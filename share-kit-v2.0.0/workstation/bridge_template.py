#!/usr/bin/env python3
"""Generic local bridge: OpenCode workstation -> your provider.
Binds 127.0.0.1 only. Two auth modes:
 A) Muse connector surrogate (key stays in Secure Vault, never on disk):
    set BRIDGE_CONNECTOR=custom.<your-connector> and BRIDGE_ALLOWED_HOST=<api host>
 B) Plain env key (your own key in environment, never in files):
    set BRIDGE_API_KEY in env.
Set BRIDGE_UPSTREAM=https://<api host>/v1  BRIDGE_PORT=18789
Forwards chat/completions incl. tools; SSE synthesized for stream clients.
Logs: method/path only."""
import json, os, sys, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
UP = os.environ.get("BRIDGE_UPSTREAM", "").rstrip("/")
PORT = int(os.environ.get("BRIDGE_PORT", "18789"))
CONN = os.environ.get("BRIDGE_CONNECTOR", "")
HOST = os.environ.get("BRIDGE_ALLOWED_HOST", "")
KEY = os.environ.get("BRIDGE_API_KEY", "")
assert UP, "set BRIDGE_UPSTREAM"
def upstream(path, payload=None):
    headers = {"Accept": "application/json"}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode(); headers["Content-Type"] = "application/json"
    if KEY: headers["Authorization"] = "Bearer " + KEY
    req = urllib.request.Request(UP + path, data=data, headers=headers,
                                 method="POST" if data else "GET")
    if CONN:
        sys.path.insert(0, "/opt/muse/skills/custom-connector-setup/bin")
        from dynamic_credentials import add_surrogate_to_request, read_json_response
        add_surrogate_to_request(req, CONN, allowed_hosts=[HOST])
        with urllib.request.urlopen(req, timeout=300) as r:
            return read_json_response(r)
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.loads(r.read())
class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a): sys.stderr.write("bridge %s %s\n" % (self.command, self.path))
    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        try: self._json(200, upstream("/models"))
        except Exception as e: self._json(502, {"error": str(e)[:300]})
    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            stream = bool(req.pop("stream", False)); req.pop("stream_options", None)
            resp = upstream("/chat/completions", req)
            if not stream: return self._json(200, resp)
            msg = resp["choices"][0]["message"]
            chunk = {"id": resp.get("id", "x"), "object": "chat.completion.chunk",
                     "model": resp.get("model", ""), "choices": [{"index": 0, "delta": msg,
                     "finish_reason": resp["choices"][0].get("finish_reason", "stop")}]}
            body = ("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n\n").encode()
            self.send_response(200); self.send_header("Content-Type", "text/event-stream")
            self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
        except Exception as e: self._json(502, {"error": str(e)[:300]})
if __name__ == "__main__":
    print(f"bridge 127.0.0.1:{PORT} -> {UP}", file=sys.stderr)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
