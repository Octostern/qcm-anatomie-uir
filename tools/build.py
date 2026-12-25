#!/usr/bin/env python3
"""Writes index.html (and the cache name in sw.js) from app/shell.html, data/ and explications/out/.
Run again whenever an explanation file arrives: a file is merged only if explications/check.py accepts it."""
import hashlib, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPL = ROOT / 'explications'
load = lambda p: json.loads(p.read_text(encoding='utf-8'))


def explanations():
    merged, files = {}, []
    for chunk in sorted((EXPL / 'chunks').glob('*.json')):
        n = chunk.stem
        out = EXPL / 'out' / f'{n}.json'
        if not out.exists():
            print(f'warning: out/{n}.json missing, skipped')
            continue
        check = subprocess.run([sys.executable, '-B', 'check.py', n], cwd=EXPL, capture_output=True, text=True)
        if check.returncode:
            print(f'warning: out/{n}.json fails check.py, skipped:\n{(check.stdout + check.stderr)[:600]}')
            continue
        merged.update(load(out))
        files.append(out.name)
    return merged, files


def key_in_use(q, v):
    """The key the app shows and grades by: a key judged wrong is replaced, a damaged question has none."""
    kind = v and v['verdict']
    if kind == 'question_abimee':
        return []
    if kind == 'cle_fausse' and v.get('cle_proposee'):
        return sorted(v['cle_proposee'])
    return q['correctes']


def warning(q, v):
    kind = v and v['verdict']
    if kind == 'cle_fausse':
        return f"Clé du PDF\u00a0: {''.join(q['correctes'])}. Corrigée ici en {''.join(key_in_use(q, v))}. {v['raison']}"
    if kind == 'cle_douteuse':
        return f"Clé douteuse. {v['raison']}"
    if kind == 'question_abimee':
        return f"Clé du PDF\u00a0: {''.join(q['correctes'])}. {v['raison']}"
    return None


ALL_TRUE = re.compile(r'\btou(s|te|tes|t)\b.*\b(réponse|proposition)s?\b.*\b(juste|vraie?|correcte?|exacte?)s?\b', re.I)


def question(q, verdicts, expl):
    d = {k: q[k] for k in ('id', 'n', 'enonce', 'options', 'page')}
    v = verdicts.get(q['id'])
    key = d['correctes'] = key_in_use(q, v)
    d['pdf'] = q['correctes']  # the key as printed
    if v and v['verdict'] == 'question_abimee':
        d['abimee'] = True
    d['cours'] = str(q['chapitre'])
    if tout := next((L for L in key if ALL_TRUE.search(q['options'][L])), None):
        d['tout'] = tout  # "all answers are right" is keyed: the propositions before it are shown as true
    if w := warning(q, v):
        d['warn'] = w
    if e := expl.get(q['id']):
        # an explanation written for another key would teach the wrong answer: keep only its doubt
        fits = not key or all(x['v'] == (L in key) for L, x in e['expl'].items())
        d.update({k: e[k] for k in (('retenir', 'nota', 'doute') if fits else ('doute',)) if e.get(k)})
        if key and fits:  # without a key, no proposition can be called true or false
            d['expl'] = {L: x['t'] for L, x in e['expl'].items()}
            d['hl'] = e.get('hl') or {}
            if tout := d.get('tout'):  # before it, the reasons and corrections argue that a true proposition is false
                d['expl'] = {L: t for L, t in d['expl'].items() if L >= tout or L in key}
                d['hl'] = {L: [m for m in marks if L >= tout or 'fix' not in m] for L, marks in d['hl'].items()}
                if 'fauss' in d.get('doute', ''):
                    del d['doute']
    return d


def main():
    src = load(ROOT / 'data' / 'questions.json')
    verdicts = load(ROOT / 'data' / 'verification-cles.json')['verdicts']
    expl, files = explanations()
    data = {'chapitres': [{'num': str(c['num']), 'titre': c['titre']} for c in src['chapitres']],
            'questions': [question(q, verdicts, expl) for q in sorted(src['questions'], key=lambda q: q['ordre'])]}
    blob = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    html = (ROOT / 'app' / 'shell.html').read_text(encoding='utf-8')
    assert html.count('__DATA__') == 1
    html = html.replace('__DATA__', blob)
    (ROOT / 'index.html').write_text(html, encoding='utf-8')
    # the service worker serves from its cache first: a new page needs a new cache name
    sw = ROOT / 'sw.js'
    name = 'qcm-uir-' + hashlib.sha256(html.encode()).hexdigest()[:10]
    sw.write_text(re.sub(r"const CACHE = '[^']*';", f"const CACHE = '{name}';", sw.read_text(encoding='utf-8')), encoding='utf-8')
    print(f"index.html: {len(data['questions'])} questions, {sum('expl' in q for q in data['questions'])} with explanations "
          f"from {', '.join(files) or 'no file'}; {sum('warn' in q for q in data['questions'])} warnings")


if __name__ == '__main__':
    main()
