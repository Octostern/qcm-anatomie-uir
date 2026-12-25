import json,sys
n=sys.argv[1]; src=json.load(open(f'chunks/{n}.json')); out=json.load(open(f'out/{n}.json')); err=[]
for q in src:
    o=out.get(q['id'])
    if not o: err.append(q['id']+': missing'); continue
    ex=o.get('expl',{})
    for L,t in q['options'].items():
        e=ex.get(L)
        if not isinstance(e,dict) or not isinstance(e.get('v'),bool) or not str(e.get('t','')).strip(): err.append(f"{q['id']} {L}: expl must be {{v,t}}"); continue
        if e['v']!=(L in q['cle_pdf']): err.append(f"{q['id']} {L}: verdict differs from the PDF key")
        if len(e['t'].split())>40: err.append(f"{q['id']} {L}: explanation over 40 words")
    if not str(o.get('retenir','')).strip(): err.append(q['id']+': retenir missing')
    if not str(o.get('nota','')).strip(): err.append(q['id']+': nota missing')
    if o.get('doute') is not None and not str(o['doute']).strip(): err.append(q['id']+': doute must be null or text')
    for L,marks in (o.get('hl') or {}).items():
        if L not in q['options']: err.append(f"{q['id']} hl {L}: unknown letter"); continue
        pos=0; txt=q['options'][L]
        for m in marks:
            i=txt.find(m.get('t',''),pos)
            if not m.get('t') or i<0: err.append(f"{q['id']} hl {L}: '{m.get('t')}' is not an exact substring in order"); break
            pos=i+len(m['t'])
            if 'fix' in m and L in q['cle_pdf']: err.append(f"{q['id']} hl {L}: fix on a TRUE option")
            if 'fix' in m and not str(m['fix']).strip(): err.append(f"{q['id']} hl {L}: empty fix")
if set(out)-{q['id'] for q in src}: err.append('unknown question ids')
print('OK %d questions'%len(src) if not err else '\n'.join(err[:60])); sys.exit(1 if err else 0)
