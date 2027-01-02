#!/usr/bin/env python3
"""巡检真跑防双停：调用 federation_lease 判定动作，并回写催办账本。

此前 federation_lease 只是纯函数：巡检不真调用、chaseCount 没人回写，
二次催办降级永远触发不了（开源调研结论：没常驻执行者等于没机制）。
本工具是执行者：读联邦工单 JSON -> 真调用 federation_lease.check ->
输出动作清单 -> 把 chaseCount+1 / lastChaseAt=now 原子回写工单文件，
下轮巡检据此升级（催办 -> 降级接管）。巡检 cron 每轮跑本工具，
再按 actions 逐条执行催办/开并行切片/降级接管。

用法: patrol_federation.py tickets.json [--now ISO] [--dry-run]
      [--ack-minutes 30] [--lease-minutes 30] [--chase-interval-minutes 30]
      patrol_federation.py --selftest
输入: {"tickets":[...]} 或 [...]，字段同 federation_lease。
输出: JSON {actions, checked, writeback:[{ticket,chaseCount,lastChaseAt}], dryRun}
退出码: 0 正常（含产出动作）/ 2 输入或用法错误。
"""
import json, os, sys, tempfile
from datetime import datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import federation_lease as lease

CHASE_ACTIONS = {'chase_ack', 'chase_progress', 'chase_review',
                 'degrade_takeover', 'double_stop_alarm'}

def load(path):
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    if isinstance(data, dict) and isinstance(data.get('tickets'), list):
        return data, data['tickets']
    if isinstance(data, list):
        return data, data
    raise ValueError('输入须为 {"tickets":[...]} 或工单数组')

def atomic_write(path, data):
    d = os.path.dirname(os.path.abspath(path))
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.patrol-federation-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write('\n')
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise

def run(path, now, dry_run=False, ack_m=30, lease_m=30, chase_m=30):
    data, tickets = load(path)
    acts = lease.check(tickets, now, ack_m, lease_m, chase_m)
    chased = {a['ticket'] for a in acts if a['action'] in CHASE_ACTIONS}
    writeback = []
    stamp = now.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for t in tickets:
        if t.get('id') in chased:
            t['chaseCount'] = int(t.get('chaseCount') or 0) + 1
            t['lastChaseAt'] = stamp
            writeback.append({'ticket': t.get('id'),
                              'chaseCount': t['chaseCount'],
                              'lastChaseAt': stamp})
    if writeback and not dry_run:
        atomic_write(path, data)
    return {'actions': acts, 'checked': len(tickets),
            'writeback': writeback, 'dryRun': dry_run}

def selftest():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sample = os.path.join(root, 'examples', 'federation-tickets.sample.json')
    now = lease.parse('2027-01-02T12:00:00Z')
    ok = True
    def expect(name, cond, detail=''):
        nonlocal ok
        ok &= bool(cond)
        print(f"{'PASS' if cond else 'FAIL'} {name} {detail}")
    with tempfile.TemporaryDirectory() as td:
        work = os.path.join(td, 'tickets.json')
        with open(sample, encoding='utf-8') as f:
            original = f.read()
        with open(work, 'w', encoding='utf-8') as f:
            f.write(original)
        # dry-run 不回写
        r = run(work, now, dry_run=True)
        expect('dry-run不回写', open(work, encoding='utf-8').read() == original)
        got = [(a['ticket'], a['action']) for a in r['actions']]
        expect('四场景动作', got == [
            ('F-ACK', 'chase_ack'), ('F-ACK', 'open_parallel_slice'),
            ('F-LEASE', 'chase_progress'),
            ('F-DEGRADE', 'degrade_takeover'),
            ('F-DOUBLE', 'double_stop_alarm')], f'got={got}')
        # 真跑回写
        r1 = run(work, now)
        tickets = {t['id']: t for t in load(work)[1]}
        expect('回写chaseCount/lastChaseAt',
               tickets['F-ACK']['chaseCount'] == 1 and
               tickets['F-LEASE']['chaseCount'] == 1 and
               tickets['F-DEGRADE']['chaseCount'] == 3 and
               tickets['F-ACK']['lastChaseAt'] == '2027-01-02T12:00:00Z',
               f"writeback={r1['writeback']}")
        # 第二轮（31分钟后）：F-ACK/F-LEASE 催办计数已达2且过间隔 -> 升级降级
        # 先把计数补到2模拟已催两次：再跑一轮
        run(work, now + timedelta(minutes=31))
        r2 = run(work, now + timedelta(minutes=62))
        acts2 = {(a['ticket'], a['action']) for a in r2['actions']}
        expect('回写后动作升级降级',
               ('F-ACK', 'degrade_takeover') in acts2 and
               ('F-LEASE', 'degrade_takeover') in acts2,
               f'got={sorted(acts2)}')
        # 输入错误退出码2
        bad = os.path.join(td, 'bad.json')
        open(bad, 'w').write('{not json')
        expect('坏输入退出码2', main([bad]) == 2)
    print('SELFTEST', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1

def main(argv):
    if '--selftest' in argv:
        return selftest()
    args = [a for a in argv if not a.startswith('--')]
    # 去掉选项值
    opts = {}
    i = 0
    positional = []
    while i < len(argv):
        a = argv[i]
        if a in ('--now', '--ack-minutes', '--lease-minutes', '--chase-interval-minutes'):
            if i + 1 >= len(argv):
                print(f'用法错误: {a} 缺值', file=sys.stderr); return 2
            opts[a] = argv[i + 1]; i += 2
        elif a == '--dry-run':
            opts[a] = True; i += 1
        elif a.startswith('--'):
            print(f'用法错误: 未知选项 {a}', file=sys.stderr); return 2
        else:
            positional.append(a); i += 1
    if len(positional) != 1:
        print(__doc__, file=sys.stderr); return 2
    try:
        now = lease.parse(opts['--now']) if '--now' in opts else datetime.now(timezone.utc)
        result = run(positional[0], now, dry_run=bool(opts.get('--dry-run')),
                     ack_m=float(opts.get('--ack-minutes', 30)),
                     lease_m=float(opts.get('--lease-minutes', 30)),
                     chase_m=float(opts.get('--chase-interval-minutes', 30)))
    except Exception as e:
        print(f'输入错误: {e}', file=sys.stderr); return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
