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


def warning(v):
    kind = v and v['verdict']
    if kind == 'cle_fausse':
        return f"Clé du PDF probablement fausse. Clé proposée\u00a0: {''.join(v['cle_proposee'])}. {v['raison']}"
    if kind == 'cle_douteuse':
        return f"Clé douteuse. {v['raison']}"
    if kind == 'question_abimee':
        return f"Question abîmée dans le PDF. {v['raison']}"
    return None


ALL_TRUE = re.compile(r'\btou(s|te|tes|t)\b.*\b(réponse|proposition)s?\b.*\b(juste|vraie?|correcte?|exacte?)s?\b', re.I)


def question(q, verdicts, expl):
    d = {k: q[k] for k in ('id', 'n', 'enonce', 'options', 'correctes', 'page')}
    d['cours'] = str(q['chapitre'])
    if tout := next((L for L in q['correctes'] if ALL_TRUE.search(q['options'][L])), None):
        d['tout'] = tout  # "all answers are right" is keyed: the propositions before it are shown as true
    if w := warning(verdicts.get(q['id'])):
        d['warn'] = w
    if e := expl.get(q['id']):
        d.update({k: e[k] for k in ('retenir', 'nota', 'doute') if e.get(k)})
        if q['correctes']:  # without a PDF answer, no proposition can be called true or false
            d['expl'] = {L: x['t'] for L, x in e['expl'].items()}
            d['hl'] = e.get('hl') or {}
            if tout := d.get('tout'):  # before it, the reasons and corrections argue that a true proposition is false
                d['expl'] = {L: t for L, t in d['expl'].items() if L >= tout or L in q['correctes']}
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
