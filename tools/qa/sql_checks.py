"""E07: SQL text built with variables (possible injection). Heuristic, no parser: finds string literals that start as SQL
and receive a value by interpolation, concatenation or a format call. Multi-line and split strings count as one.

Not reported: parameterized queries, UPPER_CASE constants, tagged templates (sql`...`, Prisma.$queryRaw`...`) and the
EF Core methods that turn the interpolation into parameters (FromSql, FromSqlInterpolated, ExecuteSql...).
Not seen: SQL assembled piece by piece (StringBuilder, query += ...); the reviewers cover that.
"""
import re

SQL = re.compile(r'\s*(?:SELECT\b.*?\bFROM\b|INSERT\s+(?:IGNORE\s+)?INTO\b|UPDATE\s+\S+\s+SET\b|DELETE\s+FROM\b|'
                 r'WITH\s+\w+\s+AS\s*\()', re.I | re.S)
CONSTANT = r'(?:\w+\.)*[A-Z][A-Z0-9_]+\b(?![.(\[])'
RE_CONSTANT = re.compile(r'\s*%s\s*$' % CONSTANT)

DQ = r'"(?:[^"\\\n]|\\[\s\S])*"'
SQ = r"'(?:[^'\\\n]|\\[\s\S])*'"
TRIPLE = r'"""(?:[^\\]|\\[\s\S])*?"""'
BACKTICK = r'`(?:[^`\\]|\\[\s\S])*`'
# languages whose plain strings may span lines: only when they start as SQL, so a stray quote does not swallow the file
MULTILINE_DQ = r'"(?=\s*(?:SELECT|INSERT|UPDATE|DELETE|WITH)\b)(?:[^"\\]|\\[\s\S])*"'
PLUS = r'\s*\+\s*(?=[A-Za-z_$(])'


def _lang(literal, interpolation=None, interpolated=lambda s: True, after=PLUS, before=None, placeholder=None,
          safe_before=None, join=r'\+'):
    """literal: one string; interpolation: a variable inside it (group 1 = expression), if interpolated(literal);
    after: a variable joined after it; before + placeholder: format call; safe_before: call that parameterizes."""
    piece = r'(?:%s)' % literal
    run = r'%s(?:\s*(?:%s\s*)?%s|\s*%s\s*%s)*' % (piece, join, piece, join, CONSTANT)

    def rx(p):
        return re.compile(p) if p else None
    return {'run': rx(run), 'piece': rx(piece), 'interpolation': rx(interpolation), 'interpolated': interpolated,
            'after': rx(after), 'before': rx(before), 'placeholder': rx(placeholder), 'safe_before': rx(safe_before)}


def _prefix(s):
    return re.match(r'[^"\'`]*', s).group(0)


PYTHON = _lang(r'(?<!\w)[rRbBfFuU]{0,2}(?:%s|%s|%s|%s)' % (TRIPLE, TRIPLE.replace('"', "'"), DQ, SQ), r'\{([^{}]+)\}',
               lambda s: 'f' in _prefix(s).lower(), after=PLUS + r'|\s*\)?\s*%\s*[A-Za-z_({]|\s*\)?\s*\.format\(')
JS = _lang('%s|%s|%s' % (BACKTICK, DQ, SQ), r'\$\{([^{}]*)', lambda s: s.startswith('`'))
CSHARP = _lang(r'(?:\$@|@\$|@)"(?:[^"]|"")*"|\$*%s|\$?%s' % (TRIPLE, DQ), r'\{([^{}]+)\}', lambda s: '$' in _prefix(s),
               before=r'[sS]tring\.Format\(\s*$', placeholder=r'\{\d',
               safe_before=r'\b(?:FromSql|FromSqlInterpolated|ExecuteSql(?:Interpolated)?(?:Async)?|SqlQuery)(?:<[^>]*>)?\(\s*$')
JAVA = _lang('%s|%s' % (TRIPLE, DQ), before=r'String\.format\(\s*$', placeholder=r'%[\d$]*s',
             after=PLUS + r'|\s*\.formatted\(')
KOTLIN = _lang('%s|%s' % (TRIPLE, DQ), r'\$\{?([A-Za-z_][\w.]*)', after=PLUS + r'|\s*\.format\(')
PHP = _lang('%s|%s|%s' % (MULTILINE_DQ, DQ, SQ), r'(?<!\\)\$([A-Za-z_]\w*)', lambda s: s.startswith('"'),
            after=r'\s*\.\s*(?:\$|[A-Za-z_]\w*\()', before=r'sprintf\(\s*$', placeholder=r'%[\d$]*s', join=r'\.')
GO = _lang('%s|%s' % (BACKTICK, DQ), before=r'Sprintf\(\s*$', placeholder=r'%[svq]')
RUBY = _lang('%s|%s' % (DQ, SQ), r'#\{([^}]*)', lambda s: s.startswith('"'))
RUST = _lang('%s|%s' % (MULTILINE_DQ, DQ), before=r'format!\(\s*$', placeholder=r'\{')
LANGS = {'.py': PYTHON, '.cs': CSHARP, '.java': JAVA, '.kt': KOTLIN, '.php': PHP, '.go': GO, '.rb': RUBY, '.rs': RUST}
LANGS.update({e: JS for e in ('.js', '.jsx', '.ts', '.tsx', '.mjs', '.cjs')})


def _variable(lang, text, run):
    """-> position of the first variable that enters the SQL of this run of literals, or None."""
    before = text[max(0, run.start() - 80):run.start()]
    if lang['safe_before'] and lang['safe_before'].search(before):
        return None
    if text[run.start()] == '`' and re.search(r'[\w>)\]]$', before):                      # tagged template
        return None
    if lang['interpolation']:
        for piece in lang['piece'].finditer(run.group(0)):
            if not lang['interpolated'](piece.group(0)):
                continue
            body = piece.group(0).replace('{{', '  ').replace('}}', '  ')
            for m in lang['interpolation'].finditer(body):
                if not RE_CONSTANT.match(m.group(1)):
                    return run.start() + piece.start() + m.start()
    m = lang['after'].match(text, run.end())
    if m:
        return m.end() - 1
    if lang['before'] and lang['before'].search(before):
        m = lang['placeholder'].search(run.group(0))
        if m:
            return run.start() + m.start()
    return None


def find(ext, text):
    """-> list of (line of the variable, first line, last line) of each SQL built with variables."""
    lang = LANGS.get(ext)
    if not lang:
        return []
    out = []
    for run in lang['run'].finditer(text):
        sql = ''.join(p.group(0)[len(_prefix(p.group(0))):].strip('"\'`') for p in lang['piece'].finditer(run.group(0)))
        if not SQL.match(sql):
            continue
        pos = _variable(lang, text, run)
        if pos is not None:
            first = text.count('\n', 0, run.start()) + 1
            line = text.count('\n', 0, pos) + 1
            out.append((line, first, max(line, text.count('\n', 0, run.end()) + 1)))
    return out
