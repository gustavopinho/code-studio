"""Review material: local diff or Pull Request (GitHub, Azure DevOps, GitLab) in projects/<p>/review/<label>/.

  python studio.py diff <p> [--base origin/main] [--label my-branch]    current branch + uncommitted against the base
  python studio.py pr <p> <n> [--platform github|azure|gitlab] [--worktree]
        meta.md (title, description, author, branches, link), diff.patch, files.md (file, +/-, owner)
        --worktree: working copy of the PR in projects/<p>/output/worktrees/pr-<n> (to run QA/tests on it:
                    python studio.py qa <p> --worktree pr-<n> --stage all)
  python studio.py comment <p> <n> <file.md> [--platform ...]   posts the report as a PR comment

Tokens: GitHub through gh (gh auth login); Azure DevOps AZURE_DEVOPS_PAT; GitLab GITLAB_TOKEN.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

import core
from integrations import http


def _folder(cfg, label):
    d = core.p(cfg['dir'], 'review', re.sub(r'[^\w.-]+', '_', label))
    os.makedirs(d, exist_ok=True)
    return d


def _files_md(cfg, repo, rng):
    lines = ['| file | + | - | owner |', '|---|---|---|---|']
    tot_a = tot_r = 0
    for line in core.git_ok(repo, 'diff', '--numstat', *rng):
        parts = line.split('\t')
        if len(parts) != 3:
            continue
        a, r, path = parts
        a, r = (int(a), int(r)) if a.isdigit() and r.isdigit() else (0, 0)
        tot_a += a
        tot_r += r
        lines.append('| %s | %d | %d | %s |' % (path, a, r, core.owner_of(path, cfg)))
    lines.append('| **total** | **%d** | **%d** | |' % (tot_a, tot_r))
    return '\n'.join(lines) + '\n', tot_a, tot_r, len(lines) - 3


def _write(folder, name, text):
    with open(core.p(folder, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def local_diff(cfg, base=None, label=None):
    repo = core.require_repo(cfg)
    base = base or core.default_base(repo, cfg)
    br = core.current_branch(repo)
    folder = _folder(cfg, 'diff_' + (label or br))
    mb = core.git_ok(repo, 'merge-base', base, 'HEAD')
    ref = mb[0] if mb else base
    patch = '\n'.join(core.git(repo, 'diff', '--no-color', '-M', ref)[1])           # commits + uncommitted
    new = [n for n in core.git_ok(repo, 'ls-files', '--others', '--exclude-standard') if core.relevant(n)]
    for n in new:                                                                   # new file, like git diff
        lines = core.read_text(os.path.join(repo, n), 2_000_000).splitlines()
        patch += '\ndiff --git a/%s b/%s\nnew file\n--- /dev/null\n+++ b/%s\n@@ -0,0 +1,%d @@\n%s' % (
            n, n, n, len(lines), '\n'.join('+' + x for x in lines))
    _write(folder, 'diff.patch', patch + '\n')
    tab, a, r, n = _files_md(cfg, repo, [ref])
    if new:
        tab += '\nNew (untracked): ' + ', '.join(new) + '\n'
    _write(folder, 'files.md', tab)
    commits = core.git_ok(repo, 'log', '--format=- %h %s', '%s..HEAD' % ref)
    _write(folder, 'meta.md', '# Local diff %s against %s\n\n- merge-base: %s\n- %d file(s), +%d/-%d\n\n## Commits\n%s\n'
           % (br, base, ref[:10], n + len(new), a, r, '\n'.join(commits) or '(uncommitted changes only)'))
    return folder, n + len(new), a, r


# ------------------------------------------------------------------------------------------ PRs
def _platform(cfg, forced):
    if forced:
        return forced
    p = core.remote(cfg['repo']).get('platform')
    if p not in ('github', 'azure', 'gitlab'):
        sys.exit('could not tell the platform from origin (%s): use --platform github|azure|gitlab' % p)
    return p


def _fetch_ref(repo, source_ref, local_ref):
    code, lines = core.git(repo, 'fetch', '--quiet', 'origin', '+%s:%s' % (source_ref, local_ref), timeout=300)
    if code != 0:
        sys.exit('git fetch failed (%s): %s' % (source_ref, ' '.join(lines[-2:])))


def pr_github(cfg, n):
    r = core.remote(cfg['repo'])
    rp = '%s/%s' % (r['owner'], r['repo'])
    code, lines = core.run(['gh', 'pr', 'view', str(n), '--repo', rp, '--json',
                            'number,title,body,author,baseRefName,headRefName,url,state,isDraft,reviewDecision'], timeout=120)
    if code != 0:
        sys.exit('gh pr view failed: %s — run "gh auth login"' % ' '.join(lines[-2:]))
    m = json.loads('\n'.join(lines))
    _fetch_ref(cfg['repo'], 'pull/%s/head' % n, 'refs/codestudio/pr-%s' % n)
    _fetch_ref(cfg['repo'], m['baseRefName'], 'refs/codestudio/base-%s' % n)
    return {'title': m['title'], 'body': m.get('body') or '', 'author': (m.get('author') or {}).get('login'),
            'base': m['baseRefName'], 'head': m['headRefName'], 'link': m['url'], 'state': m['state'] + (' (draft)' if m.get('isDraft') else '')}


def _azure_base(cfg):
    r = core.remote(cfg['repo'])
    c = core.studio_cfg().get('azure') or {}
    org, proj, repo = c.get('org') or r.get('org'), c.get('project') or r.get('project'), c.get('repo') or r.get('repo')
    if not (org and proj and repo):
        sys.exit('could not identify the Azure DevOps org/project/repo: configure config.json -> "azure"')
    tok = http.token('AZURE_DEVOPS_PAT', 'Azure DevOps')
    return ('https://dev.azure.com/%s/%s/_apis/git/repositories/%s' % tuple(urllib.parse.quote(x) for x in (org, proj, repo)),
            {'Authorization': http.basic('', tok)}, 'https://dev.azure.com/%s/%s/_git/%s' % (org, proj, repo))


def pr_azure(cfg, n):
    base, h, web = _azure_base(cfg)
    m = http.request('%s/pullrequests/%s?api-version=7.0' % (base, n), headers=h)
    src = m['sourceRefName']
    tgt = m['targetRefName']
    _fetch_ref(cfg['repo'], src, 'refs/codestudio/pr-%s' % n)
    _fetch_ref(cfg['repo'], tgt, 'refs/codestudio/base-%s' % n)
    items = http.request('%s/pullrequests/%s/workitems?api-version=7.0' % (base, n), headers=h).get('value', [])
    body = (m.get('description') or '') + ('\n\nWork items: ' + ', '.join('AB-%s' % w['id'] for w in items) if items else '')
    return {'title': m['title'], 'body': body, 'author': (m.get('createdBy') or {}).get('displayName'),
            'base': tgt.replace('refs/heads/', ''), 'head': src.replace('refs/heads/', ''),
            'link': '%s/pullrequest/%s' % (web, n), 'state': m.get('status', '') + (' (draft)' if m.get('isDraft') else '')}


def _gitlab_base(cfg):
    r = core.remote(cfg['repo'])
    c = core.studio_cfg().get('gitlab') or {}
    url = (c.get('url') or 'https://%s' % r.get('host', 'gitlab.com')).rstrip('/')
    tok = http.token('GITLAB_TOKEN', 'GitLab')
    return '%s/api/v4/projects/%s' % (url, urllib.parse.quote(r.get('repo', ''), safe='')), {'PRIVATE-TOKEN': tok}


def pr_gitlab(cfg, n):
    base, h = _gitlab_base(cfg)
    m = http.request('%s/merge_requests/%s' % (base, n), headers=h)
    _fetch_ref(cfg['repo'], 'refs/merge-requests/%s/head' % n, 'refs/codestudio/pr-%s' % n)
    _fetch_ref(cfg['repo'], m['target_branch'], 'refs/codestudio/base-%s' % n)
    return {'title': m['title'], 'body': m.get('description') or '', 'author': (m.get('author') or {}).get('username'),
            'base': m['target_branch'], 'head': m['source_branch'], 'link': m.get('web_url'),
            'state': m.get('state', '') + (' (draft)' if m.get('draft') else '')}


def pr(cfg, n, platform=None, worktree=False):
    repo = core.require_repo(cfg)
    plat = _platform(cfg, platform)
    meta = {'github': pr_github, 'azure': pr_azure, 'gitlab': pr_gitlab}[plat](cfg, n)
    head, bas = 'refs/codestudio/pr-%s' % n, 'refs/codestudio/base-%s' % n
    mb = core.git_ok(repo, 'merge-base', bas, head)
    ref = mb[0] if mb else bas
    folder = _folder(cfg, 'pr_%s' % n)
    _write(folder, 'diff.patch', '\n'.join(core.git(repo, 'diff', '--no-color', '-M', ref, head)[1]) + '\n')
    tab, a, r, nf = _files_md(cfg, repo, [ref, head])
    _write(folder, 'files.md', tab)
    commits = core.git_ok(repo, 'log', '--format=- %h %s', '%s..%s' % (ref, head))
    _write(folder, 'meta.md', '# PR %s — %s\n\n- platform: %s\n- author: %s\n- %s → %s\n- state: %s\n- link: %s\n'
           '- %d file(s), +%d/-%d\n\n## Description\n\n%s\n\n## Commits\n%s\n'
           % (n, meta['title'], plat, meta['author'], meta['head'], meta['base'], meta['state'], meta['link'],
              nf, a, r, meta['body'] or '(no description)', '\n'.join(commits)))
    wt = None
    if worktree:
        wt = core.p(cfg['dir'], 'output', 'worktrees', 'pr-%s' % n)
        if os.path.isdir(wt):
            core.git(repo, 'worktree', 'remove', '--force', wt)
        code, lines = core.git(repo, 'worktree', 'add', '--detach', wt, head, timeout=300)
        if code != 0:
            sys.exit('git worktree failed: %s' % ' '.join(lines[-2:]))
        core.write_json(core.p(wt, '..', 'pr-%s.json' % n), {'base': ref})
    return folder, meta, nf, a, r, wt


def comment(cfg, n, path, platform=None):
    text = core.read_text(path)
    if not text.strip():
        sys.exit('empty file: %s' % path)
    plat = _platform(cfg, platform)
    if plat == 'github':
        r = core.remote(cfg['repo'])
        code, lines = core.run(['gh', 'pr', 'review', str(n), '--repo', '%s/%s' % (r['owner'], r['repo']),
                                '--comment', '--body-file', path], timeout=120)
        if code != 0:
            sys.exit('gh pr review failed: %s' % ' '.join(lines[-2:]))
    elif plat == 'azure':
        base, h, _ = _azure_base(cfg)
        http.request('%s/pullrequests/%s/threads?api-version=7.0' % (base, n), 'POST', h,
                     {'comments': [{'parentCommentId': 0, 'content': text, 'commentType': 1}], 'status': 1})
    else:
        base, h = _gitlab_base(cfg)
        http.request('%s/merge_requests/%s/notes' % (base, n), 'POST', h, {'body': text})
    return plat


def main(argv=None, mode='pr'):
    ap = argparse.ArgumentParser(prog='studio.py ' + mode)
    ap.add_argument('project')
    if mode == 'diff':
        ap.add_argument('--base')
        ap.add_argument('--label')
    else:
        ap.add_argument('number')
        ap.add_argument('--platform', choices=['github', 'azure', 'gitlab'])
    if mode == 'pr':
        ap.add_argument('--worktree', action='store_true')
    if mode == 'comment':
        ap.add_argument('file')
    a = ap.parse_args(argv)
    cfg = core.load(a.project)
    core.require_repo(cfg)

    def rel(x):
        return os.path.relpath(x, core.ROOT).replace('\\', '/')

    if mode == 'diff':
        folder, n, ad, rm = local_diff(cfg, a.base, a.label)
        print('%s: %d file(s), +%d/-%d (meta.md, files.md, diff.patch)' % (rel(folder), n, ad, rm))
    elif mode == 'pr':
        folder, meta, n, ad, rm, wt = pr(cfg, a.number, a.platform, a.worktree)
        print('PR %s "%s" (%s → %s): %d file(s), +%d/-%d in %s' % (a.number, meta['title'][:60], meta['head'], meta['base'], n, ad, rm, rel(folder)))
        if wt:
            print('worktree: %s  (python studio.py qa %s --worktree pr-%s --stage all)' % (rel(wt), a.project, a.number))
    else:
        plat = comment(cfg, a.number, a.file, a.platform)
        print('comment posted on PR %s (%s)' % (a.number, plat))
    return 0
