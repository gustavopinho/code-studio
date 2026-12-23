"""Requirements, plan and traceability.

requirements/requirements.md  each requirement is a heading  "### FR-001 — Title"  (FR functional, NFR non-functional,
                              BR business rule) with criteria "AC-001.1 — Given ..., when ..., then ..."
design/plan.md                tasks "- [ ] T-01 [owner-agent] (FR-001, BR-002) description"
repo                          tests/code cite the ID in a comment or in the test name (e.g. "FR-001")

IDs and markers are always in English; field labels and text may be in the project's language
(e.g. **Priority:**/**Prioridade:**, **Source:**/**Origem:**, **Status:**).

Matrix: requirement -> criteria -> tasks -> test / code files -> commits.
"""
import os
import re

import core

RE_REQ = re.compile(r'^#{2,4}\s+((?:FR|NFR|BR)-\d{3})\b\s*[—–:-]?\s*(.*)$')
# a criterion starts its line (after a bullet, number, table bar or bold); an AC in the middle of a line is a citation
RE_AC = re.compile(r'^\s*(?:(?:[-*+]|\d+[.)]|\|)\s*)?(?:\[[ xX]\]\s*)?[*_`]*(AC-(\d{3})\.(\d+))\b')
RE_ID = re.compile(r'\b((?:FR|NFR|BR)-\d{3})\b')
RE_TASK = re.compile(r'^\s*[-*]\s*\[( |x|X|~)\]\s*(T-\d{2,3})\b\s*(?:\[([^\]]+)\])?\s*(.*)$')
RE_FIELD = re.compile(r'\*\*(Priority|Prioridade|Status|Source|Origem)\s*:?\*\*\s*:?\s*([^|*\n]+)', re.I)
FIELD_KEYS = {'priority': 'priority', 'prioridade': 'priority', 'status': 'status', 'source': 'source', 'origem': 'source'}
CANCELLED = ('cancel', 'discard', 'descart')
OUT_OF_SCOPE = CANCELLED + ('out', 'fora')
AMBIGUOUS = ['fast', 'quick', 'easy', 'user-friendly', 'intuitive', 'adequate', 'appropriate', 'efficient', 'robust',
             'flexible', 'modern', 'etc', 'and/or', 'optimized', 'as soon as possible', 'if possible', 'if needed',
             'usually', 'normally', 'approximately', 'sufficient', 'several', 'some',
             'rápido', 'rapido', 'fácil', 'facil', 'amigável', 'amigavel', 'intuitivo', 'adequado', 'adequada',
             'eficiente', 'robusto', 'flexível', 'flexivel', 'moderno', 'e/ou', 'otimizado', 'melhor possível',
             'quando possível', 'se necessário', 'normalmente', 'geralmente', 'aproximadamente', 'suficiente',
             'vários', 'alguns']
RE_AMB = re.compile(r'(?<![\w-])(%s)(?![\w-])' % '|'.join(re.escape(a) for a in AMBIGUOUS), re.I)
RE_METRIC = re.compile(r'\d')
RE_OPEN = re.compile(r'\[\?\]|\b(?:tbd|to be defined|a definir)\b', re.I)


def read_requirements(path):
    """-> list of dicts {id, title, line, kind, fields, text, criteria:[{id, num, line, text}]}."""
    reqs, cur = [], None
    for n, line in enumerate(core.read_text(path).splitlines(), 1):
        m = RE_REQ.match(line)
        if m:
            cur = {'id': m.group(1), 'title': m.group(2).strip(), 'line': n, 'kind': m.group(1).split('-')[0],
                   'fields': {}, 'text': [], 'criteria': []}
            reqs.append(cur)
            continue
        if re.match(r'^#{1,3}\s', line):                        # another section closes the requirement
            cur = None
            continue
        if cur is None:
            continue
        for k, v in RE_FIELD.findall(line):
            cur['fields'][FIELD_KEYS[k.lower()]] = v.strip()
        for ac in RE_AC.finditer(line):
            cur['criteria'].append({'id': ac.group(1), 'num': ac.group(2), 'line': n, 'text': line.strip()})
        cur['text'].append(line)
    for r in reqs:
        r['text'] = '\n'.join(r['text']).strip()
    return reqs


def read_plan(path):
    tasks = []
    for n, line in enumerate(core.read_text(path).splitlines(), 1):
        m = RE_TASK.match(line)
        if m:
            tasks.append({'id': m.group(2), 'done': m.group(1).lower() == 'x', 'in_progress': m.group(1) == '~',
                          'owner': (m.group(3) or '').strip(), 'text': m.group(4).strip(), 'line': n,
                          'requirements': sorted(set(RE_ID.findall(line)))})
    return tasks


def paths(cfg):
    return core.p(cfg['dir'], 'requirements', 'requirements.md'), core.p(cfg['dir'], 'design', 'plan.md')


def _status(r):
    return r['fields'].get('status', '').lower()


# ------------------------------------------------------------------------------------------ checks
def check(cfg, trace=False):
    """-> list of findings (code, level, where, msg, owner). trace=True also looks for the IDs in the repo."""
    from qa import finding
    req_file, plan_file = paths(cfg)
    rel_req = 'requirements/requirements.md'
    reqs = read_requirements(req_file)
    out = []
    if not reqs:
        if os.path.exists(req_file) and core.read_text(req_file).strip():
            out.append(finding('R03', 'warning', rel_req, 'no requirement in the "### FR-001 — Title" format'))
        return out
    seen = {}
    for r in reqs:
        where = '%s:%d' % (rel_req, r['line'])
        if r['id'] in seen:
            out.append(finding('R03', 'error', where, '%s duplicated (already at line %d)' % (r['id'], seen[r['id']])))
        seen[r['id']] = r['line']
        if _status(r).startswith(CANCELLED):
            continue
        if r['kind'] in ('FR', 'BR') and not r['criteria']:
            out.append(finding('R01', 'error', where, '%s without acceptance criteria (AC-%s.1 — Given/when/then)' % (r['id'], r['id'][-3:])))
        for ac in r['criteria']:
            if ac['num'] != r['id'][-3:]:
                out.append(finding('R03', 'error', '%s:%d' % (rel_req, ac['line']), "%s inside %s (number doesn't match)" % (ac['id'], r['id'])))
        if r['kind'] == 'NFR' and not RE_METRIC.search(r['text']):
            out.append(finding('R05', 'warning', where, '%s without a measurable metric (number, limit, percentile, deadline)' % r['id']))
        amb = sorted(set(a.lower() for a in RE_AMB.findall(r['title'] + '\n' + r['text'])))
        if amb:
            out.append(finding('R04', 'warning', where, '%s with ambiguous term: %s' % (r['id'], ', '.join(amb))))
        if RE_OPEN.search(r['text']):
            out.append(finding('R06', 'warning', where, '%s with an open point ([?], TBD)' % r['id']))
    tasks = read_plan(plan_file)
    if tasks:
        req_ids = set(seen)
        covered = set()
        for t in tasks:
            where = 'design/plan.md:%d' % t['line']
            if not t['requirements']:
                out.append(finding('D01', 'warning', where, '%s without a linked requirement (FR/NFR/BR)' % t['id'], 'solution-architect'))
            for rid in t['requirements']:
                if rid not in req_ids:
                    out.append(finding('D02', 'error', where, '%s cites %s, which is not in requirements.md' % (t['id'], rid), 'solution-architect'))
            covered.update(t['requirements'])
            if not t['owner']:
                out.append(finding('D03', 'warning', where, '%s without an owner agent [agent]' % t['id'], 'solution-architect'))
        for r in reqs:
            if r['id'] not in covered and not _status(r).startswith(OUT_OF_SCOPE):
                out.append(finding('R02', 'warning', '%s:%d' % (rel_req, r['line']), '%s without a task in the plan' % r['id'], 'solution-architect'))
    if trace and cfg.get('repo') and os.path.isdir(cfg['repo']):
        for row in matrix(cfg, reqs, tasks):
            if row['status'] == 'cancelled':
                continue
            done = row['tasks'] and all(t['done'] for t in row['tasks'])
            if done and not row['tests']:
                out.append(finding('R07', 'warning', '%s:%d' % (rel_req, row['line']),
                                   '%s with done tasks and no test citing the ID' % row['id'], 'test-specialist'))
    return out


# ------------------------------------------------------------------------------------------ matrix
def _citations(repo, ids):
    """-> {id: {'tests': set(files), 'code': set(files)}} via git grep (tracked + new files only)."""
    res = {i: {'tests': set(), 'code': set()} for i in ids}
    if not ids:
        return res
    pattern = r'\b(FR|NFR|BR)-[0-9]{3}\b'
    _, lines = core.git(repo, 'grep', '-I', '-n', '-E', '--untracked', pattern, '--', '.', timeout=120)
    for line in lines:
        parts = line.split(':', 2)
        if len(parts) < 3:
            continue
        path, _, txt = parts
        for i in set(RE_ID.findall(txt)):
            if i in res:
                target = 'tests' if core.owner_of(path) == 'test-specialist' else 'code'
                res[i][target].add(path)
    return res


def _commits(repo, ids, base=None):
    rng = ['%s..HEAD' % base] if base and base != 'HEAD' else ['-n', '500']
    lines = core.git_ok(repo, 'log', '--format=%h %s', *rng)
    res = {i: [] for i in ids}
    for line in lines:
        for i in set(RE_ID.findall(line)):
            if i in res:
                res[i].append(line.split(' ', 1)[0])
    return res


def matrix(cfg, reqs=None, tasks=None):
    req_file, plan_file = paths(cfg)
    reqs = read_requirements(req_file) if reqs is None else reqs
    tasks = read_plan(plan_file) if tasks is None else tasks
    ids = [r['id'] for r in reqs]
    cit = _citations(cfg['repo'], ids) if cfg.get('repo') and os.path.isdir(cfg['repo']) else {}
    com = _commits(cfg['repo'], ids, core.default_base(cfg['repo'], cfg)) if cit else {}
    out = []
    for r in reqs:
        st = _status(r)
        out.append({'id': r['id'], 'title': r['title'], 'line': r['line'], 'priority': r['fields'].get('priority', ''),
                    'status': 'cancelled' if st.startswith(CANCELLED) else st,
                    'criteria': [c['id'] for c in r['criteria']],
                    'tasks': [t for t in tasks if r['id'] in t['requirements']],
                    'tests': sorted(cit.get(r['id'], {}).get('tests', [])),
                    'code': sorted(cit.get(r['id'], {}).get('code', [])),
                    'commits': com.get(r['id'], [])})
    return out


def matrix_md(cfg):
    m = matrix(cfg)
    lines = ['# Traceability matrix — %s' % cfg['name'], '',
             '| requirement | priority | criteria | tasks | tests | code | commits |', '|---|---|---|---|---|---|---|']
    for x in m:
        tk = ', '.join('%s%s' % (t['id'], '✓' if t['done'] else '') for t in x['tasks']) or '—'
        lines.append('| %s %s | %s | %d | %s | %s | %s | %d |' % (
            x['id'], x['title'][:40], x['priority'] or '—', len(x['criteria']), tk,
            '<br>'.join(x['tests'][:4]) or '—', '<br>'.join(x['code'][:4]) or '—', len(x['commits'])))
    covered = sum(1 for x in m if x['tests'])
    lines += ['', 'Requirements with tests: %d/%d' % (covered, len(m))]
    return '\n'.join(lines) + '\n', m
