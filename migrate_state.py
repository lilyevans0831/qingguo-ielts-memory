#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把进度存档里落在「附属行」上的状态，归并到所属词条 head。
输入默认 data/state.before_group_merge.json（分组迁移前的原始存档），
输出 data/state.json；可用 --input / --output 覆盖。
分组信息来自 memory_data.json 的 groups，以 bi 为键，不改动 blocks。
"""
import json, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
def arg(name, default):
    return args[args.index(name) + 1] if name in args else default
IN = arg('--input', os.path.join(HERE, 'data/state.before_group_merge.json'))
OUT = arg('--output', os.path.join(HERE, 'data/state.json'))

d = json.load(open(IN, encoding='utf-8'))
M = json.load(open(os.path.join(HERE, 'memory_data.json'), encoding='utf-8'))
G2H, CARDS = {}, set(M['cards'])
for h, g in M['groups'].items():
    for k in g:
        G2H[str(k)] = int(h)

rank = {'no': 3, 'ok': 2, 'familiar': 1}
changed = 0
for kind in ('status', 'streak', 'edits'):
    obj = d.get(kind) or {}
    for key in list(obj.keys()):
        h = G2H.get(str(key))
        if h is None or h == int(key):
            continue
        hk = str(h)
        if kind == 'status':
            a, b = obj[key], obj.get(hk)
            if not b or rank.get(a, 0) > rank.get(b, 0):
                obj[hk] = a
        elif kind == 'streak':
            obj[hk] = max(int(obj.get(hk) or 0), int(obj[key] or 0))
        else:
            if hk not in obj:
                obj[hk] = obj[key]
        del obj[key]
        changed += 1

q = d.get('queue') or []
if q:
    seen, nq = set(), []
    for x in q:
        h = G2H.get(str(x), x)
        if h in seen or h not in CARDS:
            continue
        seen.add(h)
        nq.append(h)
    if nq != q:
        changed += 1
        d['queue'] = nq
        d['cursor'] = min(d.get('cursor', 0), len(nq))
for u in (d.get('undo') or []):
    if isinstance(u, dict) and u.get('bi') is not None and str(u['bi']) in G2H:
        u['bi'] = G2H[str(u['bi'])]
        changed += 1

json.dump(d, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('输入', IN)
print('输出', OUT)
print('迁移条目', changed)
print('status', len(d.get('status') or {}), dict(collections.Counter((d.get('status') or {}).values())))
print('streak', len(d.get('streak') or {}), 'edits', len(d.get('edits') or {}))
print('queue', d.get('queue'))
