#!/usr/bin/env python3
"""联邦工单防双停巡检：输入工单状态JSON，输出催办/降级/双停报警动作。无平台绑定。

规则（docs/federation-receipts.md「球权防双停」的代码实现）：
- 传球未 ACK，球仍归原方（effectiveBallHolder=sender），不许原方以为已交出就停工。
- ACK 超时产出 chase_ack + open_parallel_slice（原方开并行切片，不等对方）。
- 持球租约：accepted/running 以 leaseExpiresAt 或 lastProgressAt+lease 分钟为准，
  过期产出 chase_progress。
- 二次催办（chaseCount>=2）后仍无 ACK/进展且距上次催办超间隔，产出
  degrade_takeover：标对方疑似离线、球转回原方、原方推进可做部分（provisional，
  对方回来后补真验收），只阻塞翻默认/发布，不阻塞开发。
- 双停检测：双方都在等对方（senderState/receiverState 均为 waiting）、或无球主、
  或双方都无进展且无并行切片 -> double_stop_alarm 升级双方总经理。
- submitted 超时未验收催发起方；closed 不产动作；正常不误报。

用法: federation_lease.py tickets.json [--now ISO] [--ack-minutes 30]
      [--lease-minutes 30] [--chase-interval-minutes 30]
      federation_lease.py --selftest
输入: {"tickets":[{id,project,sender,receiver,ballHolder,status,
  sentAt,ackAt,acceptedAt,lastProgressAt,leaseExpiresAt,submittedAt,
  chaseCount,lastChaseAt,parallelSliceActive,senderState,receiverState}]}
status: sent|received|accepted|running|submitted|blocked|closed
输出JSON actions；退出码 0 无动作 / 2 有动作 / 1 用法或输入错误。
"""
import json, sys
from datetime import datetime, timezone, timedelta

def parse(t):
    return datetime.fromisoformat(t.replace('Z', '+00:00')) if t else None

def mins(now, t):
    return (now - t).total_seconds() / 60 if t else None

def check(tickets, now, ack_m=30, lease_m=30, chase_m=30):
    acts = []
    for t in tickets:
        st = t.get('status')
        if st in ('closed', 'cancelled', 'failed'):
            continue
        sender, receiver = t.get('sender'), t.get('receiver')
        ack_at, sent_at = parse(t.get('ackAt')), parse(t.get('sentAt'))
        last_prog = parse(t.get('lastProgressAt')) or parse(t.get('acceptedAt')) or ack_at
        chase_count = int(t.get('chaseCount') or 0)
        last_chase = parse(t.get('lastChaseAt'))
        since_chase = mins(now, last_chase)
        # 有效球主：未ACK球归原方；已ACK归接活方；已交回归发起方验收
        if st == 'sent' and not ack_at:
            holder = sender
        elif st == 'submitted':
            holder = sender
        else:
            holder = t.get('ballHolder') or receiver
        def add(action, target, reason, age=None):
            acts.append({'action': action, 'ticket': t.get('id'), 'project': t.get('project'),
                         'target': target, 'effectiveBallHolder': holder,
                         'reason': reason, 'ageMinutes': round(age) if age is not None else None})
        # 双停：双方互等 / 无球主
        if t.get('senderState') == 'waiting' and t.get('receiverState') == 'waiting':
            add('double_stop_alarm', 'both_gm', '双方都在等对方，双停')
            continue
        if not holder:
            add('double_stop_alarm', 'both_gm', '工单无球主，无人认领')
            continue
        degraded = chase_count >= 2 and (since_chase is None or since_chase > chase_m)
        if st == 'sent' and not ack_at:
            age = mins(now, sent_at)
            if age is not None and age > ack_m:
                if degraded:
                    add('degrade_takeover', sender,
                        f'ACK超时{age:.0f}分钟且已催办{chase_count}次无回执：标对方疑似离线，球转回原方推进可做部分(provisional)，通知归属会话', age)
                else:
                    add('chase_ack', receiver, f'发送{age:.0f}分钟无ACK，球仍归原方', age)
                    if not t.get('parallelSliceActive'):
                        add('open_parallel_slice', sender, '等对方期间原方必须开并行切片，不停工', age)
            continue
        if st in ('accepted', 'running', 'received', 'blocked'):
            lease_exp = parse(t.get('leaseExpiresAt')) or (
                last_prog + timedelta(minutes=lease_m) if last_prog else None)
            age = mins(now, last_prog)
            if lease_exp and now > lease_exp:
                if degraded:
                    add('degrade_takeover', sender,
                        f'持球租约过期、无进展{age:.0f}分钟且已催办{chase_count}次：标对方疑似离线，球转回原方推进可做部分(provisional)', age)
                else:
                    add('chase_progress', holder, f'持球租约过期，无进展{age:.0f}分钟', age)
                    if not t.get('parallelSliceActive'):
                        add('open_parallel_slice', sender, '等对方期间原方必须开并行切片，不停工', age)
            continue
        if st == 'submitted':
            age = mins(now, parse(t.get('submittedAt')) or last_prog)
            if age is not None and age > ack_m:
                add('chase_review', sender, f'已交回{age:.0f}分钟无人验收，球在发起方', age)
    return acts

def selftest():
    now = parse('2027-01-02T12:00:00Z')
    base = {'project': 'demo', 'sender': 'team-a', 'receiver': 'team-b'}
    cases = [
        ('正常传球不误报', [dict(base, id='F1', status='running', ballHolder='team-b',
            sentAt='2027-01-02T11:00:00Z', ackAt='2027-01-02T11:05:00Z',
            lastProgressAt='2027-01-02T11:50:00Z')], []),
        ('ACK超时催办+并行切片', [dict(base, id='F2', status='sent',
            sentAt='2027-01-02T11:00:00Z', chaseCount=0)], ['chase_ack', 'open_parallel_slice']),
        ('二次催办无ACK降级接管', [dict(base, id='F3', status='sent',
            sentAt='2027-01-02T09:00:00Z', chaseCount=2,
            lastChaseAt='2027-01-02T11:00:00Z')], ['degrade_takeover']),
        ('持球租约过期催进展', [dict(base, id='F4', status='running', ballHolder='team-b',
            ackAt='2027-01-02T10:00:00Z', lastProgressAt='2027-01-02T10:30:00Z',
            chaseCount=0, parallelSliceActive=True)], ['chase_progress']),
        ('双停报警', [dict(base, id='F5', status='accepted', ballHolder='team-b',
            senderState='waiting', receiverState='waiting',
            lastProgressAt='2027-01-02T11:55:00Z')], ['double_stop_alarm']),
        ('已关闭不误报', [dict(base, id='F6', status='closed',
            sentAt='2027-01-01T00:00:00Z')], []),
    ]
    ok = True
    for name, tickets, expect in cases:
        got = [a['action'] for a in check(tickets, now)]
        passed = got == expect
        ok &= passed
        print(f"{'PASS' if passed else 'FAIL'} {name}: expect={expect} got={got}")
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1

def main():
    if '--selftest' in sys.argv:
        return selftest()
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr); return 1
    try:
        data = json.load(open(sys.argv[1]))
    except Exception as e:
        print(f'输入错误: {e}', file=sys.stderr); return 1
    now = datetime.now(timezone.utc)
    def opt(name, default):
        return float(sys.argv[sys.argv.index(name) + 1]) if name in sys.argv else default
    if '--now' in sys.argv:
        now = parse(sys.argv[sys.argv.index('--now') + 1])
    tickets = data.get('tickets', data if isinstance(data, list) else [])
    acts = check(tickets, now, opt('--ack-minutes', 30),
                 opt('--lease-minutes', 30), opt('--chase-interval-minutes', 30))
    print(json.dumps({'actions': acts, 'checked': len(tickets)}, ensure_ascii=False))
    return 2 if acts else 0

if __name__ == '__main__':
    sys.exit(main())
