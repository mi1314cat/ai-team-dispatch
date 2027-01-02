# 调度最小核心 v0.1

给一个 Muse 用的最小调度包：不搭面板、不建系统，先让一件真活流过去。
全包 5 个文件，读完约 10 分钟，装完不超过 30 分钟。

| 文件 | 用途 |
|---|---|
| LEDGER.template.md | 一页总账模板，唯一真相源 |
| RULES.md | 7 条规则，贴进常驻指令 |
| CARD.template.md | 大活才用的 6 字段卡 |
| agent_worker.py | 让信任模型真执行文件活的工具 |
| README.md | 本文件 |

## 安装（30 分钟内）

1. 定团队工作目录（如 `~/workspace/ai-team/`）：总账放根目录 `LEDGER.md`，任务卡放 `cards/`，归档卡放 `archive/`，每件活的执行目录固定为 `tasks/<任务名>/`，验收后的产物移入 `deliverables/<任务名>/`。把 `LEDGER.template.md` 复制为 `LEDGER.md`，填入手头真实任务：干中最多 3 条，其余进等主人/搁置。（10 分钟）
2. 把 `RULES.md` 全文贴进你的常驻指令。（2 分钟）
3. 配信任模型（OpenAI 兼容接口即可），三个环境变量写全，密钥只放环境变量，不进文件、不进聊天、不进任务文本：

   ```bash
   export AGENT_WORKER_API_KEY="<你的Key>"
   export AGENT_WORKER_BASE_URL="https://api.example.com/v1"
   export AGENT_WORKER_MODEL="<模型名>"
   ```

   Key 来源顺序：先查主人已有资产/已连接服务里有没有现成的信任模型接口，有就用那个；没有再请主人提供，主人通过安全方式给你。禁止自己注册新账号、禁止自己找免费 Key 凑数。
   主人只给 Key、没给 BASE_URL/MODEL 时不许猜：向主人确认这两项再跑。代码里 BASE_URL 默认值是 `https://api.openai.com/v1`，仅当 Key 是 OpenAI 官方的才可直接用；MODEL 无默认值，必须主人给（或已连接服务里查到）。
   无 Key/没配好时不整活停等：能本方干的先接管干完，卡证据标「信任模型未测」，配置缺口记总账「等主人」；只有活本身必须用信任模型（如验收对象就是派活通道）才停等。不要假装派过活。（10 分钟）
4. 跑自测确认工具可用：`python3 agent_worker.py --selftest`。（1 分钟）

## 第一天跑通

1. 从总账干中挑一件真活。超过半天或多人协作的，用 CARD.template.md 建一张卡；小的直接干。
2. 派信任模型执行，产物必须落盘。workdir 约定死：团队目录下 `tasks/<任务名>/`，输入材料复制进其 `input/` 子目录（worker 只能看 workdir 内，看不到外面），产物落 workdir 根目录：
   `python3 agent_worker.py --workdir ./tasks/<任务名> --model <模型名> --task "<任务包：目标、范围、验收标准，输入在 input/，产物写根目录>"`
3. 你亲自验收产物：跑它的测试、看它的输出，证据写进卡里，实测/未测分清。
4. 通过就把产物从 `tasks/<任务名>/` 移入团队目录 `deliverables/<任务名>/`（卡里记产物路径，workdir 保留日志与中间物），总账移到已完成、卡归档（状态改「已完成」+ 卡文件移入 `archive/`，不删除）；不过就打回返工，同一张卡继续。
5. 向主人汇报只报总账：干中几条、谁在干什么、等谁。

这一圈跑通，方案就算装上了。跑不通，问题当场暴露在具体一步，改那一步，不要先搭架子。

## 验收

工具自测（无需 API）实测输出：

```
$ python3 agent_worker.py --selftest
selftest OK: write/read/edit/list, cage blocks ../, absolute and symlink escapes, shell runs, push/credential commands refused
exit=0
```

方案本身的验收不是文件齐全，是真实吞吐：主人当场给一件真活，你只看本包，
限时跑通「填总账→派信任模型真干→验收→归档→报总账」，次日第二件无指导
重复跑通。做不到就改包，不许用「文件已补齐」代替。

## 边界

agent_worker 只给任务目录内的文件列/读/写/改和终端；密钥、生产机、
对外发送、git push、网络命令一律拒绝。模型产物未经你验收不算完成。
