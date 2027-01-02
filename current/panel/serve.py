#!/usr/bin/env python3
"""面板一条命令启动: python3 panel/serve.py [数据目录] [端口]
先生成 panel-data.json 再起本地服务(只绑 127.0.0.1)。"""
import http.server, socketserver, subprocess, sys
from pathlib import Path
here = Path(__file__).resolve().parent
datadir = sys.argv[1] if len(sys.argv) > 1 else str(here.parent)
port = int(sys.argv[2]) if len(sys.argv) > 2 else 18787
subprocess.run([sys.executable, str(here / "gen_panel_data.py"), datadir], check=False)
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(here), **k)
    def log_message(self, *a): pass
    def do_GET(self):
        # 事件/总账登记后自动刷新:数据源比 panel-data 新则重生成
        if self.path.split("?")[0].endswith("panel-data.json"):
            out = here / "panel-data.json"
            srcs = [Path(datadir)/n for n in ("events.jsonl","LEDGER.md","scores.jsonl","TRUSTED-MODELS.md")]
            if not out.exists() or any(x.exists() and x.stat().st_mtime > out.stat().st_mtime for x in srcs):
                subprocess.run([sys.executable, str(here/"gen_panel_data.py"), datadir], check=False)
        super().do_GET()
with socketserver.TCPServer(("127.0.0.1", port), H) as s:
    print(f"调度室面板: http://127.0.0.1:{port}/  (Ctrl+C 停)")
    s.serve_forever()
