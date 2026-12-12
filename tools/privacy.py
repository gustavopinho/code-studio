"""Privacy check of the studio ITSELF: no client project and no personal data goes into the studio's git.

    python studio.py privacy                  staged files (what goes into the next commit)
    python studio.py privacy --all-files      every tracked file + new files that are not ignored
    python studio.py privacy --install-hook   installs the git pre-commit hook that runs the check

Codes (an error blocks the commit; a warning only informs):
  P01 error    project file (projects/<p>/, except _template) going into git
  P02 error    project/client/repo name (folders in projects/, project.json, privacy.local.json -> "terms")
  P03 error    real e-mail (outside example domains and the GitHub noreply)
  P04 error    personal path (C:/Users/<name>, /home/<name>, /Users/<name>)
  P05 error    CPF/CNPJ (Brazilian tax IDs); warning: phone number
  P06 error    secret (same patterns as QA E01)
  P07 warning  commit author e-mail is not the GitHub noreply
False positive: add `privacy:ok` to the line (with the reason next to it).
"""
import os
import re
import subprocess
import sys

import core

OK_MARK = 'privacy:ok'
RE_EMAIL = re.compile(r'\b[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b')
EMAIL_OK = re.compile(r'(?i)@(([\w-]+\.)*(example|exemplo|company|yourcompany|empresa|suaempresa|domain|test|localhost)'
                      r'\.[a-z.]+|users\.noreply\.github\.com)$|^(you|your\.?name|user|jane|john|voce|usuario|fulano|git)@')
RE_PATH = re.compile(r'(?i)(?:[A-Z]:[/\\]+Users|/home|/Users)[/\\]+([^/\\\s"\'`<>$%{}]+)')
PATH_OK = {'you', 'yourname', 'user', 'username', 'name', 'public', 'default', 'shared', 'runner', 'voce', 'usuario'}
RE_CPF = re.compile(r'(?<![\d.])\d{3}\.\d{3}\.\d{3}-\d{2}(?![\d-])')
RE_CNPJ = re.compile(r'(?<![\d.])\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?![\d-])')
RE_PHONE = re.compile(r'\(\d{2}\)\s?9?\d{4}-\d{4}')
BINARIES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.pdf', '.zip', '.gz', '.docx', '.xlsx', '.pyc'}


def _git(*args):
    r = subprocess.run(['git', '-C', core.ROOT] + list(args), capture_output=True, text=True, encoding='utf-8')
    return r.stdout if r.returncode == 0 else ''


def private_terms(root=None):
    """Names that must not appear: folders in projects/, repo name and project.json fields, local terms."""
    root = root or core.ROOT
    terms = set()
    folder = os.path.join(root, 'projects')
    if os.path.isdir(folder):
        for name in os.listdir(folder):
            if name.startswith(('_', '.')) or not os.path.isdir(os.path.join(folder, name)):
                continue
            terms.add(name)
            cfg = core.read_json(os.path.join(folder, name, 'project.json'), {}) or {}
            if cfg.get('repo'):
                terms.add(os.path.basename(os.path.normpath(str(cfg['repo']))))
            for field in ('name', 'client'):
                if isinstance(cfg.get(field), str):
                    terms.add(cfg[field])
    local = core.read_json(os.path.join(root, 'privacy.local.json'), {}) or {}
    terms.update(t for t in local.get('terms', []) if isinstance(t, str))
    return sorted(t for t in terms if len(t.strip()) >= 3)


def check_path(rel):
    rel = rel.replace('\\', '/')
    if rel.startswith('projects/') and not rel.startswith('projects/_template/') and rel.count('/') >= 2:
        return [('P01', 'error', rel, "project file does not go into the studio's git")]
    return []


def check_text(rel, text, terms=()):
    from qa import static_checks  # same secret patterns as the QA
    found = []
    rx_terms = [(t, re.compile(r'(?i)(?<![\w-])' + re.escape(t) + r'(?![\w-])')) for t in terms]
    for n, line in enumerate(text.splitlines(), 1):
        if OK_MARK in line:
            continue
        where = '%s:%d' % (rel, n)
        for t, rx in rx_terms:
            if rx.search(line):
                found.append(('P02', 'error', where, 'project/client name: "%s"' % t))
        for m in RE_EMAIL.finditer(line):
            if not EMAIL_OK.search(m.group(0)):
                found.append(('P03', 'error', where, 'real e-mail: %s' % m.group(0)))
        for m in RE_PATH.finditer(line):
            if m.group(1).lower() not in PATH_OK:
                found.append(('P04', 'error', where, 'personal path: %s' % m.group(0)))
        if RE_CPF.search(line) or RE_CNPJ.search(line):
            found.append(('P05', 'error', where, 'CPF/CNPJ'))
        elif RE_PHONE.search(line):
            found.append(('P05', 'warning', where, 'phone number'))
        for rx in static_checks.RE_SECRETS:
            m = rx.search(line)
            if m and not static_checks.PLACEHOLDER.search(m.group(0)):
                found.append(('P06', 'error', where, 'secret'))
                break
    return found


def check_author():
    email = _git('config', 'user.email').strip()
    if email and not email.endswith('@users.noreply.github.com'):
        return [('P07', 'warning', 'git config user.email', 'author is not the GitHub noreply; it becomes public in commits')]
    return []


def files(all_files=False):
    if all_files:
        out = _git('ls-files', '-co', '--exclude-standard')
    else:
        out = _git('diff', '--cached', '--name-only', '--diff-filter=ACMR')
    return [line for line in out.splitlines() if line.strip()]


def check(paths, root=None, terms=None):
    root = root or core.ROOT
    terms = private_terms(root) if terms is None else terms
    found = []
    for rel in paths:
        rel = rel.replace('\\', '/')
        found += check_path(rel)
        full = os.path.join(root, rel)
        if os.path.splitext(rel)[1].lower() in BINARIES or not os.path.isfile(full):
            continue
        try:
            with open(full, encoding='utf-8') as f:
                text = f.read()
        except (UnicodeDecodeError, OSError):
            continue
        found += check_text(rel, text, terms)
    return found


HOOK = ('#!/bin/sh\n'
        "# code-studio: blocks client projects and personal data in the studio's git (studio.py privacy)\n"
        'cd "$(git rev-parse --show-toplevel)" || exit 1\n'
        'if command -v python >/dev/null 2>&1; then exec python studio.py privacy; fi\n'
        'exec py studio.py privacy\n')


def install_hook():
    folder = _git('rev-parse', '--git-path', 'hooks').strip()
    if not folder:
        sys.exit('not a git repository')
    if not os.path.isabs(folder):
        folder = os.path.join(core.ROOT, folder)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, 'pre-commit')
    with open(target, 'w', encoding='utf-8', newline='\n') as f:
        f.write(HOOK)
    os.chmod(target, 0o755)
    print('pre-commit installed: ' + target.replace('\\', '/'))
    return 0


def main(argv):
    if '--install-hook' in argv:
        return install_hook()
    paths = files('--all-files' in argv)
    found = check(paths) + check_author()
    errors = [f for f in found if f[1] == 'error']
    for code, level, where, msg in found[:20]:
        print('[%s %s] %s - %s' % (code, level, where, msg))
    if len(found) > 20:
        print('... and %d more' % (len(found) - 20))
    print('privacy: %d file(s), %d error(s), %d warning(s)%s' % (
        len(paths), len(errors), len(found) - len(errors),
        '' if not errors else ' - fix them or add `%s` to the line, with the reason' % OK_MARK))
    return 2 if errors else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
