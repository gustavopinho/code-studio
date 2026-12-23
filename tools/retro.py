"""Feedback loop: each project makes the studio more accurate and cheaper. Stays on the machine (not versioned).

  learnings/log.jsonl       one problem per line (origin, phase, owner, QA code, whether it escaped QA, status)
  learnings/stats.json      QA findings per code and project (idempotent: running again does not inflate)
  learnings/runs.jsonl      one line per finished phase (review rounds, errors, escapes, /usage)
  learnings/lessons/<agent>.md  up to 10 lines per agent, read at the start of each agent call

Usage:  python studio.py retro                                  report (<= 10 lines)
        python studio.py retro add --project p --origin client|reviewer|qa|orchestrator|agent --phase <phase>
                                   --owner <agent> "symptom" [--code R01] [--cost "1 round"]
        python studio.py retro close L0007 became_rule|fixed|doc|discarded [ref]
        python studio.py retro promote L0007                  becomes a lesson for the owner agent
        python studio.py retro closeout <p> --phase N --rounds R [--usage X]
        python studio.py retro usage <p> <value from /usage>
        python studio.py retro lessons                        regenerates learnings/lessons/
"""
import argparse
import datetime
import json
import os
import sys

import core

ORIGINS = ('qa', 'reviewer', 'client', 'orchestrator', 'agent')
STATUSES = ('became_rule', 'fixed', 'doc', 'discarded')


def base():
    return os.environ.get('CODESTUDIO_LEARNINGS') or core.p(core.ROOT, 'learnings')


def _f(name):
    return core.p(base(), name)


def _today():
    return datetime.date.today().isoformat()


def _read_jsonl(name):
    try:
        with open(_f(name), encoding='utf-8') as f:
            return [json.loads(line) for line in f if line.strip()]
    except FileNotFoundError:
        return []


def _write_jsonl(name, items):
    os.makedirs(base(), exist_ok=True)
    tmp = _f(name) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for i in items:
            f.write(json.dumps(i, ensure_ascii=False) + '\n')
    os.replace(tmp, _f(name))


def _append_jsonl(name, item):
    os.makedirs(base(), exist_ok=True)
    with open(_f(name), 'a', encoding='utf-8') as f:
        f.write(json.dumps(item, ensure_ascii=False) + '\n')


# ------------------------------------------------------------------------------------------ QA
def record_qa(project, res):
    """Idempotent snapshot: stats[code]['by']['<project>:<stage>'] = [occurrences, ignored]."""
    st = core.read_json(_f('stats.json'))
    for stage, findings in res.items():
        key = '%s:%s' % (project, stage)
        for d in st.values():                                     # clears the previous snapshot of this stage
            d.get('by', {}).pop(key, None)
        cnt = {}
        for f in findings:
            if f['level'] == 'info':                              # nothing to learn from (e.g. stage not run)
                continue
            c = cnt.setdefault(f['code'], [0, 0, f['owner']])
            c[0] += 1
            c[1] += f['level'] == 'ignored'
        for code, (n, ign, owner) in cnt.items():
            d = st.setdefault(code, {'owner': owner, 'by': {}})
            d['by'][key] = [n, ign]
            d['last'] = _today()
    for d in st.values():
        d['occurrences'] = sum(v[0] for v in d.get('by', {}).values())
        d['ignored'] = sum(v[1] for v in d.get('by', {}).values())
        d['projects'] = sorted({k.split(':')[0] for k in d.get('by', {})})
    core.write_json(_f('stats.json'), st)


# ------------------------------------------------------------------------------------------ log
def add(project, origin, phase, symptom, owner=None, code=None, cost=None, where=None):
    if origin not in ORIGINS:
        sys.exit('invalid origin: %s (use %s)' % (origin, ', '.join(ORIGINS)))
    log = _read_jsonl('log.jsonl')
    new = {'id': 'L%04d' % (len(log) + 1), 'date': _today(), 'project': project, 'origin': origin, 'phase': phase,
           'symptom': symptom, 'where': where, 'owner': owner or 'orchestrator', 'code': code, 'cost': cost,
           'escaped': origin in ('client', 'reviewer') and not code, 'status': 'open', 'lesson': False}
    _append_jsonl('log.jsonl', new)
    return new['id']


def _update(lid, **fields):
    log = _read_jsonl('log.jsonl')
    target = next((r for r in log if r['id'] == lid), None)
    if not target:
        sys.exit('%s not found in learnings/log.jsonl' % lid)
    target.update(fields)
    _write_jsonl('log.jsonl', log)
    return target


def close(lid, status, ref=None):
    if status not in STATUSES:
        sys.exit('invalid status: %s (use %s)' % (status, ', '.join(STATUSES)))
    _update(lid, status=status, ref=ref, closed=_today())


def promote(lid):
    _update(lid, lesson=True)
    generate_lessons()


# ------------------------------------------------------------------------------------------ lessons
def generate_lessons():
    """Up to 10 lines per agent: promoted/escaped items (most recent) + the most repeated QA codes."""
    folder = _f('lessons')
    os.makedirs(folder, exist_ok=True)
    log = _read_jsonl('log.jsonl')
    st = core.read_json(_f('stats.json'))
    by = {}
    for r in reversed(log):
        if r.get('lesson') or (r.get('escaped') and r.get('status') != 'discarded'):
            by.setdefault(r['owner'], []).append('- [%s] %s (%s, %s)' % (r['phase'], r['symptom'][:140], r['project'], r['date']))
    for code, d in sorted(st.items(), key=lambda x: -x[1].get('occurrences', 0)):
        real = d.get('occurrences', 0) - d.get('ignored', 0)
        if real >= 3:
            by.setdefault(d.get('owner', 'orchestrator'), []).append(
                '- %s appears %d× in %d project(s): avoid it at the source (docs/QA.md)' % (code, real, len(d.get('projects', []))))
    for agent, lines in by.items():
        with open(core.p(folder, '%s.md' % agent.replace('*', 'file-owner')), 'w', encoding='utf-8') as f:
            f.write('# Lessons for %s (generated by studio.py retro — do not edit)\n' % agent + '\n'.join(lines[:10]) + '\n')
    return sorted(by)


# ------------------------------------------------------------------------------------------ phases
def closeout(project, phase, rounds, usage=None):
    cfg = core.load(project)
    qa = core.read_json(core.p(cfg['dir'], 'output', 'qa.json'))
    errors = sum(1 for e in qa.values() for f in e.get('findings', []) if f['level'] == 'error')
    log = [r for r in _read_jsonl('log.jsonl') if r['project'] == project]
    escapes = sum(1 for r in log if r.get('escaped'))
    _append_jsonl('runs.jsonl', {'date': _today(), 'project': project, 'phase': phase, 'rounds': rounds,
                                 'qa_errors': errors, 'escapes': escapes, 'usage': usage})
    generate_lessons()
    prev = [e for e in _read_jsonl('runs.jsonl') if e['phase'] == phase and e['project'] != project]
    lines = ['phase %s of %s: %d review round(s), %d open QA error(s), %d escape(s) recorded'
             % (phase, project, rounds, errors, escapes)]
    if prev:
        avg = sum(e['rounds'] for e in prev) / len(prev)
        lines.append('trend: average of %.1f round(s) in this phase over %d previous project(s)' % (avg, len(prev)))
    open_items = [r for r in log if r['status'] == 'open']
    if open_items:
        lines.append('proposals: %d open item(s) in the log — close or promote them (retro close/promote)' % len(open_items))
    return lines


def usage(project, value):
    runs = _read_jsonl('runs.jsonl')
    target = next((e for e in reversed(runs) if e['project'] == project and not e.get('usage')), None)
    if target:
        target['usage'] = value
        _write_jsonl('runs.jsonl', runs)
    else:
        _append_jsonl('runs.jsonl', {'date': _today(), 'project': project, 'phase': '?', 'rounds': 0, 'usage': value})


def report():
    log = _read_jsonl('log.jsonl')
    st = core.read_json(_f('stats.json'))
    runs = _read_jsonl('runs.jsonl')
    lines = ['retro: %d entry(ies), %d open, %d QA escape(s); %d finished phase(s)'
             % (len(log), sum(r['status'] == 'open' for r in log), sum(bool(r.get('escaped')) for r in log), len(runs))]
    top = sorted(st.items(), key=lambda x: -(x[1].get('occurrences', 0) - x[1].get('ignored', 0)))[:3]
    if top:
        lines.append('most frequent codes: ' + ', '.join('%s×%d (%s)' % (c, d.get('occurrences', 0), d.get('owner')) for c, d in top))
    too_ignored = [c for c, d in st.items() if d.get('occurrences', 0) >= 3 and d.get('ignored', 0) / max(1, d['occurrences']) >= 0.3]
    if too_ignored:
        lines.append('calibrate (often ignored, review the rule/limits.json): ' + ', '.join(too_ignored))
    for r in [r for r in log if r['status'] == 'open'][-5:]:
        lines.append('  %s [%s→%s] %s' % (r['id'], r['origin'], r['owner'], r['symptom'][:90]))
    return lines[:10]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print('\n'.join(report()))
        return 0
    sub = argv.pop(0)
    if sub == 'add':
        ap = argparse.ArgumentParser(prog='studio.py retro add')
        ap.add_argument('symptom')
        for k in ('--project', '--origin', '--phase'):
            ap.add_argument(k, required=True)
        for k in ('--owner', '--code', '--cost', '--where'):
            ap.add_argument(k)
        a = ap.parse_args(argv)
        print(add(a.project, a.origin, a.phase, a.symptom, a.owner, a.code, a.cost, a.where))
    elif sub == 'close':
        close(argv[0], argv[1], argv[2] if len(argv) > 2 else None)
    elif sub == 'promote':
        promote(argv[0])
    elif sub == 'closeout':
        ap = argparse.ArgumentParser(prog='studio.py retro closeout')
        ap.add_argument('project')
        ap.add_argument('--phase', required=True)
        ap.add_argument('--rounds', type=int, default=0)
        ap.add_argument('--usage')
        a = ap.parse_args(argv)
        print('\n'.join(closeout(a.project, a.phase, a.rounds, a.usage)))
    elif sub == 'usage':
        usage(argv[0], ' '.join(argv[1:]))
    elif sub == 'lessons':
        print('lessons generated for: ' + (', '.join(generate_lessons()) or '(no agent yet)'))
    else:
        sys.exit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main())
