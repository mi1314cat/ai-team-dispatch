#!/usr/bin/env python3
"""Minimal agent worker: let a trusted model do real file work, safely.

Tools given to the model: list/read/write/edit files and run shell
commands, all inside one task directory (path cage, symlinks checked).
Never given: credentials, production machines, outbound messaging,
git push -- commands touching those are refused.

Any OpenAI-compatible chat API works. Configure by environment:
  AGENT_WORKER_API_KEY   API key (never put it in code or task text)
  AGENT_WORKER_BASE_URL  API base; default https://api.openai.com/v1,
                         valid only for an official OpenAI key
  AGENT_WORKER_MODEL     model name (or pass --model); no default, required

If only a key is provided, do not guess BASE_URL/MODEL: confirm both
with the owner first (the BASE_URL default fits OpenAI keys only).

Usage:
  agent_worker.py --workdir DIR --model MODEL --task "do X, write result.md"
  agent_worker.py --workdir DIR --model MODEL --task-file task.md
  agent_worker.py --selftest     # no API needed
"""
import argparse, json, os, re, subprocess, sys, time
import urllib.request, urllib.error
from pathlib import Path

DENY = re.compile(
    r"(\.ssh|id_ed25519|credentials|api[_-]?key|secret|sudo\b|git\s+push"
    r"|ssh\s|scp\s|curl\s|wget\s|rm\s+-rf\s+/|mkfs|shutdown|reboot)", re.I)

TOOLS = [
    {"type": "function", "function": {
        "name": "list_files", "description": "List files in the work directory.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "read_file", "description": "Read a text file (truncated to 4000 chars).",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}},
                       "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "write_file", "description": "Write text to a file, creating folders inside the work directory.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "content": {"type": "string"}},
                       "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "edit_file", "description": "Replace exact old_text with new_text in a file.",
        "parameters": {"type": "object",
                       "properties": {"path": {"type": "string"},
                                      "old_text": {"type": "string"},
                                      "new_text": {"type": "string"}},
                       "required": ["path", "old_text", "new_text"]}}},
    {"type": "function", "function": {
        "name": "run_command",
        "description": "Run a shell command in the work directory (build/test). 120s timeout. No ssh/sudo/git push/network/credentials.",
        "parameters": {"type": "object", "properties": {"command": {"type": "string"}},
                       "required": ["command"]}}},
]


class Cage:
    """All file access stays inside the task directory."""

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
        out = [str(p.relative_to(self.root))
               for p in sorted(self.root.rglob("*")) if p.is_file()]
        return "\n".join(out) or "(empty)"

    def read_file(self, path):
        text = self.resolve(path).read_text(encoding="utf-8", errors="replace")
        return text[:4000] + ("\n[truncated]" if len(text) > 4000 else "")

    def write_file(self, path, content):
        p = self.resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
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
            return "error: command touches core tools (credentials/ssh/push/network), refused"
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
               "HOME": str(self.root), "LANG": "C.UTF-8", "TERM": "dumb"}
        try:
            r = subprocess.run(["bash", "-c", command], cwd=self.root, env=env,
                               capture_output=True, text=True, timeout=120)
            return f"exit={r.returncode}\n{(r.stdout + r.stderr)[:6000]}"
        except subprocess.TimeoutExpired:
            return "error: command timed out after 120s"


def call_api(base_url, api_key, model, messages, timeout=120):
    payload = {"model": model, "messages": messages, "tools": TOOLS,
               "tool_choice": "auto", "max_tokens": 16000}
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions",
        data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Authorization", "Bearer " + api_key)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:1200]


def run(workdir, model, task, max_steps):
    api_key = os.environ.get("AGENT_WORKER_API_KEY", "")
    base_url = os.environ.get("AGENT_WORKER_BASE_URL",
                              "https://api.openai.com/v1")
    if not api_key:
        print("error: set AGENT_WORKER_API_KEY first", file=sys.stderr)
        return 2
    cage = Cage(workdir)
    log_path = Path(str(cage.root) + ".agent-log.jsonl")

    def log(event):
        event["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")
        print(json.dumps(event, ensure_ascii=False), flush=True)

    messages = [
        {"role": "system", "content":
         "You are a worker agent with file and shell tools. Complete the task "
         "in the work directory. Read inputs before writing, run tests when "
         "you change code. When done, reply with a short summary and the "
         "key result. Never claim success you did not verify."},
        {"role": "user", "content": task},
    ]
    seen, total_tokens = {}, 0
    log({"event": "start", "model": model, "workdir": str(cage.root),
         "max_steps": max_steps})
    dispatch = {"list_files": lambda a: cage.list_files(),
                "read_file": lambda a: cage.read_file(a["path"]),
                "write_file": lambda a: cage.write_file(a["path"], a["content"]),
                "edit_file": lambda a: cage.edit_file(a["path"], a["old_text"], a["new_text"]),
                "run_command": lambda a: cage.run_command(a["command"])}
    for step in range(1, max_steps + 1):
        status, resp = call_api(base_url, api_key, model, messages)
        if status != 200 or not isinstance(resp, dict):
            log({"event": "api_error", "step": step, "http": status,
                 "body": str(resp)[:500]})
            return 1
        total_tokens += (resp.get("usage") or {}).get("total_tokens") or 0
        msg = ((resp.get("choices") or [{}])[0].get("message") or {})
        tool_calls = msg.get("tool_calls") or []
        if not tool_calls:
            log({"event": "done", "step": step, "total_tokens": total_tokens,
                 "final": str(msg.get("content"))[:1000]})
            return 0
        messages.append(msg)
        for tc in tool_calls:
            fn = tc.get("function") or {}
            name, raw = fn.get("name"), fn.get("arguments") or "{}"
            seen[name + raw] = seen.get(name + raw, 0) + 1
            if seen[name + raw] >= 3:
                log({"event": "loop_detected", "step": step, "tool": name})
                return 1
            try:
                result = dispatch[name](json.loads(raw))
            except Exception as e:
                result = f"error: {e}"
            log({"event": "tool", "step": step, "tool": name,
                 "args": raw[:300], "result": str(result)[:300]})
            messages.append({"role": "tool", "tool_call_id": tc.get("id"),
                             "content": str(result)})
    log({"event": "step_limit", "max_steps": max_steps,
         "total_tokens": total_tokens})
    return 1


def selftest():
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        cage = Cage(d)
        cage.write_file("a/b.txt", "hello world")
        assert cage.read_file("a/b.txt") == "hello world"
        assert "a/b.txt" in cage.list_files()
        cage.edit_file("a/b.txt", "world", "worker")
        assert cage.read_file("a/b.txt") == "hello worker"
        for bad in ["../escape.txt", "/etc/passwd", "a/../../escape.txt"]:
            try:
                cage.resolve(bad)
                raise AssertionError(f"cage failed: {bad}")
            except ValueError:
                pass
        link = Path(d) / "link"
        try:
            os.symlink("/etc", link)
            try:
                cage.resolve("link/passwd")
                raise AssertionError("symlink escape")
            except ValueError:
                pass
        except OSError:
            pass
        assert cage.run_command("echo hi").startswith("exit=0")
        assert "refused" in cage.run_command("git push origin main")
        assert "refused" in cage.run_command("cat ~/.ssh/id_ed25519")
    print("selftest OK: write/read/edit/list, cage blocks ../, absolute "
          "and symlink escapes, shell runs, push/credential commands refused")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--workdir", help="task directory (model is caged inside)")
    ap.add_argument("--model", default=os.environ.get("AGENT_WORKER_MODEL"),
                    help="model name (or AGENT_WORKER_MODEL)")
    ap.add_argument("--task", help="task text for the model")
    ap.add_argument("--task-file", help="file containing the task text")
    ap.add_argument("--max-steps", type=int, default=20)
    ap.add_argument("--selftest", action="store_true",
                    help="run local checks, no API needed")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if not (a.workdir and a.model and (a.task or a.task_file)):
        ap.error("--workdir, --model and --task/--task-file are required")
    task = a.task or Path(a.task_file).read_text(encoding="utf-8")
    sys.exit(run(a.workdir, a.model, task, a.max_steps))
