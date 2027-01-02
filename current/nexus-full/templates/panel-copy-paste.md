# 面板一条命令启动

面板真代码在仓库根目录的 `panel/`，不用再把规格整段发给构建器猜实现。

```bash
python3 panel/server.py --port 8765
```

浏览器打开 `http://127.0.0.1:8765/`。验收：

```bash
python3 panel/test_panel.py
bash tools/run_checks.sh
```

状态默认写到 `panel/data/state.json`（已 gitignore，不提交真实账本）。API 清单与陌生 Muse 全程验收命令见 `panel/README.md`；紧凑面板数值规格见 `docs/compact-panel.md`。
