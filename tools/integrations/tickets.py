"""Imports external requirements into projects/<p>/input/tickets/<id>.md (the requirements-analyst reads them there).

  python studio.py import <p> jira   PROJ-123 [PROJ-124 ...]     config.json "jira": {"url", "email"}; env JIRA_TOKEN
  python studio.py import <p> jira   --jql "project = PROJ AND sprint in openSprints()" [--max 50]
  python studio.py import <p> azure  4521 [4522 ...]             config.json "azure": {"org", "project"}; env AZURE_DEVOPS_PAT
  python studio.py import <p> azure  --wiql "SELECT [System.Id] FROM WorkItems WHERE ..."
  python studio.py import <p> github 12 [13 ...] [--repo owner/repo]   uses gh (gh auth login)
  python studio.py import <p> github --label requirement [--state open]
  python studio.py import <p> gitlab 7 [8 ...] [--repo group/project]  config.json "gitlab": {"url"}; env GITLAB_TOKEN
  python studio.py import <p> file   path.pdf|docx|md|txt|png ...   (documents.py)

Without --repo, GitHub/GitLab use the origin of the project's repo. Each ticket becomes a .md with title, type, state,
description, acceptance criteria (when the system has the field), comments and link — without interpreting anything.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

import core
from integrations import http


def _save(cfg, ident, title, fields, body, criteria='', comments=None, link=''):
    folder = core.p(cfg['dir'], 'input', 'tickets')
    os.makedirs(folder, exist_ok=True)
    name = re.sub(r'[^\w.-]+', '_', str(ident))
    lines = ['# %s — %s' % (ident, title), '']
    lines += ['- **%s:** %s' % (k, v) for k, v in fields.items() if v]
    if link:
        lines.append('- **link:** %s' % link)
    lines += ['', '## Description', '', body or '(empty)']
    if criteria:
        lines += ['', '## Acceptance criteria (from the source system)', '', criteria]
    if comments:
        lines += ['', '## Comments']
        for author, date, txt in comments[-15:]:
            lines += ['', '**%s** (%s):' % (author, (date or '')[:10]), '', txt.strip()]
    path = core.p(folder, name + '.md')
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    return path


# ------------------------------------------------------------------------------------------ Jira
def _jira_cfg():
    c = core.studio_cfg().get('jira') or {}
    if not c.get('url') or not c.get('email'):
        sys.exit('configure config.json -> "jira": {"url": "https://yourcompany.atlassian.net", "email": "you@company.com"}')
    tok = http.token('JIRA_TOKEN', 'Jira')
    return c['url'].rstrip('/'), {'Authorization': http.basic(c['email'], tok)}, c


def jira(cfg, keys, jql=None, maximum=50):
    url, h, c = _jira_cfg()
    if jql:
        r = http.request('%s/rest/api/2/search?%s' % (url, urllib.parse.urlencode({'jql': jql, 'maxResults': maximum, 'fields': 'key'})), headers=h)
        keys = [i['key'] for i in r.get('issues', [])]
    ac_field = c.get('criteria_field')                     # e.g. "customfield_10050"
    out = []
    for k in keys:
        i = http.request('%s/rest/api/2/issue/%s?expand=renderedFields' % (url, k), headers=h)
        f = i.get('fields', {})
        rf = i.get('renderedFields', {}) or {}
        desc = http.html_to_text(rf.get('description')) or http.jira_wiki_to_md(f.get('description'))
        ac = ''
        if ac_field:
            ac = http.html_to_text(rf.get(ac_field)) or http.jira_wiki_to_md(f.get(ac_field) or '')
        coms = [((x.get('author') or {}).get('displayName', '?'), x.get('created'), http.jira_wiki_to_md(x.get('body')))
                for x in (f.get('comment') or {}).get('comments', [])]
        out.append(_save(cfg, k, f.get('summary', ''), {
            'type': (f.get('issuetype') or {}).get('name'), 'state': (f.get('status') or {}).get('name'),
            'priority': (f.get('priority') or {}).get('name'), 'labels': ', '.join(f.get('labels') or []),
            'epic/parent': (f.get('parent') or {}).get('key'), 'source': 'Jira'},
            desc, ac, coms, '%s/browse/%s' % (url, k)))
    return out


# ------------------------------------------------------------------------------------------ Azure DevOps
def _azure_cfg(cfg):
    c = core.studio_cfg().get('azure') or {}
    rem = core.remote(cfg['repo']) if cfg.get('repo') else {}
    org = c.get('org') or rem.get('org')
    proj = c.get('project') or rem.get('project')
    if not org or not proj:
        sys.exit('configure config.json -> "azure": {"org": "myorg", "project": "MyProject"}')
    tok = http.token('AZURE_DEVOPS_PAT', 'Azure DevOps')
    return 'https://dev.azure.com/%s/%s' % (urllib.parse.quote(org), urllib.parse.quote(proj)), {'Authorization': http.basic('', tok)}


def azure(cfg, ids, wiql=None):
    base, h = _azure_cfg(cfg)
    if wiql:
        r = http.request('%s/_apis/wit/wiql?api-version=7.0' % base, 'POST', h, {'query': wiql})
        ids = [str(w['id']) for w in r.get('workItems', [])][:200]
    out = []
    for i in ids:
        w = http.request('%s/_apis/wit/workitems/%s?$expand=relations&api-version=7.0' % (base, i), headers=h)
        f = w.get('fields', {})
        coms = http.request('%s/_apis/wit/workItems/%s/comments?api-version=7.0-preview.3' % (base, i), headers=h).get('comments', [])
        coms = [((x.get('createdBy') or {}).get('displayName', '?'), x.get('createdDate'), http.html_to_text(x.get('text'))) for x in coms]
        parent = next((r['url'].rsplit('/', 1)[-1] for r in w.get('relations') or [] if r.get('rel') == 'System.LinkTypes.Hierarchy-Reverse'), None)
        out.append(_save(cfg, 'AB-%s' % i, f.get('System.Title', ''), {
            'type': f.get('System.WorkItemType'), 'state': f.get('System.State'),
            'priority': f.get('Microsoft.VSTS.Common.Priority'), 'area': f.get('System.AreaPath'),
            'iteration': f.get('System.IterationPath'), 'tags': f.get('System.Tags'), 'parent': parent and 'AB-%s' % parent,
            'source': 'Azure DevOps'},
            http.html_to_text(f.get('System.Description') or f.get('Microsoft.VSTS.TCM.ReproSteps')),
            http.html_to_text(f.get('Microsoft.VSTS.Common.AcceptanceCriteria')), coms,
            '%s/_workitems/edit/%s' % (base, i)))
    return out


# ------------------------------------------------------------------------------------------ GitHub
def _gh_repo(cfg, repo):
    if repo:
        return repo
    r = core.remote(cfg['repo'])
    if r.get('platform') != 'github':
        sys.exit('origin is not GitHub: give --repo owner/repo')
    return '%s/%s' % (r['owner'], r['repo'])


def _gh(args):
    code, lines = core.run(['gh'] + args, timeout=120)
    if code != 0:
        sys.exit('gh failed (%s): %s — run "gh auth login"' % (' '.join(args[:3]), ' '.join(lines[-3:])))
    return '\n'.join(lines)


def github(cfg, numbers, repo=None, label=None, state='open', maximum=50):
    rp = _gh_repo(cfg, repo)
    if label:
        lst = json.loads(_gh(['issue', 'list', '--repo', rp, '--label', label, '--state', state, '--limit', str(maximum), '--json', 'number']))
        numbers = [str(x['number']) for x in lst]
    out = []
    for n in numbers:
        i = json.loads(_gh(['issue', 'view', str(n), '--repo', rp, '--json', 'number,title,body,labels,state,comments,url,milestone,assignees']))
        coms = [((c.get('author') or {}).get('login', '?'), c.get('createdAt'), c.get('body', '')) for c in i.get('comments', [])]
        out.append(_save(cfg, 'GH-%s' % i['number'], i['title'], {
            'state': i.get('state'), 'labels': ', '.join(lb['name'] for lb in i.get('labels', [])),
            'milestone': (i.get('milestone') or {}).get('title'), 'assignees': ', '.join(a['login'] for a in i.get('assignees', [])),
            'source': 'GitHub %s' % rp}, i.get('body', ''), '', coms, i.get('url')))
    return out


# ------------------------------------------------------------------------------------------ GitLab
def _gitlab_cfg(cfg, repo):
    c = core.studio_cfg().get('gitlab') or {}
    rem = core.remote(cfg['repo']) if cfg.get('repo') else {}
    url = (c.get('url') or ('https://' + rem['host'] if rem.get('platform') == 'gitlab' else 'https://gitlab.com')).rstrip('/')
    path = repo or (rem.get('repo') if rem.get('platform') == 'gitlab' else None)
    if not path:
        sys.exit('give --repo group/project (origin is not GitLab)')
    tok = http.token('GITLAB_TOKEN', 'GitLab')
    return '%s/api/v4/projects/%s' % (url, urllib.parse.quote(path, safe='')), {'PRIVATE-TOKEN': tok}


def gitlab(cfg, iids, repo=None):
    base, h = _gitlab_cfg(cfg, repo)
    out = []
    for n in iids:
        i = http.request('%s/issues/%s' % (base, n), headers=h)
        notes = http.request('%s/issues/%s/notes?sort=asc&per_page=50' % (base, n), headers=h)
        coms = [((x.get('author') or {}).get('username', '?'), x.get('created_at'), x.get('body', '')) for x in notes if not x.get('system')]
        out.append(_save(cfg, 'GL-%s' % n, i.get('title', ''), {
            'state': i.get('state'), 'labels': ', '.join(i.get('labels') or []),
            'milestone': (i.get('milestone') or {}).get('title'), 'source': 'GitLab'},
            i.get('description', ''), '', coms, i.get('web_url')))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='studio.py import', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('project')
    ap.add_argument('source', choices=['jira', 'azure', 'github', 'gitlab', 'file'])
    ap.add_argument('ids', nargs='*')
    ap.add_argument('--jql')
    ap.add_argument('--wiql')
    ap.add_argument('--repo')
    ap.add_argument('--label')
    ap.add_argument('--state', default='open')
    ap.add_argument('--max', type=int, default=50)
    a = ap.parse_args(argv)
    cfg = core.load(a.project)
    if not a.ids and not (a.jql or a.wiql or a.label):
        ap.error('give ids or a filter (--jql, --wiql, --label)')
    if a.source == 'jira':
        out = jira(cfg, a.ids, a.jql, a.max)
    elif a.source == 'azure':
        out = azure(cfg, a.ids, a.wiql)
    elif a.source == 'github':
        out = github(cfg, a.ids, a.repo, a.label, a.state, a.max)
    elif a.source == 'gitlab':
        out = gitlab(cfg, a.ids, a.repo)
    else:
        from integrations import documents
        out = documents.import_files(cfg, a.ids)
    for c in out:
        print(os.path.relpath(c, core.ROOT).replace('\\', '/'))
    print('%d item(s) imported — next: /requirements %s' % (len(out), a.project))
    return 0


if __name__ == '__main__':
    sys.exit(main())
