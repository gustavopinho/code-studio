"""Claude Code PostToolUse hook (early verification): after each Edit/Write, runs the right check and returns a
short summary to the agent — without it having to call anything or read logs.

  file in a project's REPO                     -> static check of the new lines + lint of that file only  (~1-10 s)
  projects/<p>/requirements/requirements.md    -> requirements structure (IDs, criteria, ambiguity)
  projects/<p>/design/plan.md                  -> tasks x requirements
  any other file                               -> nothing

Output (Claude Code JSON): ok -> additionalContext with the summary; error -> {"decision": "block", "reason": ...}
(the file is already written; "block" only makes the agent read and fix before moving on).
Turn off: environment variable CODESTUDIO_HOOK=0 or the file .claude/hooks/DISABLED.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools'))


def reply(context=None, block=None):
    if block:
        print(json.dumps({'decision': 'block', 'reason': block}, ensure_ascii=False))
    elif context:
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': context}},
                         ensure_ascii=False))


def main():
    if os.environ.get('CODESTUDIO_HOOK') == '0' or os.path.exists(os.path.join(HERE, 'DISABLED')):
        return 0
    try:
        ev = json.loads(sys.stdin.read() or '{}')
    except ValueError:
        return 0
    path = (ev.get('tool_input') or {}).get('file_path') or (ev.get('tool_response') or {}).get('filePath') or ''
    if not path:
        return 0
    import core
    from qa import run
    name, kind, rel = core.project_of_file(path)
    if not name:
        return 0
    cfg = core.load(name)
    if kind == 'studio':
        if rel not in ('requirements/requirements.md', 'design/plan.md'):
            return 0
        res, _, _ = run.execute(cfg, ['requirements'], files=[])
    else:
        if rel.startswith('.git/'):
            return 0
        res, _, _ = run.execute(cfg, ['static', 'lint_files'], files=[rel])
        res = {'file' if k == 'static' else 'lint': v for k, v in res.items()}
    lines, errors = run.summary(res, 10)
    if not any(f for v in res.values() for f in v if f['level'] in ('error', 'warning')):
        reply('[qa] %s ok' % rel)
        return 0
    text = '\n'.join(lines)
    if errors:
        reply(block='Fix before moving on (%s):\n%s' % (rel, text))
    else:
        reply(text)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:                                    # the hook never breaks the session
        reply('[qa] hook failed: %s (CODESTUDIO_HOOK=0 turns it off)' % e)
        sys.exit(0)
