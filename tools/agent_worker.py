#!/usr/bin/env python3
"""External-model agent worker: sandboxed file tools + tool-call loop.

Generic OpenAI-compatible channel via environment variables only
(no bundled account, provider, model, or platform credential helper):
  DISPATCH_API_BASE   e.g. https://api.example.com/v1
  DISPATCH_API_KEY    your API key (env only; never in code/logs)
  DISPATCH_MODEL      default model name (or pass --model)

- tools: list_files / read_file / write_file / edit_file / run_command.
- path cage: every path resolved (symlinks included) must stay in workdir.
- caps: max steps (default 20), per-request timeout, read truncation.
- loop detection: same tool call 3 times stops the run.
- log: JSON lines beside the workdir (<workdir>.agent-log.jsonl).
Only send content your data policy allows to external models; secrets
themselves are never sent.

Usage:
  DISPATCH_API_BASE=... DISPATCH_API_KEY=... DISPATCH_MODEL=... \
  agent_worker.py --workdir DIR --task "read input.txt, sum numbers, write result.txt"
  agent_worker.py --workdir DIR --task-file task.md --model your-model --max-steps 12
  agent_worker.py --selftest
  agent_worker.py --help
"""
import argparse, json, os, re, subprocess, sys, time, urllib.request, urllib.error
from pathlib import Path

# Core tools never given to external models:
# credentials/secrets, production machine, outbound messaging, git push.
DENY = re.compile(r"(\.ssh|id_ed25519|credentials|secure.?vault|sudo\b|git\s+push|ssh\s|scp\s|rm\s+-rf\s+/|mkfs|shutdown|reboot)", re.I)

TOOLS = [
    {"type": "function", "function": {
        "name": "list_files",
        "description": "List files in the work directory (relative paths).",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "read_file",
        "description": "Read a text file in the work directory. Content is truncated to 4000 characters.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "Write text content to a file in the work directory, creating parent folders inside it.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file",
        "description": "Replace exact old_text with new_text in a file in the work directory.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "old_text": {"type": "string"},
                                      "new_text": {"type": "string"}},
                       "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "run_command",
        "description": "Run a shell command in the work directory (build, test, git status/diff). Timeout 120s, output truncated. No ssh/sudo/git push/credentials.",
        "parameters": {"type": "object",
                       "properties": {"command": {"type": "string"}},
                       "required": ["command"]}}},
]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        raise RuntimeError("redirect refused")

class Cage:
    def __init__(self, workdir):
        self.root = Path(workdir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
    def resolve(self, rel):
        if not isinstance(rel, str) or not rel.strip():
            raise ValueError("empty path")
        p = (self.root / rel).resolve()
        if p != self.root and self.root not in p.parents:
            raise ValueError(f"path escapes workdir: {rel}")
        return p
    def list_files(self):
        out = []
        for p in sorted(self.root.rglob("*")):
            if p.is_file():
                out.append(str(p.relative_to(self.root)))
        return "\n".join(out) or "(empty)"
    def read_file(self, path):
        p = self.resolve(path)
        text = p.read_text(encoding="utf-8", errors="replace")
        return text[:4000] + ("\n[truncated]" if len(text) > 4000 else "")
    def write_file(self, path, content):
        p = self.resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        # re-check after mkdir in case a symlink appeared
        if self.root not in p.resolve().parents and p.resolve() != self.root:
            raise ValueError(f"path escapes workdir: {path}")
        p.write_text(str(content), encoding="utf-8")
        return f"wrote {path} ({len(str(content))} chars)"
    def edit_file(self, path, old_text, new_text):
        p = self.resolve(path)
        text = p.read_text(encoding="utf-8")
        if old_text not in text:
            raise ValueError("old_text not found")
        p.write_text(text.replace(old_text, new_text, 1), encoding="utf-8")
        return f"edited {path}"
    def run_command(self, command):
        if DENY.search(command):
            return "error: command touches core tools (credentials/ssh/push/sudo), refused"
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(self.root),
               "LANG": "C.UTF-8", "TERM": "dumb"}
        try:
            r = subprocess.run(["bash", "-c", command], cwd=self.root, env=env,
                               capture_output=True, text=True, timeout=120)
            out = (r.stdout + r.stderr)[:6000]
            return f"exit={r.returncode}\n{out}"
        except subprocess.TimeoutExpired:
            return "error: command timed out after 120s"

def call_api(base_url, api_key, model, messages, timeout=120):
    """OpenAI-compatible chat/completions call. Key comes from env only."""
    payload = {"model": model, "messages": messages, "tools": TOOLS,
               "tool_choice": "auto", "max_tokens": 16000}
    url = base_url.rstrip("/") + "/chat/completions"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST")
    req.add_header("User-Agent", "dispatch-agent-worker/1.0")
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:1200]

def run(base_url, api_key, model, workdir, task, max_steps):
    cage = Cage(workdir)
    log_path = Path(str(cage.root) + ".agent-log.jsonl")
    def log(event):
        event["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        print(json.dumps(event, ensure_ascii=False), flush=True)
    messages = [
        {"role": "system", "content":
         "You are a worker agent with file and shell tools. Complete the task in the "
         "work directory. Read inputs before writing. When done, reply with a "
         "short summary of what you wrote and the key result."},
        {"role": "user", "content": task},
    ]
    seen = {}
    total_tokens = 0
    log({"event": "start", "model": model,
         "workdir": str(cage.root), "max_steps": max_steps})
    for step in range(1, max_steps + 1):
        status, resp = call_api(base_url, api_key, model, messages)
        if status != 200 or not isinstance(resp, dict):
            log({"event": "api_error", "step": step, "http": status,
                 "body": str(resp)[:500]})
            return 1
        usage = resp.get("usage") or {}
        total_tokens += usage.get("total_tokens") or 0
        choice = (resp.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            log({"event": "done", "step": step, "total_tokens": total_tokens,
                 "final": str(msg.get("content"))[:1000]})
            return 0
        messages.append(msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name, raw_args = fn.get("name"), fn.get("arguments") or "{}"
            key = name + raw_args
            seen[key] = seen.get(key, 0) + 1
            if seen[key] >= 3:
                log({"event": "loop_detected", "step": step, "tool": name})
                return 1
            try:
                args = json.loads(raw_args)
                if name == "list_files":
                    result = cage.list_files()
                elif name == "read_file":
                    result = cage.read_file(args["path"])
                elif name == "write_file":
                    result = cage.write_file(args["path"], args["content"])
                elif name == "edit_file":
                    result = cage.edit_file(args["path"], args["old_text"], args["new_text"])
                elif name == "run_command":
                    result = cage.run_command(args["command"])
                else:
                    result = f"error: unknown tool {name}"
            except Exception as e:
                result = f"error: {e}"
            log({"event": "tool", "step": step, "tool": name,
                 "args": raw_args[:300], "result": str(result)[:300]})
            messages.append({"role": "tool", "tool_call_id": tc.get("id"),
                             "content": str(result)})
    log({"event": "step_limit", "max_steps": max_steps,
         "total_tokens": total_tokens})
    return 1

def selftest():
    import tempfile, os
    with tempfile.TemporaryDirectory() as d:
        cage = Cage(d)
        cage.write_file("a/b.txt", "hello")
        assert cage.read_file("a/b.txt") == "hello"
        assert "a/b.txt" in cage.list_files()
        for bad in ["../escape.txt", "/etc/passwd", "a/../../escape.txt"]:
            try:
                cage.resolve(bad); raise AssertionError(f"cage failed: {bad}")
            except ValueError:
                pass
        link = Path(d) / "link"
        try:
            os.symlink("/etc", link)
            try:
                cage.resolve("link/passwd"); raise AssertionError("symlink escape")
            except ValueError:
                pass
        except OSError:
            pass
    print("selftest OK: cage blocks ../, absolute and symlink escapes")
    return 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="外部模型工具循环 worker（OpenAI 兼容，env 通道："
                    "DISPATCH_API_BASE / DISPATCH_API_KEY / DISPATCH_MODEL）")
    ap.add_argument("--model", default=None, help="覆盖 DISPATCH_MODEL")
    ap.add_argument("--workdir", help="任务目录（路径牢笼根）")
    ap.add_argument("--task", help="任务文本")
    ap.add_argument("--task-file", help="任务文件路径")
    ap.add_argument("--max-steps", type=int, default=20)
    ap.add_argument("--selftest", action="store_true",
                    help="只测路径牢笼，不需要任何 env 通道")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    base_url = os.environ.get("DISPATCH_API_BASE", "")
    api_key = os.environ.get("DISPATCH_API_KEY", "")
    model = a.model or os.environ.get("DISPATCH_MODEL", "")
    if not base_url or not api_key or not model:
        print("error: 未配置通道。设 DISPATCH_API_BASE / DISPATCH_API_KEY / "
              "DISPATCH_MODEL 环境变量（key 只走环境变量，不写进代码）。"
              "本工具不自带账号；只测牢笼可跑 --selftest，看用法跑 --help。",
              file=sys.stderr)
        sys.exit(2)
    if not a.workdir or bool(a.task) == bool(a.task_file):
        print("error: 需要 --workdir，且 --task 与 --task-file 必须二选一",
              file=sys.stderr)
        sys.exit(2)
    task = a.task or Path(a.task_file).read_text(encoding="utf-8")
    sys.exit(run(base_url, api_key, model, a.workdir, task, a.max_steps))
