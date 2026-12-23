"""Fast static checks (no stack tool needed): secrets, conflicts, debugging, TODOs, large/sensitive files, diff
size and tests accompanying code. They look only at ADDED LINES (against the base or HEAD) — old code makes no
noise; a new file counts whole."""
import os
import re

import core
from qa import finding, limits, sql_checks

RE_SECRETS = [
    re.compile(r'AKIA[0-9A-Z]{16}'),                                         # AWS
    re.compile(r'-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----'),
    re.compile(r'\bgh[pousr]_[A-Za-z0-9]{30,}'),                              # GitHub
    re.compile(r'\bglpat-[A-Za-z0-9_-]{20,}'),                                # GitLab
    re.compile(r'\bxox[baprs]-[A-Za-z0-9-]{10,}'),                            # Slack
    re.compile(r'\bsk-(live|proj|ant)?[-_]?[A-Za-z0-9]{20,}'),                # Stripe/OpenAI/Anthropic
    re.compile(r'AIza[0-9A-Za-z_-]{35}'),                                     # Google
    re.compile(r'(?i)(password|passwd|senha|secret|token|api[_-]?key|client[_-]?secret|connectionstring)'
               r'["\']?\s*[:=]\s*["\']([^"\'\s$%{}<>]{8,})["\']'),
    re.compile(r'(?i)(Password|Pwd)=([^;"\'\s]{6,});'),                       # connection string
]
PLACEHOLDER = re.compile(r'(?i)(example|exemplo|changeme|change_me|placeholder|your[_-]|sua[_-]|xxx|\*\*\*|dummy|fake|test|'
                         r'local|senha123|password123|<|\$\{|process\.env|os\.environ|getenv|Configuration\[)')
SENSITIVE = re.compile(r'(^|/)(\.env(\.[\w-]+)?|id_rsa|id_ed25519|credentials\.json|.*\.(pem|key|pfx|p12|jks|keystore))$', re.I)
SENSITIVE_OK = re.compile(r'\.(example|sample|template|exemplo|dist)$|\.pub$', re.I)
DEBUGGING = {
    ('.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs', '.vue', '.svelte'): re.compile(r'\bconsole\.(log|debug)\(|^\s*debugger\s*;?\s*$'),
    ('.py',): re.compile(r'^\s*(print\(|breakpoint\(\)|import pdb|pdb\.set_trace\(\))'),
    ('.java', '.kt'): re.compile(r'System\.(out|err)\.print|\.printStackTrace\(\)'),
    ('.cs',): re.compile(r'\bConsole\.Write(Line)?\(|Debugger\.Break\(\)'),
    ('.php',): re.compile(r'\b(var_dump|print_r|dd|dump)\('),
    ('.go',): re.compile(r'\bfmt\.Print(ln|f)?\('),
    ('.rb',): re.compile(r'\b(binding\.pry|byebug|puts)\b'),
}
RE_TODO = re.compile(r'\b(TODO|FIXME|XXX|HACK)\b')
RE_CONFLICT = re.compile(r'^(<{7} |>{7} |={7}$)')
CODE_EXT = {'.js', '.jsx', '.ts', '.tsx', '.vue', '.svelte', '.py', '.java', '.kt', '.cs', '.php', '.go', '.rb', '.rs', '.mjs', '.cjs'}
BINARIES = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.pdf', '.zip', '.gz', '.jar', '.dll', '.exe', '.so', '.woff', '.woff2',
            '.ttf', '.mp4', '.mp3', '.lock'}


def added_lines(repo, path, base):
    """-> list of (line number, text) added in path since base (untracked file: all lines)."""
    if base == '*' or core.git(repo, 'ls-files', '--error-unmatch', '--', path)[0] != 0:   # '*' = whole file
        txt = core.read_text(os.path.join(repo, path), 2_000_000)
        return list(enumerate(txt.splitlines(), 1))
    ref = core.git_ok(repo, 'merge-base', base, 'HEAD') if base and base != 'HEAD' else []
    ref = ref[0] if ref else 'HEAD'
    _, lines = core.git(repo, 'diff', '-U0', '--no-color', ref, '--', path)
    out, n = [], 0
    for line in lines:
        m = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
        if m:
            n = int(m.group(1))
            continue
        if line.startswith('+') and not line.startswith('+++'):
            out.append((n, line[1:]))
            n += 1
    return out


def check_files(cfg, files, base=None, diff_level=True):
    repo = cfg['repo']
    lim = limits()
    out, total_added, touches_code, touches_tests = [], 0, False, False
    for path in files:
        owner = core.owner_of(path, cfg)
        ext = os.path.splitext(path)[1].lower()
        full = os.path.join(repo, path)
        if SENSITIVE.search(path) and not SENSITIVE_OK.search(path):
            ignored = core.git(repo, 'check-ignore', '-q', '--', path)[0] == 0
            if not ignored:
                out.append(finding('E06', where=path, msg='sensitive file outside .gitignore: %s' % path))
        try:
            kb = os.path.getsize(full) / 1024
        except OSError:
            continue
        if kb > lim['large_file_kb']:
            out.append(finding('E04', where=path, msg='%s is %.0f KB' % (path, kb), owner=owner))
        if ext in BINARIES or kb > 4096:
            continue
        is_test = owner == 'test-specialist'
        if is_test:
            touches_tests = True
        elif ext in CODE_EXT:
            touches_code = True
        dbg = next((rx for exts, rx in DEBUGGING.items() if ext in exts), None)
        added = added_lines(repo, path, base)
        total_added += len(added)
        for n, txt in added:
            where = '%s:%d' % (path, n)
            if RE_CONFLICT.match(txt):
                out.append(finding('E02', where=where, msg='conflict marker', owner=owner))
                continue
            for rx in RE_SECRETS:
                m = rx.search(txt)
                if m and not PLACEHOLDER.search(m.group(0)):
                    out.append(finding('E01', where=where, msg='possible secret: %s…' % m.group(0)[:12]))
                    break
            if dbg and not is_test and dbg.search(txt):
                out.append(finding('E03', where=where, msg='debugging: %s' % txt.strip()[:70], owner=owner))
            if RE_TODO.search(txt):
                out.append(finding('E05', where=where, msg=txt.strip()[:80], owner=owner))
        if not is_test and added and ext in sql_checks.LANGS:
            new = {n for n, _ in added}
            for n, first, last in sql_checks.find(ext, core.read_text(full, 2_000_000)):
                if new.intersection(range(first, last + 1)):
                    out.append(finding('E07', where='%s:%d' % (path, n), owner=owner))
    if not diff_level:                                        # hook: one file only, no whole-diff rules
        return out
    if total_added > lim['large_diff_lines']:
        out.append(finding('G01', where='diff', msg='%d lines added (limit %d)' % (total_added, lim['large_diff_lines'])))
    if touches_code and not touches_tests and cfg.get('require_tests', True):
        out.append(finding('T02', where='diff', msg='code changed without a test changed'))
    return out
