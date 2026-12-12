"""code-studio — command line for the requirements -> design -> code -> review -> delivery pipeline.

    python studio.py doctor                               checks Python, git, gh/az/glab and the stack tools
    python studio.py new <p> --repo <path> [--base main] [--language pt-BR]
                                                          creates projects/<p> and links the repo to Claude Code
    python studio.py link <p>                             (re)grants Claude Code access to the repo (settings.local.json)
    python studio.py map <p> [--sections git,stack,...]   the project in ~2k tokens (start here)
    python studio.py stack <p> [--json]                   detected modules and commands (lint, tests, build)
    python studio.py qa <p> [--stage quick|all|static,lint,...] [--base X] [--all-files] [--worktree pr-N]
                                                          early verification (short summary; exit 2 on error)
    python studio.py qa --table                           table of codes (docs/QA.md)
    python studio.py trace <p>                            matrix requirement -> tasks -> tests/code -> commits
    python studio.py import <p> jira|azure|github|gitlab|file <ids/files> [--jql/--wiql/--label ...]
    python studio.py diff <p> [--base X] [--label name]   review material of the local diff in review/diff_<branch>/
    python studio.py pr <p> <n> [--platform ...] [--worktree]   review material of a PR in review/pr_<n>/
    python studio.py comment <p> <n> <file.md>            posts the review report on the PR (asks for confirmation)
    python studio.py retro [add|close|promote|closeout|usage|lessons]   learnings (<= 10 lines)
    python studio.py c <command> <p> [...]                any command with the log in a file and only the summary (<= 12 lines)
    python studio.py clean <p>                            removes the project's PR worktrees
    python studio.py privacy [--all-files|--install-hook] keeps client projects/personal data out of the studio's git

On Windows, also: studio.bat <command> ...  (or  py studio.py ...).
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))

import core  # noqa: E402

TEMPLATE_FILES = ('STATE.md', 'requirements/requirements.md', 'design/architecture.md', 'design/plan.md')


def cmd_doctor(_):
    ok = True
    print('Python %s (%s)' % (sys.version.split()[0], sys.executable))
    if sys.version_info < (3, 10):
        print('  ! needs Python 3.10+')
        ok = False
    tools = [('git', True, 'git --version'), ('gh', False, 'gh --version'), ('az', False, 'az --version'),
             ('glab', False, 'glab --version'), ('node', False, 'node --version'), ('npm', False, 'npm --version'),
             ('dotnet', False, 'dotnet --version'), ('java', False, 'java -version'), ('mvn', False, 'mvn -v'),
             ('php', False, 'php --version'), ('composer', False, 'composer --version'), ('go', False, 'go version'),
             ('cargo', False, 'cargo --version'), ('ruff', False, 'ruff --version'), ('pdftotext', False, None)]
    for name, required, cmd in tools:
        w = shutil.which(name)
        if not w:
            print('  %s %s: not found%s' % ('!' if required else '-', name, ' (required)' if required else ''))
            ok = ok and not required
            continue
        ver = ''
        if cmd:
            _, lines = core.run(cmd, timeout=30)
            ver = next((line.strip() for line in lines if line.strip()), '')[:60]
        print('  ok %s %s' % (name, ver))
    for mod, hint in (('fitz', 'PDF requirements: py -m pip install pymupdf'),):
        try:
            __import__(mod)
            print('  ok %s' % mod)
        except ImportError:
            print('  - %s missing (%s)' % (mod, hint))
    if shutil.which('gh'):
        code, _ = core.run(['gh', 'auth', 'status'], timeout=30)
        print('  %s gh authenticated' % ('ok' if code == 0 else '- (run: gh auth login) —'))
    for env, use in (('JIRA_TOKEN', 'Jira'), ('AZURE_DEVOPS_PAT', 'Azure DevOps'), ('GITLAB_TOKEN', 'GitLab')):
        print('  %s %s (%s)' % ('ok' if os.environ.get(env) else '-', env, use))
    print('  language: %s (config.json -> "language")' % core.language())
    for p in core.list_projects():
        cfg = core.load(p)
        print('  project %s -> %s %s' % (p, cfg.get('repo'), '' if os.path.isdir(cfg.get('repo') or '') else '(REPO NOT FOUND)'))
    print('RESULT: %s' % ('OK' if ok else 'SOMETHING IS MISSING'))
    return 0 if ok else 1


def _link(cfg):
    """Adds the repo to .claude/settings.local.json -> permissions.additionalDirectories (not versioned)."""
    path = os.path.join(ROOT, '.claude', 'settings.local.json')
    s = core.read_json(path)
    perm = s.setdefault('permissions', {})
    dirs = perm.setdefault('additionalDirectories', [])
    repo = cfg['repo']
    if repo not in dirs:
        dirs.append(repo)
        core.write_json(path, s)
        return True
    return False


def cmd_new(argv):
    import argparse
    ap = argparse.ArgumentParser(prog='studio.py new')
    ap.add_argument('project')
    ap.add_argument('--repo', required=True, help='path of the code repository (outside the studio)')
    ap.add_argument('--base', help='base branch (default: origin/HEAD, main, master or develop)')
    ap.add_argument('--language', help='language of the artifacts and replies (default: config.json -> "language", or pt-BR)')
    a = ap.parse_args(argv)
    target = core.project_dir(a.project, create=True)
    if os.path.exists(target):
        sys.exit('already exists: %s (use /continue %s)' % (target, a.project))
    repo = os.path.abspath(a.repo).replace('\\', '/')
    if not os.path.isdir(os.path.join(repo, '.git')) and core.git(repo, 'rev-parse', '--git-dir')[0] != 0:
        sys.exit('not a git repository: %s' % repo)
    if os.path.abspath(repo).lower().startswith(ROOT.lower()):
        sys.exit('the code repo must live OUTSIDE the studio folder')
    shutil.copytree(os.path.join(ROOT, 'projects', '_template'), target)
    cfg = core.read_json(os.path.join(target, 'project.json'))
    cfg['repo'] = repo
    cfg['language'] = a.language or core.language()
    if a.base:
        cfg['base'] = a.base
    core.write_json(os.path.join(target, 'project.json'), cfg)
    for name in TEMPLATE_FILES:
        c = os.path.join(target, name)
        if os.path.isfile(c):
            with open(c, encoding='utf-8') as f:
                t = f.read().replace('<project>', a.project)
            with open(c, 'w', encoding='utf-8') as f:
                f.write(t)
    cfg = core.load(a.project)
    _link(cfg)
    import stack
    print('project created: projects/%s  (repo %s, base %s, origin %s, language %s)' % (
        a.project, repo, core.default_base(repo, cfg), core.remote(repo).get('platform') or '—', cfg['language']))
    print('\n'.join(stack.summary(stack.modules(cfg))))
    print('repo granted to Claude Code in .claude/settings.local.json (reopen claude if it is already open)')
    print('next: requirements in projects/%s/input/ (or studio.py import) and  /new-project %s' % (a.project, a.project))
    return 0


def cmd_link(argv):
    cfg = core.load(argv[0])
    core.require_repo(cfg)
    print('linked' if _link(cfg) else 'already linked', cfg['repo'])
    return 0


def cmd_stack(argv):
    import stack
    cfg = core.load(argv[0])
    mods = stack.modules(cfg)
    print(json.dumps(mods, ensure_ascii=False, indent=1) if '--json' in argv else '\n'.join(stack.summary(mods)))
    return 0


def cmd_trace(argv):
    import requirements
    cfg = core.load(argv[0])
    core.require_repo(cfg)
    md, m = requirements.matrix_md(cfg)
    target = core.p(cfg['dir'], 'requirements', 'traceability.md')
    with open(target, 'w', encoding='utf-8') as f:
        f.write(md)
    no_test = [x['id'] for x in m if not x['tests'] and x['status'] != 'cancelled']
    no_task = [x['id'] for x in m if not x['tasks'] and x['status'] != 'cancelled']
    print('%d requirement(s): %d with tests, %d without a task in the plan -> projects/%s/requirements/traceability.md'
          % (len(m), len(m) - len(no_test), len(no_task), cfg['name']))
    if no_test:
        print('no test: ' + ', '.join(no_test[:20]))
    if no_task:
        print('no task: ' + ', '.join(no_task[:20]))
    return 0


def cmd_c(argv):
    """Runs 'studio.py <command> <p> ...' with the full log in projects/<p>/output/logs/ and only the summary on screen."""
    if len(argv) < 2:
        sys.exit('usage: python studio.py c <command> <project> [...]')
    from qa import compact
    cfg = core.load(argv[1])
    logs = core.p(cfg['dir'], 'output', 'logs')
    os.makedirs(logs, exist_ok=True)
    log = core.p(logs, 'c_%s.log' % argv[0])
    r = subprocess.run([sys.executable, os.path.join(ROOT, 'studio.py')] + argv, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=core.env_utf8())
    lines = (r.stdout + '\n' + r.stderr).splitlines()
    with open(log, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    useful = [line for line in lines if line.strip()]
    summary = useful if len(useful) <= 12 else compact.relevant_lines(useful, 6) + useful[-5:]
    print('\n'.join(summary[:12]))
    print('(exit %d · full log: %s)' % (r.returncode, os.path.relpath(log, ROOT).replace('\\', '/')))
    return r.returncode


def cmd_clean(argv):
    cfg = core.load(argv[0])
    folder = core.p(cfg['dir'], 'output', 'worktrees')
    n = 0
    if os.path.isdir(folder):
        for d in os.listdir(folder):
            c = core.p(folder, d)
            if os.path.isdir(c):
                core.git(cfg['repo'], 'worktree', 'remove', '--force', c)
                n += 1
        core.git(cfg['repo'], 'worktree', 'prune')
        shutil.rmtree(folder, ignore_errors=True)
    for ref in core.git_ok(cfg['repo'], 'for-each-ref', '--format=%(refname)', 'refs/codestudio/'):
        core.git(cfg['repo'], 'update-ref', '-d', ref)
    print('%d worktree(s) removed; refs refs/codestudio/* deleted' % n)
    return 0


def main():
    for stream in (sys.stdout, sys.stderr):           # redirected output on Windows would default to cp1252
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    argv = sys.argv[1:]
    if not argv or argv[0] in ('-h', '--help', 'help'):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd == 'qa':
        from qa import run
        return run.main(rest)
    if cmd == 'map':
        import project_map
        return project_map.main(rest)
    if cmd == 'retro':
        import retro
        return retro.main(rest)
    if cmd == 'privacy':
        import privacy
        return privacy.main(rest)
    if cmd == 'import':
        from integrations import tickets
        return tickets.main(rest)
    if cmd in ('diff', 'pr', 'comment'):
        from integrations import pr
        return pr.main(rest, cmd)
    fn = {'doctor': cmd_doctor, 'new': cmd_new, 'link': cmd_link, 'stack': cmd_stack,
          'trace': cmd_trace, 'c': cmd_c, 'clean': cmd_clean}.get(cmd)
    if not fn:
        sys.exit('unknown command: %s\n%s' % (cmd, __doc__))
    if cmd != 'doctor' and not rest:
        sys.exit('give the project: python studio.py %s <project>' % cmd)
    return fn(rest)


if __name__ == '__main__':
    sys.exit(main() or 0)
