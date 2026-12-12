"""Minimal HTTP (urllib, no dependencies) for Jira, Azure DevOps and GitLab. Tokens only via environment variables."""
import base64
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request


def token(env_name, platform):
    t = os.environ.get(env_name)
    if not t:
        sys.exit('set the environment variable %s with the %s token (never in config.json nor in the repo)' % (env_name, platform))
    return t


def basic(user, password):
    return 'Basic ' + base64.b64encode(('%s:%s' % (user, password)).encode()).decode()


def request(url, method='GET', headers=None, body=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    h = {'Accept': 'application/json', 'User-Agent': 'code-studio'}
    if data is not None:
        h['Content-Type'] = 'application/json'
    h.update(headers or {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            txt = r.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        err_body = e.read().decode('utf-8', 'replace')[:300]
        sys.exit('HTTP %d on %s %s: %s' % (e.code, method, url, err_body))
    except urllib.error.URLError as e:
        sys.exit('cannot reach %s: %s' % (url, e.reason))
    return txt if raw else (json.loads(txt) if txt.strip() else {})


def html_to_text(h):
    """HTML (Azure DevOps, rendered Jira) -> plain text/markdown."""
    if not h:
        return ''
    t = re.sub(r'(?i)<br\s*/?>', '\n', h)
    t = re.sub(r'(?i)</(p|div|h\d|tr)>', '\n', t)
    t = re.sub(r'(?i)<li[^>]*>', '\n- ', t)
    t = re.sub(r'(?i)<h(\d)[^>]*>', lambda m: '\n' + '#' * min(6, int(m.group(1)) + 2) + ' ', t)
    t = re.sub(r'(?i)<(b|strong)>(.*?)</\1>', r'**\2**', t)
    t = re.sub(r'<[^>]+>', '', t)
    t = html.unescape(t)
    return re.sub(r'\n{3,}', '\n\n', t).strip()


def jira_wiki_to_md(t):
    """Jira wiki markup (API v2) -> approximate markdown."""
    if not t:
        return ''
    t = re.sub(r'^h(\d)\.\s*', lambda m: '#' * min(6, int(m.group(1)) + 2) + ' ', t, flags=re.M)
    t = re.sub(r'^\*\s', '- ', t, flags=re.M)
    t = re.sub(r'^#\s', '1. ', t, flags=re.M)
    t = re.sub(r'\{code(:[^}]*)?\}', '```', t)
    t = re.sub(r'\{noformat\}', '```', t)
    return t.strip()
