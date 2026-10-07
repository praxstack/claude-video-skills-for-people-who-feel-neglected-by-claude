import json,sys
tag=sys.argv[1]
q={i:(exp,t) for i,exp,t in json.load(open('queries.json'))}
rows=[]; tot=0
for i,(exp,t) in q.items():
    got=[]; cost=0; text=''
    try:
        for line in open(f'out-{tag}/{i}.jsonl'):
            try: ev=json.loads(line)
            except: continue
            if ev.get('type')=='assistant':
                for c in ev['message'].get('content',[]):
                    if c.get('type')=='tool_use' and c.get('name')=='Skill': got.append(c['input'].get('skill') or c['input'].get('command'))
                    elif c.get('type')=='tool_use': got.append('tool:'+c['name'])
                    elif c.get('type')=='text' and not text: text=c['text']
            if ev.get('type')=='result': cost=ev.get('total_cost_usd',0)
    except FileNotFoundError: got=['(no output)']
    skills=[g for g in got if g and not g.startswith('tool:')]
    first=skills[0] if skills else 'none'
    ok=(first==exp) if exp!='none' else not any(s.endswith('-video') for s in skills)
    tot+=cost; rows.append(ok)
    print(f"{i:3s} expect={exp:20s} got={first:22s} {'PASS' if ok else 'FAIL'} ${cost:.2f} | {text[:110]!r}")
print('pass', sum(rows), '/', len(rows), 'cost $%.2f'%tot)
