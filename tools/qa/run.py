"""Runs a project's QA and prints a short summary (<= 12 lines). Exit code 2 if there is an error.

  python studio.py qa <p> [--stage static|requirements|lint|types|tests|build|trace|quick|all]
                         [--base origin/main] [--all-files] [--files a,b]
     quick = static + requirements (seconds)   all = quick + lint + types + tests + build + trace
     --all-files  static check on every tracked file (default: only files changed against the base)
Full result: projects/<p>/output/qa.json; command logs: projects/<p>/output/logs/qa_<stage>_<module>.log
"""
import argparse
import datetime
import json
import os
import shlex
import sys

import core
import requirements
import stack
from qa import compact, finding, headline, limits, static_checks

COMMAND_STAGES = {'lint': ('lint', 'L01'), 'format': ('format', 'L01'), 'types': ('typecheck', 'L02'),
                  'tests': ('test', 'T01'), 'build': ('build', 'B01')}
ORDER = ['static', 'requirements', 'lint', 'types', 'tests', 'build', 'trace']


def _ignored(cfg):
    return core.read_json(core.p(cfg['dir'], 'qa.json')).get('ignore') or []


def _filter(findings, ignore):
    out = []
    for f in findings:
        reason = next((i.get('reason', '') for i in ignore if i.get('code') == f['code']
                       and f['where'].startswith(i.get('where', ''))), None)
        if reason is not None:
            f = dict(f, level='ignored', msg=f['msg'] + ' [ignored: %s]' % reason)
        out.append(f)
    return out


def _output_owner(cfg, mod, lines, default):
    locs = compact.locations(lines, 5)
    if locs:
        rel = locs[0].split(':')[0]
        if mod['path'] != '.' and not rel.startswith(mod['path'] + '/'):
            rel = mod['path'] + '/' + rel
        return core.owner_of(rel, cfg)
    return default


def run_command(cfg, mod, key, code, stage, files=None):
    """Runs a stack command in the module -> list of findings (empty if it passed)."""
    lim = limits()
    cmd = mod['commands'].get(key)
    if not cmd:
        return [], None
    if files is not None:
        rel_mod = [a[len(mod['path']) + 1:] if mod['path'] != '.' else a for a in files]
        cmd = cmd.replace('{files}', ' '.join(shlex.quote(a) if os.name != 'nt' else '"%s"' % a for a in rel_mod))
    cwd = os.path.join(cfg['repo'], mod['path'])
    timeout = lim['hook_timeout_s'] if files is not None else lim['command_timeout_s']
    rc, lines = core.run(cmd, cwd=cwd, timeout=timeout)
    logs = core.p(cfg['dir'], 'output', 'logs')
    os.makedirs(logs, exist_ok=True)
    mod_name = mod['path'].replace('/', '_').strip('.') or 'root'
    log = core.p(logs, 'qa_%s_%s.log' % (stage, mod_name))
    with open(log, 'w', encoding='utf-8') as f:
        f.write('$ %s   (cwd=%s, exit %d)\n' % (cmd, cwd, rc) + '\n'.join(lines))
    if rc == 0:
        return [], log
    if rc in (124, 127) or any('not recognized' in x or 'command not found' in x or 'não é reconhecido' in x for x in lines[:5]):
        return [finding('X01', where=mod['path'], msg='%s: "%s" did not run (%s) — log %s'
                        % (stage, cmd, (lines or ['?'])[-1][:80], os.path.relpath(log, core.ROOT)))], log
    owner = _output_owner(cfg, mod, lines, 'test-specialist' if code == 'T01' else 'orchestrator')
    rel = compact.relevant_lines(lines, lim['max_error_output'])
    msg = '[%s/%s] %s' % (mod['path'], mod['stack'], ' ⏎ '.join(rel))
    loc = (compact.locations(lines, 1) or [''])[0]
    if loc and mod['path'] != '.' and not loc.startswith(mod['path'] + '/') and not os.path.isabs(loc.split(':')[0]):
        loc = mod['path'] + '/' + loc
    return [finding(code, where=loc or mod['path'], msg=msg, owner=owner)], log


def execute(cfg, stages, base=None, all_files=False, files=None):
    repo = cfg['repo']
    base = base or core.default_base(repo, cfg)
    res = {}
    mods = None
    if files is None:
        targets = core.tracked_files(repo) if all_files else core.changed_files(repo, base)
    else:
        targets = files
    for stage in stages:
        if stage == 'static':
            res[stage] = static_checks.check_files(cfg, targets, '*' if all_files else base,
                                                   diff_level=files is None and not all_files)
        elif stage == 'requirements':
            res[stage] = requirements.check(cfg, trace=False)
        elif stage == 'trace':
            res[stage] = [f for f in requirements.check(cfg, trace=True) if f['code'] == 'R07']
        elif stage == 'lint_files':
            mods = mods or stack.modules(cfg)
            out = []
            by_mod = {}
            for a in targets:
                m = stack.module_of_file(mods, a)
                if m and m['commands'].get('lint_files'):
                    by_mod.setdefault(id(m), (m, []))[1].append(a)
            for m, lst in by_mod.values():
                out += run_command(cfg, m, 'lint_files', 'L01', 'lint', lst)[0]
            res[stage] = out
        elif stage in COMMAND_STAGES:
            mods = mods or stack.modules(cfg)
            key, code = COMMAND_STAGES[stage]
            out = []
            for m in mods:
                out += run_command(cfg, m, key, code, stage)[0]
                if stage == 'lint':
                    out += run_command(cfg, m, 'format', 'L01', 'format')[0]
            missing = [m['path'] for m in mods if not m['commands'].get(key)]
            if len(missing) == len(mods):
                out.append(finding('X02', where='*'))
            elif missing:
                out.append(finding('X02', where=', '.join(missing)))
            res[stage] = out
    ignore = _ignored(cfg)
    return {s: _filter(f, ignore) for s, f in res.items()}, base, len(targets)


def summary(res, maximum=12):
    """One line per stage (always) + the most severe findings in the remaining space (errors before warnings)."""
    head, queues, errors = {}, {}, 0
    for stage, findings in res.items():
        e = [f for f in findings if f['level'] == 'error']
        w = [f for f in findings if f['level'] == 'warning']
        errors += len(e)
        head[stage] = '[qa:%s] %s' % (stage, headline(findings))
        queues[stage] = e + w
    slots = max(0, maximum - len(head))
    show = {k: [] for k in res}
    for level in ('error', 'warning'):
        progress = True
        while slots and progress:
            progress = False
            for k in res:
                pending = [f for f in queues[k] if f['level'] == level and f not in show[k]]
                if pending and slots:
                    show[k].append(pending[0])
                    slots -= 1
                    progress = True
    lines = []
    for k in res:
        lines.append(head[k])
        for f in show[k]:
            lines.append('  %s %s %s — %s (%s)' % (f['level'], f['code'], f['where'], f['msg'][:160], f['owner']))
    hidden = sum(len(queues[k]) - len(show[k]) for k in res)
    if hidden:
        lines.append('  … +%d finding(s) in output/qa.json' % hidden)
    return lines, errors


def save(cfg, res, base, n_files):
    path = core.p(cfg['dir'], 'output', 'qa.json')
    current = core.read_json(path)
    now = datetime.datetime.now().isoformat(timespec='seconds')
    for stage, findings in res.items():
        current[stage] = {'when': now, 'base': base, 'files': n_files, 'findings': findings}
    core.write_json(path, current)
    try:
        import retro
        retro.record_qa(cfg['name'], res)
    except Exception as e:                                    # retro never breaks the QA
        print('(retro: %s)' % e, file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='studio.py qa')
    ap.add_argument('project', nargs='?')
    ap.add_argument('--stage', default='quick')
    ap.add_argument('--base')
    ap.add_argument('--all-files', action='store_true')
    ap.add_argument('--files')
    ap.add_argument('--table', action='store_true')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--worktree', help="pr-<n>: run on the PR's working copy")
    a = ap.parse_args(argv)
    if a.table:
        from qa import table_md
        sys.stdout.write(table_md())
        return 0
    if not a.project:
        ap.error('give the project')
    cfg = core.load(a.project)
    if a.worktree:                                            # working copy of a PR (studio.py pr --worktree)
        wt = core.p(cfg['dir'], 'output', 'worktrees', a.worktree)
        cfg['repo'] = wt
        a.base = a.base or core.read_json(wt + '.json').get('base')
    core.require_repo(cfg)
    if a.stage == 'all':
        stages = ORDER
    elif a.stage == 'quick':
        stages = ['static', 'requirements']
    else:
        stages = [s.strip() for s in a.stage.split(',')]
    files = [x.strip() for x in a.files.split(',')] if a.files else None
    res, base, n = execute(cfg, stages, a.base, a.all_files, files)
    save(cfg, res, base, n)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    lines, errors = summary(res, limits()['max_summary_lines'])
    print('\n'.join(lines))
    return 2 if errors else 0


if __name__ == '__main__':
    sys.exit(main())
