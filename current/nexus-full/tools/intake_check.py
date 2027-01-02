#!/usr/bin/env python3
import sys,json
t=" ".join(sys.argv[1:])
kw=["设计","机制","优化","架构","选型","协作","方案","怎么预防","流程"]
hit=[k for k in kw if k in t]
print(json.dumps({"consult":len(hit)>=1,"card":len(hit)>=1,"hits":hit,"rule":"命中先顾问五问+建卡判定再答"},ensure_ascii=False))
