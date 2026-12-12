"""code-studio core: paths, project.json, git, file owners and command execution.

A studio PROJECT (projects/<p>/) holds progress, requirements, design and reviews; the CODE lives in the external
repository pointed to by projects/<p>/project.json -> "repo". Nothing from the studio is written to the repo.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
PROJECTS = os.path.join(ROOT, 'projects')
DEFAULT_LANGUAGE = 'pt-BR'
IGNORED_DIRS = {'.git', 'node_modules', 'bin', 'obj', 'dist', 'build', 'out', 'target', 'vendor', '.venv', 'venv',
                '__pycache__', '.next', '.nuxt', '.angular', 'coverage', '.idea', '.vs', '.vscode', '.gradle',
                '.mypy_cache', '.pytest_cache', '.ruff_cache', '.tox', 'packages'}


# ------------------------------------------------------------------------------------------ util
def p(*parts):
    """Path with '/' (works the same on Windows and Git Bash)."""
    return os.path.join(*parts).replace('\\', '/')


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {} if default is None else default


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
    os.replace(tmp, path)


def read_text(path, limit=None):
    try:
        with open(path, encoding='utf-8', errors='replace') as f:
            return f.read(limit) if limit else f.read()
    except (FileNotFoundError, IsADirectoryError):
        return ''


def studio_cfg():
    """Root config.json (language, Jira/Azure/GitLab URLs; tokens only in environment variables)."""
    return read_json(p(ROOT, 'config.json'))


def language(cfg=None):
    """Language for conversation and artifacts: project.json -> config.json -> pt-BR."""
    return (cfg or {}).get('language') or studio_cfg().get('language') or DEFAULT_LANGUAGE


def env_utf8():
    return dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')


def run(cmd, cwd=None, timeout=None, shell=None):
    """-> (exit code, lines). A string cmd uses the shell (stack commands come as text)."""
    if shell is None:
        shell = isinstance(cmd, str)
    try:
        r = subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=env_utf8(), timeout=timeout)
        return r.returncode, (r.stdout + ('\n' if r.stdout and r.stderr else '') + r.stderr).splitlines()
    except subprocess.TimeoutExpired:
        return 124, ['TimeoutError: exceeded %s s' % timeout]
    except FileNotFoundError as e:
        return 127, ['command not found: %s' % e]


# ------------------------------------------------------------------------------------------ project
def project_dir(name, create=False):
    d = p(PROJECTS, name)
    if not create and not os.path.isdir(d):
        sys.exit('project not found: %s (create it with: python studio.py new %s --repo <path>)' % (d, name))
    return d


def list_projects():
    if not os.path.isdir(PROJECTS):
        return []
    return sorted(n for n in os.listdir(PROJECTS) if not n.startswith('_') and os.path.isfile(p(PROJECTS, n, 'project.json')))


def load(name):
    """-> project.json dict + computed keys: name, dir, repo (absolute, with '/')."""
    d = project_dir(name)
    cfg = read_json(p(d, 'project.json'))
    repo = cfg.get('repo') or ''
    if repo and not os.path.isabs(repo):
        repo = os.path.abspath(os.path.join(d, repo))
    cfg.update(name=name, dir=d, repo=repo.replace('\\', '/') if repo else '')
    return cfg


def require_repo(cfg):
    if not cfg.get('repo') or not os.path.isdir(cfg['repo']):
        sys.exit('repo of project %s not found: "%s" — fix "repo" in projects/%s/project.json'
                 % (cfg['name'], cfg.get('repo'), cfg['name']))
    return cfg['repo']


def normalize_path(path):
    """Turns /c/... (Git Bash) into C:/... on Windows and uses '/' everywhere."""
    m = re.match(r'^/([a-zA-Z])/(.*)$', path or '')
    if m and os.name == 'nt':
        path = '%s:/%s' % (m.group(1).upper(), m.group(2))
    return os.path.abspath(path).replace('\\', '/') if path else ''


def project_of_file(path):
    """-> (name, 'repo'|'studio', relative path) of the project the file belongs to, or (None, None, None)."""
    a = normalize_path(path)
    al = a.lower()
    for name in list_projects():
        cfg = load(name)
        for kind, base in (('studio', cfg['dir']), ('repo', cfg.get('repo'))):
            if not base:
                continue
            b = os.path.abspath(base).replace('\\', '/').rstrip('/') + '/'
            if al.startswith(b.lower()):
                return name, kind, a[len(b):]
    return None, None, None


# ------------------------------------------------------------------------------------------ owners
DEFAULT_OWNERS = {
    'test-specialist': ['**/test/**', '**/tests/**', '**/__tests__/**', '**/*.test.*', '**/*.spec.*',
                        '**/*Test.java', '**/*Tests.cs', '**/*Test.cs', '**/test_*.py', '**/*_test.py', '**/*_test.go'],
    'data-specialist': ['**/migrations/**', '**/Migrations/**', '**/db/**', '**/*.sql', '**/prisma/**',
                        '**/alembic/**', '**/flyway/**', '**/liquibase/**'],
    'frontend-developer': ['**/*.tsx', '**/*.jsx', '**/*.vue', '**/*.svelte', '**/*.html', '**/*.css', '**/*.scss',
                           '**/*.less', '**/components/**', '**/pages/**', '**/app/**/*.component.*', 'web/**',
                           'frontend/**', 'client/**', 'src/app/**'],
    'backend-developer': ['**/*.cs', '**/*.java', '**/*.kt', '**/*.py', '**/*.go', '**/*.php', '**/*.rb',
                          '**/*.rs', '**/*.ts', '**/*.js'],
    'delivery-writer': ['**/*.md', 'docs/**'],
}


def _matches(path, pattern):
    if fnmatch.fnmatch(path, pattern):
        return True
    if pattern.startswith('**/'):                      # '**/x' also matches 'x' at the root
        return fnmatch.fnmatch(path, pattern[3:])
    return False


def owner_of(rel_path, cfg=None):
    """Owner agent of a repo file: project.json "owners" (in order), then the default table. First match wins."""
    c = (rel_path or '').replace('\\', '/').lstrip('./')
    tables = []
    if cfg and cfg.get('owners'):
        tables.append(cfg['owners'])
    if not cfg or cfg.get('default_owners', True):
        tables.append(DEFAULT_OWNERS)
    for t in tables:
        for agent, patterns in t.items():
            if any(_matches(c, pt) for pt in patterns):
                return agent
    return 'orchestrator'


# ------------------------------------------------------------------------------------------ git
def git(repo, *args, timeout=60):
    return run(['git', '-C', repo] + list(args), timeout=timeout)


def git_ok(repo, *args):
    code, lines = git(repo, *args)
    return lines if code == 0 else []


def current_branch(repo):
    return (git_ok(repo, 'rev-parse', '--abbrev-ref', 'HEAD') or ['?'])[0]


def default_base(repo, cfg=None):
    """Base branch for diffs: project.json "base" -> origin/HEAD -> local main/master/develop."""
    if cfg and cfg.get('base'):
        return cfg['base']
    r = git_ok(repo, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD')
    if r:
        return r[0]
    for b in ('main', 'master', 'develop'):
        if git(repo, 'rev-parse', '--verify', '--quiet', b)[0] == 0:
            return b
    return 'HEAD'


def remote(repo):
    """-> dict(platform, host, owner, repo, org, project, url) from origin."""
    url = (git_ok(repo, 'remote', 'get-url', 'origin') or [''])[0].strip()
    info = {'url': url, 'platform': None}
    if not url:
        return info
    u = re.sub(r'^git@([^:]+):', r'https://\1/', url)
    u = re.sub(r'^ssh://git@', 'https://', u)
    u = re.sub(r'\.git$', '', u)
    m = re.match(r'https?://(?:[^@/]+@)?([^/]+)/(.*)$', u)
    if not m:
        return info
    host, path = m.group(1), m.group(2).strip('/')
    info['host'] = host
    if 'github' in host:
        parts = path.split('/')
        info.update(platform='github', owner=parts[0], repo=parts[1] if len(parts) > 1 else '')
    elif 'dev.azure.com' in host or 'visualstudio.com' in host:
        # dev.azure.com/{org}/{project}/_git/{repo}  |  ssh.dev.azure.com:v3/{org}/{project}/{repo}
        parts = [x for x in path.split('/') if x not in ('_git', 'v3')]
        if 'visualstudio.com' in host:
            parts = [host.split('.')[0]] + parts
        if len(parts) >= 3:
            from urllib.parse import unquote
            info.update(platform='azure', org=unquote(parts[0]), project=unquote(parts[1]), repo=unquote(parts[2]))
    elif 'gitlab' in host:
        info.update(platform='gitlab', repo=path)
    else:
        info.update(platform='unknown', repo=path)
    return info


def tracked_files(repo):
    return [line for line in git_ok(repo, 'ls-files') if line.strip()]


def changed_files(repo, base=None):
    """Files changed against the base (merge-base) + uncommitted + new untracked."""
    names = set()
    if base and base != 'HEAD':
        names.update(git_ok(repo, 'diff', '--name-only', '--diff-filter=ACMR', '%s...HEAD' % base))
    names.update(git_ok(repo, 'diff', '--name-only', '--diff-filter=ACMR', 'HEAD'))
    names.update(git_ok(repo, 'ls-files', '--others', '--exclude-standard'))
    return sorted(n for n in names if n.strip() and os.path.isfile(os.path.join(repo, n)) and relevant(n))


def relevant(rel_path):
    """Outside generated folders (node_modules, bin, obj, __pycache__...) and not bytecode."""
    return not any(part in IGNORED_DIRS for part in rel_path.split('/')[:-1]) and not rel_path.endswith(('.pyc', '.pyo', '.class'))
