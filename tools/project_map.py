"""The project in ~2k tokens — start here instead of opening whole files.

  python studio.py map <p> [--sections git,stack,structure,languages,entrypoints,largest,requirements,plan,qa]
"""
import argparse
import collections
import os
import re
import sys

import core
import requirements
import stack

ALL = ['git', 'stack', 'structure', 'languages', 'entrypoints', 'largest', 'requirements', 'plan', 'qa']
ENTRYPOINTS = re.compile(r'(^|/)(Program\.cs|Startup\.cs|main\.(ts|js|py|go|rs)|index\.(ts|tsx|js)|app\.(py|ts|js|module\.ts)|'
                         r'server\.(ts|js)|manage\.py|wsgi\.py|asgi\.py|Application\.(java|kt)|\w+Application\.(java|kt)|'
                         r'artisan|routes/(web|api)\.php|app-routing\.module\.ts|app\.routes\.ts|App\.(tsx|vue))$')
LANG_NAMES = {'.ts': 'TypeScript', '.tsx': 'TSX', '.js': 'JavaScript', '.jsx': 'JSX', '.py': 'Python', '.cs': 'C#',
              '.java': 'Java', '.kt': 'Kotlin', '.php': 'PHP', '.go': 'Go', '.rs': 'Rust', '.rb': 'Ruby', '.vue': 'Vue',
              '.html': 'HTML', '.css': 'CSS', '.scss': 'SCSS', '.sql': 'SQL', '.razor': 'Razor', '.cshtml': 'Razor',
              '.svelte': 'Svelte', '.dart': 'Dart', '.swift': 'Swift'}


def _count_lines(path):
    try:
        with open(path, 'rb') as f:
            return sum(1 for _ in f)
    except OSError:
        return 0


def section_git(cfg):
    repo = cfg['repo']
    base = core.default_base(repo, cfg)
    br = core.current_branch(repo)
    out = ['## git', 'branch %s · base %s · remote %s' % (br, base, core.remote(repo).get('platform') or '—')]
    ab = core.git_ok(repo, 'rev-list', '--left-right', '--count', '%s...HEAD' % base) if base != 'HEAD' else []
    if ab:
        behind, ahead = ab[0].split()
        out.append('%s commit(s) ahead of the base, %s behind' % (ahead, behind))
    st = core.git_ok(repo, 'status', '--porcelain')
    if st:
        out.append('%d uncommitted file(s): %s' % (len(st), ', '.join(s[3:] for s in st[:6]) + (' …' if len(st) > 6 else '')))
    out += ['  ' + c for c in core.git_ok(repo, 'log', '-5', '--format=%h %ad %s', '--date=short')]
    return out


def section_stack(cfg):
    return ['## stack (detected commands; override in project.json -> "modules")'] + stack.summary(stack.modules(cfg))


def section_structure(cfg, files):
    cnt = collections.Counter()
    for a in files:
        parts = a.split('/')
        cnt['/'.join(parts[:2]) if len(parts) > 2 else (parts[0] if len(parts) > 1 else '.')] += 1
    out = ['## structure (folder: tracked files; default owner)']
    for d, n in sorted(cnt.items(), key=lambda x: -x[1])[:18]:
        sample = next((a for a in files if a.startswith(d + '/') or (d == '.' and '/' not in a)), d)
        out.append('  %s: %d  (%s)' % (d, n, core.owner_of(sample, cfg)))
    return out


def section_languages(cfg, files):
    cnt = collections.Counter()
    for a in files:
        ext = os.path.splitext(a)[1].lower()
        if ext in LANG_NAMES:
            cnt[LANG_NAMES[ext]] += _count_lines(os.path.join(cfg['repo'], a))
    total = sum(cnt.values()) or 1
    return ['## languages (lines)', '  ' + ' · '.join('%s %d (%d%%)' % (k, v, 100 * v // total) for k, v in cnt.most_common(8))]


def section_entrypoints(files):
    e = [a for a in files if ENTRYPOINTS.search(a)]
    return ['## entry points'] + ['  ' + a for a in e[:12]] if e else []


def section_largest(cfg, files):
    sizes = sorted(((_count_lines(os.path.join(cfg['repo'], a)), a) for a in files
                    if os.path.splitext(a)[1].lower() in LANG_NAMES), reverse=True)[:8]
    return ['## largest code files (lines) — read these in parts'] + ['  %d %s' % t for t in sizes]


def section_requirements(cfg):
    path, _ = requirements.paths(cfg)
    reqs = requirements.read_requirements(path)
    if not reqs:
        return ['## requirements', '  (no requirements yet in requirements/requirements.md)']
    kinds = collections.Counter(r['kind'] for r in reqs)
    out = ['## requirements (%s)' % ', '.join('%s %d' % kv for kv in sorted(kinds.items()))]
    for r in reqs[:25]:
        out.append('  %s %s [%s] %d AC — requirements.md:%d' % (r['id'], r['title'][:50], r['fields'].get('priority', '—'),
                                                               len(r['criteria']), r['line']))
    if len(reqs) > 25:
        out.append('  … +%d' % (len(reqs) - 25))
    return out


def section_plan(cfg):
    _, path = requirements.paths(cfg)
    t = requirements.read_plan(path)
    if not t:
        return []
    done = sum(x['done'] for x in t)
    out = ['## plan (%d/%d tasks done)' % (done, len(t))]
    for x in [x for x in t if not x['done']][:12]:
        out.append('  %s %s [%s] (%s) — plan.md:%d' % ('~' if x['in_progress'] else ' ', x['id'], x['owner'] or '?',
                                                       ','.join(x['requirements']) or '—', x['line']))
    return out


def section_qa(cfg):
    qa = core.read_json(core.p(cfg['dir'], 'output', 'qa.json'))
    if not qa:
        return []
    out = ['## last QA']
    for stage, d in qa.items():
        e = sum(f['level'] == 'error' for f in d['findings'])
        w = sum(f['level'] == 'warning' for f in d['findings'])
        out.append('  %s: %d error(s), %d warning(s) (%s)' % (stage, e, w, d['when']))
    return out


def generate(cfg, sections=None):
    sections = sections or ALL
    repo = core.require_repo(cfg)
    files = core.tracked_files(repo)
    out = ['# %s — repo %s (%d tracked files) · language %s' % (cfg['name'], repo, len(files), core.language(cfg))]
    for s in sections:
        if s == 'git':
            out += section_git(cfg)
        elif s == 'stack':
            out += section_stack(cfg)
        elif s == 'structure':
            out += section_structure(cfg, files)
        elif s == 'languages':
            out += section_languages(cfg, files)
        elif s == 'entrypoints':
            out += section_entrypoints(files)
        elif s == 'largest':
            out += section_largest(cfg, files)
        elif s == 'requirements':
            out += section_requirements(cfg)
        elif s == 'plan':
            out += section_plan(cfg)
        elif s == 'qa':
            out += section_qa(cfg)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='studio.py map')
    ap.add_argument('project')
    ap.add_argument('--sections')
    a = ap.parse_args(argv)
    cfg = core.load(a.project)
    print('\n'.join(generate(cfg, a.sections.split(',') if a.sections else None)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
