"""最小外部模型工具循环骨架。
只演示结构：凭据由调用方通过连接器/环境注入，本文件不保存密钥。
默认工具 list_files/read_file/write_file；不提供 exec。
"""
from pathlib import Path
import json

MAX_STEPS = 12
MAX_READ_CHARS = 4000
MAX_WRITE_CHARS = 20000

TOOLS = [
    {"type": "function", "function": {"name": "list_files", "description": "List files in task dir", "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}},
    {"type": "function", "function": {"name": "read_file", "description": "Read a UTF-8 file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"], "additionalProperties": False}}},
    {"type": "function", "function": {"name": "write_file", "description": "Write a UTF-8 file", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"], "additionalProperties": False}}},
]

def safe_path(root: Path, rel: str) -> Path:
    root = root.resolve()
    target = (root / rel).resolve()  # resolve 同时处理 .. 与符号链接
    if root != target and root not in target.parents:
        raise ValueError("path escapes task dir")
    return target

def run_tool(root: Path, name: str, args: dict) -> str:
    if name == "list_files":
        return json.dumps(sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()))
    if name == "read_file":
        text = safe_path(root, args["path"]).read_text(encoding="utf-8")
        return text[:MAX_READ_CHARS] + (chr(10) + "[truncated]" if len(text) > MAX_READ_CHARS else "")
    if name == "write_file":
        content = args["content"]
        if len(content) > MAX_WRITE_CHARS:
            raise ValueError("content too large")
        path = safe_path(root, args["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return "written"
    raise ValueError(f"tool not allowed: {name}")

def run_loop(client, model: str, task_dir: str, prompt: str) -> dict:
    """client 须提供 OpenAI 兼容 chat.completions.create；超时由调用方设置，建议 120 秒。"""
    root = Path(task_dir).resolve(); root.mkdir(parents=True, exist_ok=True)
    messages = [{"role": "system", "content": "Use tools only inside the task dir. Do not invent missing data."},
                {"role": "user", "content": prompt}]
    seen = {}
    usage_total = None
    for step in range(1, MAX_STEPS + 1):
        resp = client.chat.completions.create(model=model, messages=messages, tools=TOOLS, max_tokens=4096)
        usage_total = getattr(resp, "usage", None)  # 调用方应累计并写入工单；未知写“不明”
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True) if hasattr(msg, "model_dump") else {"role": "assistant", "content": msg.content or ""})
        calls = getattr(msg, "tool_calls", None) or []
        if not calls:
            return {"status": "done", "steps": step, "content": msg.content or "", "usage": str(usage_total or "不明")}
        for call in calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError as exc:
                result = f"ERROR: invalid arguments JSON: {exc}"
                args = {}
            else:
                key = (call.function.name, json.dumps(args, sort_keys=True, ensure_ascii=False))
                seen[key] = seen.get(key, 0) + 1
                if seen[key] >= 3:
                    return {"status": "blocked", "steps": step, "content": "repeated same tool call", "usage": str(usage_total or "不明")}
                try:
                    result = run_tool(root, call.function.name, args)
                except Exception as exc:  # 回喂错误让模型修正，不崩溃
                    result = f"ERROR: {type(exc).__name__}: {exc}"
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})
    return {"status": "blocked", "steps": MAX_STEPS, "content": "step limit reached", "usage": str(usage_total or "不明")}
