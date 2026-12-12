"""Short summary of long outputs (lint, tests, build): only the lines that decide something, with file:line."""
import re

RE_ERROR = re.compile(
    r'(error|erro|fail|failed|falh|exception|traceback|assert|✕|✗|×|FAILED|ERROR|\bE\s{3}|:\d+:\d+|\(\d+,\d+\)|'
    r'warning CS|error CS|error TS|BUILD FAILURE|panicked|undefined|cannot find|not found)', re.I)
RE_NOISE = re.compile(r'^\s*([=_-]{3,}.*[=_-]{3,}$|at |npm (warn|notice)|\[INFO\]|Downloading|Download|Progress|\d+%|─|=+$|-+$)', re.I)
RE_LOCATION = re.compile(r'([\w./\\-]+\.\w{1,6})[:(](\d+)')


def relevant_lines(lines, maximum=6):
    out, seen = [], set()
    for line in lines:
        s = line.strip()
        if not s or RE_NOISE.match(s) or not RE_ERROR.search(s):
            continue
        key = re.sub(r'\d+', '#', s)[:120]
        if key in seen:
            continue
        seen.add(key)
        out.append(s[:220])
        if len(out) >= maximum:
            break
    if not out:
        out = [line.strip()[:220] for line in lines if line.strip()][-min(3, maximum):]
    return out


def locations(lines, maximum=20):
    """-> list of 'file:line' cited in the output (to find the owner)."""
    out = []
    for line in lines:
        for path, n in RE_LOCATION.findall(line):
            loc = '%s:%s' % (path.replace('\\', '/'), n)
            if loc not in out:
                out.append(loc)
            if len(out) >= maximum:
                return out
    return out


def last_exception(lines):
    for i in range(len(lines) - 1, -1, -1):
        if re.match(r'^\w*(Error|Exception)\b', lines[i].strip()):
            loc = next((x.strip() for x in reversed(lines[:i]) if x.strip().startswith('File "')), '')
            return [x for x in (loc, lines[i].strip()) if x]
    return []
