"""Tests of the code-studio tools (no network): python -m unittest discover -s tools/tests -v

Creates temporary git repos, a temporary project in projects/_test_<pid> and a local (bare) origin to simulate PRs.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.abspath(os.path.join(HERE, '..'))
ROOT = os.path.abspath(os.path.join(TOOLS, '..'))
sys.path.insert(0, TOOLS)
os.environ['CODESTUDIO_LEARNINGS'] = tempfile.mkdtemp(prefix='cs_learn_')

import core  # noqa: E402
import privacy  # noqa: E402
import requirements  # noqa: E402
import stack  # noqa: E402
from qa import run, static_checks  # noqa: E402


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


def write(base, rel, text):
    c = os.path.join(base, rel)
    os.makedirs(os.path.dirname(c), exist_ok=True)
    with open(c, 'w', encoding='utf-8') as f:
        f.write(text)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='cs_repo_')
        self.repo = os.path.join(self.tmp, 'repo')
        os.makedirs(self.repo)
        sh(self.repo, 'git', 'init', '-q', '-b', 'main')
        sh(self.repo, 'git', 'config', 'user.email', 't@t')
        sh(self.repo, 'git', 'config', 'user.name', 't')
        write(self.repo, 'api/pyproject.toml', '[project]\nname="api"\n[tool.ruff]\n[tool.pytest.ini_options]\n')
        write(self.repo, 'api/app/calc.py', 'def add(a, b):\n    return a + b\n')
        write(self.repo, 'api/tests/test_calc.py', 'def test_add():  # FR-001\n    assert 1 + 2 == 3\n')
        write(self.repo, 'web/package.json', json.dumps({'scripts': {'lint': 'eslint .', 'test': 'jest', 'build': 'vite build'},
                                                         'devDependencies': {'eslint': '9', 'typescript': '5', 'react': '18'}}))
        write(self.repo, 'web/tsconfig.json', '{}')
        write(self.repo, 'web/pnpm-lock.yaml', '')
        write(self.repo, 'svc/Svc.sln', '')
        write(self.repo, 'svc/Api/Api.csproj', '<Project Sdk="Microsoft.NET.Sdk.Web"></Project>')
        sh(self.repo, 'git', 'add', '-A')
        sh(self.repo, 'git', 'commit', '-qm', 'init')
        self.name = '_test_%d' % os.getpid()
        self.dir = os.path.join(core.PROJECTS, self.name)
        shutil.copytree(os.path.join(core.PROJECTS, '_template'), self.dir)
        core.write_json(os.path.join(self.dir, 'project.json'), {'repo': self.repo})
        self.cfg = core.load(self.name)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)
        shutil.rmtree(self.tmp, ignore_errors=True)


class TestStack(Base):
    def test_detects_modules(self):
        mods = {m['path']: m for m in stack.modules(self.cfg)}
        self.assertEqual(mods['api']['stack'], 'python')
        self.assertIn('ruff check', mods['api']['commands']['lint'])
        self.assertEqual(mods['web']['package_manager'], 'pnpm')
        self.assertEqual(mods['web']['commands']['lint'], 'pnpm run lint')
        self.assertIn('react', mods['web']['frameworks'])
        self.assertIn('svc', mods)
        self.assertNotIn('svc/Api', mods, 'a .csproj under the .sln does not become a separate module')
        self.assertIn('Svc.sln', mods['svc']['commands']['test'])

    def test_override(self):
        self.cfg['modules'] = [{'path': 'api', 'stack': 'python', 'commands': {'test': 'pytest -x', 'lint': None}}]
        api = next(m for m in stack.modules(self.cfg) if m['path'] == 'api')
        self.assertEqual(api['commands']['test'], 'pytest -x')
        self.assertNotIn('lint', api['commands'])

    def test_module_of_file(self):
        mods = stack.modules(self.cfg)
        self.assertEqual(stack.module_of_file(mods, 'api/app/calc.py')['path'], 'api')
        self.assertIsNone(stack.module_of_file(mods, 'README.md'))


class TestStaticChecks(Base):
    def test_new_lines(self):
        sh(self.repo, 'git', 'checkout', '-qb', 'feat')
        write(self.repo, 'api/app/calc.py', 'def add(a, b):\n    print(a)\n    return a + b  # TODO\n'
              'TOKEN = "ghp_abcdefghijklmnopqrstuvwxyz0123456789AB"\npassword = "changeme123"\n')  # privacy:ok fake token for E01
        write(self.repo, '.env', 'X=1\n')
        write(self.repo, 'api/app/__pycache__/x.pyc', 'junk')
        files = core.changed_files(self.repo, 'main')
        self.assertNotIn('api/app/__pycache__/x.pyc', files)
        codes = sorted(f['code'] for f in static_checks.check_files(self.cfg, files, 'main'))
        self.assertEqual(codes, ['E01', 'E03', 'E05', 'E06', 'T02'])            # "changeme" is a placeholder

    def test_old_code_makes_no_noise(self):
        write(self.repo, 'api/app/old.py', 'print("cli")\n')
        sh(self.repo, 'git', 'add', '-A')
        sh(self.repo, 'git', 'commit', '-qm', 'x')
        write(self.repo, 'api/app/old.py', 'print("cli")\nx = 1\n')
        res = static_checks.check_files(self.cfg, ['api/app/old.py'], 'HEAD', diff_level=False)
        self.assertEqual(res, [])

    def test_ignore_in_qa_json(self):
        write(self.repo, 'api/app/n.py', 'print(1)\n')
        core.write_json(os.path.join(self.dir, 'qa.json'), {'ignore': [{'code': 'E03', 'where': 'api/app/n.py', 'reason': 'CLI'}]})
        res, _, _ = run.execute(self.cfg, ['static'], files=['api/app/n.py'])
        self.assertEqual([f['level'] for f in res['static']], ['ignored'])

    def sql_lines(self, name, code):
        """Lines where E07 is reported for a file with this code."""
        write(self.repo, name, code)
        res = static_checks.check_files(self.cfg, [name], 'HEAD', diff_level=False)
        return [int(f['where'].rsplit(':', 1)[1]) for f in res if f['code'] == 'E07']

    def test_sql_built_with_variables(self):
        unsafe = {
            'fstring.py': 'q = f"SELECT * FROM t WHERE id = {x}"\n',
            'fstring2.py': 'q = (\n    "SELECT * FROM t "\n    f"WHERE id = {x}"\n)\n',
            'triple.py': 'q = f"""\n    select a\n    from t\n    where id = {x}\n"""\n',
            'percent.py': 'q = "DELETE FROM t WHERE id = %s" % x\n',
            'format.py': 'q = "UPDATE t SET a = {}".format(x)\n',
            'concat.py': 'q = "SELECT * FROM t WHERE id = " + x\n',
            'constant.py': 'q = "SELECT * FROM " + TABLE + " WHERE id = " + x\n',
            'a.ts': 'db.query(`SELECT * FROM t WHERE id = ${req.id}`)\n',
            'b.js': "db.query('SELECT * FROM t WHERE id = ' + id)\n",
            'A.cs': 'var q = $"SELECT * FROM T WHERE Id = {id}";\n',
            'B.cs': 'ctx.T.FromSqlRaw($"SELECT * FROM T WHERE Id = {id}");\n',
            'A.java': 'String q = "SELECT * FROM t WHERE id = " + id;\n',
            'B.java': 'String q = String.format("SELECT * FROM t WHERE id = %s", id);\n',
            'A.kt': 'val q = "SELECT * FROM t WHERE id = $id"\n',
            'a.php': '<?php $q = "SELECT *\nFROM t WHERE id = $id";\n',
            'b.php': "<?php $q = 'SELECT * FROM t WHERE id = ' . $id;\n",
            'a.go': 'q := fmt.Sprintf("SELECT * FROM t WHERE id = %s", id)\n',
            'a.rb': 'q = "SELECT * FROM t WHERE id = #{id}"\n',
            'a.rs': 'let q = format!("SELECT * FROM t WHERE id = {}", id);\n',
        }
        for name, code in unsafe.items():
            with self.subTest(name):
                self.assertEqual(len(self.sql_lines('api/app/' + name, code)), 1)
        self.assertEqual(self.sql_lines('api/app/triple.py', unsafe['triple.py']), [4], 'points at the variable')

    def test_parameterized_sql_makes_no_noise(self):
        safe = {
            'param.py': 'c.execute("SELECT * FROM t WHERE id = ?", (x,))\nc.execute("SELECT * FROM t WHERE id = %s", (x,))\n',
            'constant.py': 'q = f"SELECT * FROM {TABLE} WHERE id = ?"\nr = "SELECT * FROM " + db.TABLE\n',
            'escaped.py': 'q = f"SELECT \'{{}}\' FROM t"\n',
            'prose.py': 'm = f"Update of {x} failed"\nn = f"could not select {x} from the list"\n',
            'tag.ts': 'await prisma.$queryRaw`SELECT * FROM t WHERE id = ${id}`\n',
            'Ef.cs': 'ctx.T.FromSqlInterpolated($"SELECT * FROM T WHERE Id = {id}");\nctx.T.FromSql($"SELECT * FROM T WHERE Id = {id}");\n',
            'p.php': "<?php $q = 'SELECT * FROM t WHERE id = $id';\n",
            'p.go': 'db.Query("SELECT * FROM t WHERE id = $1", id)\n',
        }
        for name, code in safe.items():
            with self.subTest(name):
                self.assertEqual(self.sql_lines('api/app/' + name, code), [])
        self.assertEqual(self.sql_lines('api/tests/test_q.py', 'q = f"SELECT * FROM t WHERE id = {x}"\n'), [], 'tests do not count')

    def test_old_sql_makes_no_noise(self):
        write(self.repo, 'api/app/q.py', 'q = f"SELECT * FROM t WHERE id = {x}"\n')
        sh(self.repo, 'git', 'add', '-A')
        sh(self.repo, 'git', 'commit', '-qm', 'x')
        self.assertEqual(self.sql_lines('api/app/q.py', 'q = f"SELECT * FROM t WHERE id = {x}"\ny = 1\n'), [])


class TestStageNotRun(Base):
    def lint(self, *modules):
        """First line of the summary of the lint stage with these modules (command None = not configured)."""
        self.cfg['modules'] = [{'path': p, 'stack': 'python', 'commands': {'lint': c, 'format': None}} for p, c in modules]
        self.cfg['detect'] = False
        self.res, _, _ = run.execute(self.cfg, ['lint'])
        lines, errors = run.summary(self.res)
        self.assertEqual((len(lines), errors), (1, 0))
        return lines[0]

    def test_summary_says_what_did_not_run(self):
        ok = '"%s" -c ""' % sys.executable
        self.assertEqual(self.lint(('api', None), ('web', None)), '[qa:lint] not run (no command detected)')
        self.assertEqual(self.lint(('api', ok), ('web', None)), '[qa:lint] 0 error(s) · 0 warning(s) · not run in: web')
        self.assertEqual(self.lint(('api', ok), ('web', ok)), '[qa:lint] 0 error(s) · 0 warning(s)')

    def test_map_says_it_and_retro_does_not_count_it(self):
        import project_map
        import retro
        self.lint(('api', None))
        run.save(self.cfg, self.res, 'main', 0)
        self.assertIn('lint: not run (no command detected)', '\n'.join(project_map.generate(self.cfg, ['qa'])))
        self.assertNotIn('X02', core.read_json(retro._f('stats.json')))


class TestRequirements(Base):
    REQ = ('# R\n\n### FR-001 — Add\n- **Priority:** Must | **Status:** approved\n- AC-001.1 — Given 1 and 2, then 3.\n\n'
           '### FR-002 — Divide fast\n- **Status:** draft\n\n### NFR-001 — Latency\n- p95 < 300 ms\n\n'
           '### BR-003 — Round\n- AC-004.1 — x\n\n### FR-004 — Old\n- **Status:** cancelled\n'
           '### FR-005 — Exportar\n- **Prioridade:** Should | **Status:** rascunho\n- AC-005.1 — Dado x, então y.\n')
    PLAN = '- [x] T-01 [backend-developer] (FR-001) add\n- [ ] T-02 (FR-009) x\n- [ ] T-03 [frontend-developer] (FR-005) y\n'

    def setUp(self):
        super().setUp()
        write(self.dir, 'requirements/requirements.md', self.REQ)
        write(self.dir, 'design/plan.md', self.PLAN)

    def test_parser(self):
        reqs = requirements.read_requirements(requirements.paths(self.cfg)[0])
        self.assertEqual([r['id'] for r in reqs], ['FR-001', 'FR-002', 'NFR-001', 'BR-003', 'FR-004', 'FR-005'])
        self.assertEqual(reqs[0]['fields']['priority'], 'Must')
        self.assertEqual(reqs[5]['fields']['priority'], 'Should', 'field labels in the project language are accepted')
        t = requirements.read_plan(requirements.paths(self.cfg)[1])
        self.assertTrue(t[0]['done'])
        self.assertEqual(t[0]['owner'], 'backend-developer')

    def test_checks(self):
        codes = sorted(f['code'] for f in requirements.check(self.cfg))
        # FR-002 without AC (R01) and ambiguous (R04); BR-003 with an AC of another number (R03); T-02: FR-009 (D02),
        # no owner (D03); FR-002, NFR-001 and BR-003 without a task (R02); FR-004 cancelled does not count
        self.assertEqual(codes, ['D02', 'D03', 'R01', 'R02', 'R02', 'R02', 'R03', 'R04'])

    def test_cited_criteria_are_not_counted(self):
        write(self.dir, 'requirements/requirements.md',
              '### FR-001 — Cancel\n- AC-001.1 — Given x, then y.\n  - **AC-001.2** — Given AC-001.1 done, then z (Q1).\n'
              '| AC-001.3 | Given w, then k |\nAC-001.4 — Given v, then j.\n- **Notes:** see AC-001.1 and AC-002.1.\n\n'
              '### BR-002 — Limit\n- **Notes:** covered by AC-001.1.\n')
        write(self.dir, 'design/plan.md', '')
        fr, br = requirements.read_requirements(requirements.paths(self.cfg)[0])
        self.assertEqual([c['id'] for c in fr['criteria']], ['AC-001.1', 'AC-001.2', 'AC-001.3', 'AC-001.4'])
        self.assertEqual(br['criteria'], [], 'a citation is not a criterion')
        self.assertEqual([f['code'] for f in requirements.check(self.cfg)], ['R01'], 'no R03 for citations, no R06 for Q1')

    def test_open_point(self):
        for text, codes in (('prazo a definir', ['R06']), ('valor [?]', ['R06']), ('limit TBD.', ['R06']),
                            ('deixar a página definir a ordem', [])):
            with self.subTest(text):
                write(self.dir, 'requirements/requirements.md', '### FR-001 — Listar\n- AC-001.1 — Dado x, então %s\n' % text)
                write(self.dir, 'design/plan.md', '')
                self.assertEqual([f['code'] for f in requirements.check(self.cfg)], codes)

    def test_matrix(self):
        m = {x['id']: x for x in requirements.matrix(self.cfg)}
        self.assertEqual(m['FR-001']['tests'], ['api/tests/test_calc.py'])
        self.assertEqual(m['FR-004']['status'], 'cancelled')


class TestLocalPR(Base):
    """Simulates a GitHub PR with a local bare origin (refs/pull/7/head), without gh or network."""
    def test_pr(self):
        from integrations import pr
        origin = os.path.join(self.tmp, 'origin.git')
        sh(self.tmp, 'git', 'init', '-q', '--bare', origin)
        sh(self.repo, 'git', 'remote', 'add', 'origin', origin)
        sh(self.repo, 'git', 'push', '-q', 'origin', 'main')
        sh(self.repo, 'git', 'checkout', '-qb', 'feat')
        write(self.repo, 'api/app/new.py', 'x = 1  # FR-001\n')
        sh(self.repo, 'git', 'add', '-A')
        sh(self.repo, 'git', 'commit', '-qm', 'feat: new — FR-001')
        sh(self.repo, 'git', 'push', '-q', 'origin', 'feat:refs/pull/7/head')
        sh(self.repo, 'git', 'checkout', '-q', 'main')

        def fake(cfg, n):
            pr._fetch_ref(cfg['repo'], 'refs/pull/%s/head' % n, 'refs/codestudio/pr-%s' % n)
            pr._fetch_ref(cfg['repo'], 'main', 'refs/codestudio/base-%s' % n)
            return {'title': 'New', 'body': '', 'author': 'a', 'base': 'main', 'head': 'feat', 'link': '', 'state': 'OPEN'}
        pr.pr_github = fake
        folder, meta, n, a, r, wt = pr.pr(self.cfg, 7, 'github', worktree=True)
        self.assertEqual((n, a, r), (1, 1, 0))
        self.assertIn('api/app/new.py', core.read_text(os.path.join(folder, 'diff.patch')))
        self.assertTrue(os.path.isfile(os.path.join(wt, 'api', 'app', 'new.py')))
        cfg2 = dict(self.cfg, repo=wt)
        base = core.read_json(wt + '.json')['base']
        res, _, _ = run.execute(cfg2, ['static'], base=base)
        self.assertEqual([x['code'] for x in res['static']], ['T02'])
        core.git(self.repo, 'worktree', 'remove', '--force', wt)

    def test_local_diff(self):
        from integrations import pr
        sh(self.repo, 'git', 'checkout', '-qb', 'feat')
        write(self.repo, 'api/app/calc.py', 'def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n')
        write(self.repo, 'api/tests/test_sub.py', 'def test_sub():\n    pass\n')
        folder, n, a, r = pr.local_diff(self.cfg, 'main')
        self.assertEqual(n, 2)
        self.assertIn('test_sub.py', core.read_text(os.path.join(folder, 'diff.patch')))


class TestCore(unittest.TestCase):
    def test_owners(self):
        self.assertEqual(core.owner_of('src/app/x.component.ts'), 'frontend-developer')
        self.assertEqual(core.owner_of('Api.Tests/UserTests.cs'), 'test-specialist')
        self.assertEqual(core.owner_of('db/migrations/1.sql'), 'data-specialist')
        self.assertEqual(core.owner_of('Api/Program.cs'), 'backend-developer')
        cfg = {'owners': {'frontend-developer': ['legacy/**']}}
        self.assertEqual(core.owner_of('legacy/a.php', cfg), 'frontend-developer')

    def test_qa_table(self):
        from qa import table_md
        self.assertIn('| R01 |', table_md())

    def test_language(self):
        self.assertEqual(core.language({'language': 'en'}), 'en')
        self.assertTrue(core.language({}))


class TestPrivacy(unittest.TestCase):
    """Data built by concatenation so that this very test file does not trip the studio's own check."""

    def codes(self, text, terms=()):
        return sorted({f[0] for f in privacy.check_text('x.md', text, terms)})

    def test_project_out_of_git(self):
        self.assertEqual(privacy.check_path('projects/acme/STATE.md')[0][0], 'P01')
        self.assertEqual(privacy.check_path('projects/_template/STATE.md'), [])
        self.assertEqual(privacy.check_path('projects/README.md'), [])

    def test_personal_data(self):
        self.assertEqual(self.codes('author: jane.doe' + '@' + 'gmail.com'), ['P03'])
        self.assertEqual(self.codes('author: you' + '@' + 'company.com and 1+x' + '@' + 'users.noreply.github.com'), [])
        self.assertEqual(self.codes('C:' + '\\Users\\' + 'maria\\repo'), ['P04'])
        self.assertEqual(self.codes('C:' + '/Users/' + 'you/repo'), [])
        self.assertEqual(self.codes('cpf ' + '123.456' + '.789-09'), ['P05'])
        self.assertEqual(self.codes('TOKEN = "gh' + 'p_' + 'Q' * 36 + '"'), ['P06'])

    def test_terms_and_mark(self):
        self.assertEqual(self.codes('lesson from project Acme', ['acme']), ['P02'])
        self.assertEqual(self.codes('acmeplus is not the term', ['acme']), [])
        self.assertEqual(self.codes('Acme  # privacy:ok public name', ['acme']), [])

    def test_terms_come_from_projects(self):
        root = tempfile.mkdtemp(prefix='cs_priv_')
        try:
            write(root, 'projects/_template/project.json', '{}')
            write(root, 'projects/shop/project.json', json.dumps({'repo': 'D:/src/shop-api', 'client': 'Beta Stores'}))
            write(root, 'privacy.local.json', json.dumps({'terms': ['secret-x']}))
            self.assertEqual(privacy.private_terms(root), ['Beta Stores', 'secret-x', 'shop', 'shop-api'])
        finally:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()
