"""Automatic stack detection: finds the repo MODULES (root and subfolders up to 3 levels) and the lint, test,
build and format commands of each one. project.json -> "modules" overrides or adds:

  "modules": [{"path": "api", "stack": "dotnet", "commands": {"test": "dotnet test Api.Tests"}}]
  "extra_commands": {"lint": "..."}     (a null value turns a command off)

Each command runs with cwd = module folder. "{files}" in a *_files command receives the list of files.
"""
import json
import os
import platform

import core

WIN = platform.system() == 'Windows'


def _has(d, *names):
    return any(os.path.exists(os.path.join(d, n)) for n in names)


def _glob1(d, suffix):
    try:
        return [n for n in os.listdir(d) if n.endswith(suffix)]
    except OSError:
        return []


def _node(d):
    pkg = core.read_json(os.path.join(d, 'package.json'))
    scripts = pkg.get('scripts') or {}
    deps = dict(pkg.get('dependencies') or {}, **(pkg.get('devDependencies') or {}))
    pm = 'pnpm' if _has(d, 'pnpm-lock.yaml') else 'yarn' if _has(d, 'yarn.lock') else 'bun' if _has(d, 'bun.lockb', 'bun.lock') else 'npm'
    run = (pm + ' run ') if pm in ('npm', 'pnpm') else (pm + ' ')
    fw = [n for n, k in (('angular', '@angular/core'), ('react', 'react'), ('next', 'next'), ('vue', 'vue'),
                         ('nestjs', '@nestjs/core'), ('express', 'express'), ('svelte', 'svelte')) if k in deps]
    c = {}
    if 'lint' in scripts:
        c['lint'] = run + 'lint'
    t = scripts.get('test', '')
    if t and 'no test specified' not in t:
        c['test'] = (pm + ' test') + (' -- --watch=false' if 'ng test' in t else '')
    if 'build' in scripts:
        c['build'] = run + 'build'
    if 'typecheck' in scripts:
        c['typecheck'] = run + 'typecheck'
    elif _has(d, 'tsconfig.json') and 'typescript' in deps:
        c['typecheck'] = 'npx tsc --noEmit -p tsconfig.json'
    if 'eslint' in deps or _glob1(d, '.eslintrc.json') or _has(d, 'eslint.config.js', 'eslint.config.mjs', '.eslintrc', '.eslintrc.js', '.eslintrc.cjs'):
        c['lint_files'] = 'npx eslint {files}'
    if 'prettier' in deps:
        c['format'] = 'npx prettier --check .'
    ext = ['.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.vue', '.svelte']
    return {'stack': 'node', 'package_manager': pm, 'frameworks': fw, 'commands': c, 'extensions': ext,
            'install': pm + ' install'}


def _python(d):
    text = core.read_text(os.path.join(d, 'pyproject.toml')) + core.read_text(os.path.join(d, 'requirements.txt')) \
        + core.read_text(os.path.join(d, 'requirements-dev.txt')) + core.read_text(os.path.join(d, 'setup.cfg'))
    t = text.lower()
    fw = [n for n in ('django', 'fastapi', 'flask') if n in t]
    c = {}
    if 'ruff' in t or _has(d, 'ruff.toml', '.ruff.toml'):
        c['lint'] = 'ruff check .'
        c['lint_files'] = 'ruff check {files}'
        c['format'] = 'ruff format --check .'
    elif 'flake8' in t or _has(d, '.flake8'):
        c['lint'] = 'flake8'
        c['lint_files'] = 'flake8 {files}'
    if 'pytest' in t or _has(d, 'pytest.ini', 'conftest.py'):
        c['test'] = 'python -m pytest -q'
    elif 'django' in fw and _has(d, 'manage.py'):
        c['test'] = 'python manage.py test'
    elif _has(d, 'tests', 'test'):
        c['test'] = 'python -m unittest discover -q'
    if 'mypy' in t:
        c['typecheck'] = 'mypy .'
    return {'stack': 'python', 'frameworks': fw, 'commands': c, 'extensions': ['.py'],
            'install': 'python -m pip install -r requirements.txt' if _has(d, 'requirements.txt') else 'python -m pip install -e .'}


def _dotnet(d):
    target = (_glob1(d, '.sln') + _glob1(d, '.slnx'))[:1] or _glob1(d, '.csproj')[:1]
    a = (' ' + target[0]) if target else ''
    text = ''.join(core.read_text(os.path.join(d, n), 20000) for n in _glob1(d, '.csproj'))
    fw = [n for n, k in (('aspnetcore', 'Microsoft.NET.Sdk.Web'), ('blazor', 'Blazor'), ('efcore', 'EntityFrameworkCore')) if k in text]
    return {'stack': 'dotnet', 'frameworks': fw, 'extensions': ['.cs', '.razor', '.cshtml'], 'install': 'dotnet restore' + a,
            'commands': {'build': 'dotnet build%s --nologo -v q' % a, 'test': 'dotnet test%s --nologo -v q' % a,
                         'lint': 'dotnet format%s --verify-no-changes -v q' % a,
                         'lint_files': 'dotnet format%s --verify-no-changes -v q --include {files}' % a}}


def _maven(d):
    mvn = ('mvnw.cmd' if WIN else './mvnw') if _has(d, 'mvnw', 'mvnw.cmd') else 'mvn'
    text = core.read_text(os.path.join(d, 'pom.xml'), 50000)
    fw = ['spring'] if 'spring-boot' in text else []
    c = {'build': mvn + ' -q -B -DskipTests package', 'test': mvn + ' -q -B test'}
    if 'checkstyle' in text:
        c['lint'] = mvn + ' -q -B checkstyle:check'
    return {'stack': 'java-maven', 'frameworks': fw, 'commands': c, 'extensions': ['.java', '.kt'], 'install': mvn + ' -q -B dependency:resolve'}


def _gradle(d):
    g = ('gradlew.bat' if WIN else './gradlew') if _has(d, 'gradlew', 'gradlew.bat') else 'gradle'
    text = core.read_text(os.path.join(d, 'build.gradle'), 50000) + core.read_text(os.path.join(d, 'build.gradle.kts'), 50000)
    fw = ['spring'] if 'springframework.boot' in text else []
    fw += ['android'] if 'com.android' in text else []
    return {'stack': 'java-gradle', 'frameworks': fw, 'extensions': ['.java', '.kt'], 'install': g + ' dependencies -q',
            'commands': {'build': g + ' -q assemble', 'test': g + ' -q test', 'lint': g + ' -q check -x test'}}


def _php(d):
    comp = core.read_json(os.path.join(d, 'composer.json'))
    req = dict(comp.get('require') or {}, **(comp.get('require-dev') or {}))
    fw = [n for n, k in (('laravel', 'laravel/framework'), ('symfony', 'symfony/framework-bundle')) if k in req]
    c = {}
    if 'phpunit/phpunit' in req:
        c['test'] = 'vendor/bin/phpunit'
    elif 'pestphp/pest' in req:
        c['test'] = 'vendor/bin/pest'
    if 'phpstan/phpstan' in req or _has(d, 'phpstan.neon', 'phpstan.neon.dist'):
        c['lint'] = 'vendor/bin/phpstan analyse --no-progress'
    c['lint_files'] = 'php -l {files}'
    return {'stack': 'php', 'frameworks': fw, 'commands': c, 'extensions': ['.php'], 'install': 'composer install'}


def _go(d):
    return {'stack': 'go', 'frameworks': [], 'extensions': ['.go'], 'install': 'go mod download',
            'commands': {'lint': 'go vet ./...', 'test': 'go test ./...', 'build': 'go build ./...', 'format': 'gofmt -l .'}}


def _rust(d):
    return {'stack': 'rust', 'frameworks': [], 'extensions': ['.rs'], 'install': 'cargo fetch',
            'commands': {'lint': 'cargo clippy -q -- -D warnings', 'test': 'cargo test -q', 'build': 'cargo build -q',
                         'format': 'cargo fmt --check'}}


DETECTORS = [
    (('package.json',), _node),
    (('pyproject.toml', 'requirements.txt', 'setup.py', 'manage.py'), _python),
    (('*.sln', '*.slnx', '*.csproj'), _dotnet),
    (('pom.xml',), _maven),
    (('build.gradle', 'build.gradle.kts'), _gradle),
    (('composer.json',), _php),
    (('go.mod',), _go),
    (('Cargo.toml',), _rust),
]


def _has_marker(d, markers):
    for m in markers:
        if m.startswith('*'):
            if _glob1(d, m[1:]):
                return True
        elif os.path.exists(os.path.join(d, m)):
            return True
    return False


def detect(repo, depth=3):
    """-> list of modules {path (relative, '.' = root), stack, frameworks, commands, extensions, install}."""
    mods = []
    root = os.path.abspath(repo)
    for d, subdirs, _ in os.walk(root):
        rel = os.path.relpath(d, root).replace('\\', '/')
        level = 0 if rel == '.' else rel.count('/') + 1
        subdirs[:] = sorted(s for s in subdirs if s not in core.IGNORED_DIRS and not s.startswith('.')) if level < depth else []
        for markers, fn in DETECTORS:
            if _has_marker(d, markers):
                m = fn(d)
                # a .csproj inside a folder with a .sln above it is already covered by the solution
                if m['stack'] == 'dotnet' and not (_glob1(d, '.sln') or _glob1(d, '.slnx')) and \
                        any(x['stack'] == 'dotnet' and (x['path'] == '.' or rel.startswith(x['path'] + '/')) for x in mods):
                    continue
                m['path'] = rel
                mods.append(m)
    return mods


def modules(cfg):
    """Detected modules + project.json overrides."""
    repo = core.require_repo(cfg)
    mods = detect(repo) if cfg.get('detect', True) else []
    for o in cfg.get('modules') or []:
        target = next((m for m in mods if m['path'] == o.get('path', '.') and (not o.get('stack') or m['stack'] == o['stack'])), None)
        if target is None:
            target = {'path': o.get('path', '.'), 'stack': o.get('stack', 'custom'), 'frameworks': [], 'commands': {},
                      'extensions': o.get('extensions', []), 'install': ''}
            mods.append(target)
        for k, v in (o.get('commands') or {}).items():
            if v is None:
                target['commands'].pop(k, None)
            else:
                target['commands'][k] = v
    extra = cfg.get('extra_commands') or {}
    if extra:
        mods.append({'path': '.', 'stack': 'extra', 'frameworks': [], 'extensions': [], 'install': '',
                     'commands': {k: v for k, v in extra.items() if v}})
    return mods


def module_of_file(mods, rel):
    """Most specific module (longest path) that contains the file and handles its extension."""
    ext = os.path.splitext(rel)[1].lower()
    cands = [m for m in mods if (m['path'] == '.' or rel.startswith(m['path'] + '/')) and ext in m.get('extensions', [])]
    return max(cands, key=lambda m: len(m['path'])) if cands else None


def summary(mods):
    lines = []
    for m in mods:
        fw = ('/' + ','.join(m['frameworks'])) if m.get('frameworks') else ''
        cmds = ' · '.join('%s: %s' % (k, v) for k, v in m['commands'].items() if not k.endswith('_files'))
        lines.append('[%s] %s%s — %s' % (m['path'], m['stack'], fw, cmds or '(no commands detected)'))
    return lines or ['(no stack detected — declare "modules" in project.json)']


if __name__ == '__main__':
    import sys
    print(json.dumps(detect(sys.argv[1] if len(sys.argv) > 1 else '.'), ensure_ascii=False, indent=1))
