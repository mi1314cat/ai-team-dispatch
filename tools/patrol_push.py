#!/usr/bin/env python3
"""巡检自动推进模块：输入卡片JSON，输出催办/指派/升级动作。无平台绑定，任何调度室可接。
用法: patrol_push.py cards.json [--now ISO]  卡字段: id,status,executor,ballHolder,updatedAt,readySince,reviewSince
输出JSON actions: wake(唤醒球主)/assign(指派空执行者)/escalate(升级要紧)/gate_red(时效门禁红)
"""
import json,sys
from datetime import datetime,timezone
def parse(t):
    return datetime.fromisoformat(t.replace('Z','+00:00')) if t else None
def main():
    if len(sys.argv)<2 or sys.argv[1] in ('-h','--help'):
        print(__doc__); print('退出码: 0=无动作 2=有催办/指派/升级动作或用法错误'); return 0 if len(sys.argv)>1 else 2
    try: data=json.load(open(sys.argv[1]))
    except Exception as e: print(f'读取失败: {e}',file=sys.stderr); return 2
    now=datetime.now(timezone.utc)
    if '--now' in sys.argv: now=parse(sys.argv[sys.argv.index('--now')+1])
    # 兼容三种输入: [卡...] / {cards:[...]} / 面板或调度室状态 {tasks:[...]}
    cards=data if isinstance(data,list) else (data.get('cards') or data.get('tasks') or [])
    if not isinstance(cards,list): print('输入须为卡数组或含 cards/tasks 的状态JSON',file=sys.stderr); return 2
    acts=[]; done=sum(1 for c in cards if c.get('status')=='done')
    for c in cards:
        age=(now-parse(c.get('updatedAt'))).total_seconds()/60 if c.get('updatedAt') else 999
        if c.get('status')=='ready' and age>30:
            acts.append({'action':'assign' if not c.get('executor') else 'wake','card':c['id'],'target':c.get('executor') or c.get('ballHolder'),'reason':f'Ready {age:.0f}分钟未开工'})
        if c.get('status')=='running' and age>30:
            acts.append({'action':'wake','card':c['id'],'target':c.get('ballHolder'),'reason':f'Running {age:.0f}分钟无事件'})
            if age>60: acts.append({'action':'escalate','card':c['id'],'reason':'超时60分钟升级要紧'})
        if c.get('status')=='review' and age>30:
            acts.append({'action':'wake','card':c['id'],'target':'reviewer','reason':f'Review {age:.0f}分钟无人验收'})
    if cards and done==0: acts.append({'action':'gate_red','reason':'0完成，时效门禁红，不许全绿'})
    print(json.dumps({'actions':acts,'done':done},ensure_ascii=False))
    return 2 if acts else 0
if __name__=='__main__': sys.exit(main())
