import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import unittest


WRITER = Path(__file__).resolve().parents[1] / 'scripts/save_scan_archive.sh'


class ScanArchivePublishTest(unittest.TestCase):
    def git(self, cwd, *args):
        return subprocess.check_output(
            ['git', '-C', str(cwd), *args], stderr=subprocess.STDOUT, text=True
        ).strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.origin, self.editor, self.runner = (root / n for n in ('origin.git', 'editor', 'runner'))
        self.git(root, 'init', '--bare', '--initial-branch=main', str(self.origin))
        self.git(root, 'clone', str(self.origin), str(self.editor))
        self.git(self.editor, 'config', 'user.name', 'Maintainer')
        self.git(self.editor, 'config', 'user.email', 'maintainer@example.invalid')
        (self.editor / 'site').mkdir()
        (self.editor / 'site/data.json').write_text('prior scan\n')
        (self.editor / 'site/index.html').write_text('prior site\n')
        self.git(self.editor, 'add', '.')
        self.git(self.editor, 'commit', '-m', 'Initial state')
        self.git(self.editor, 'push', 'origin', 'main')
        self.git(root, 'clone', '--depth=1', self.origin.as_uri(), str(self.runner))
        (self.runner / 'site/data.json').write_text('new scan\n')

    def edit_and_commit(self, path, text):
        (self.editor / path).write_text(text)
        self.git(self.editor, 'commit', '-am', 'Concurrent update')

    def publish(self, ref='refs/heads/main'):
        return subprocess.run(
            ['bash', str(WRITER), 'Save scan', 'site/data.json'],
            cwd=self.runner, env={**os.environ, 'GITHUB_REF': ref},
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )

    def assert_published(self):
        self.assertEqual(self.git(self.origin, 'show', 'main:site/index.html'), 'new site')
        self.assertEqual(self.git(self.origin, 'show', 'main:site/data.json'), 'new scan')
        self.assertEqual(self.git(self.runner, 'rev-parse', 'HEAD'), self.git(self.origin, 'rev-parse', 'main'))

    def test_publishes_over_new_site_revision_without_overwriting_it(self):
        self.edit_and_commit('site/index.html', 'new site\n')
        self.git(self.editor, 'push', 'origin', 'main')
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assert_published()

    def test_retries_if_new_revision_arrives_after_fetch(self):
        self.edit_and_commit('site/index.html', 'new site\n')
        hook = self.runner / '.git/hooks/pre-push'
        hook.write_text('#!/bin/sh\nrm -- "$0"\nexec git -C '
                        + shlex.quote(str(self.editor)) + ' push origin main\n')
        hook.chmod(0o755)
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('tentativo 1/4', result.stdout)
        self.assert_published()

    def test_never_overwrites_a_concurrent_catalog_edit(self):
        self.edit_and_commit('site/data.json', 'competing scan\n')
        self.git(self.editor, 'push', 'origin', 'main')
        result = self.publish()
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.git(self.origin, 'show', 'main:site/data.json'), 'competing scan')

    def test_already_published_scan_does_not_create_duplicate_commit(self):
        self.edit_and_commit('site/data.json', 'new scan\n')
        self.git(self.editor, 'push', 'origin', 'main')
        before = self.git(self.origin, 'rev-parse', 'main')
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.git(self.runner, 'rev-parse', 'HEAD'), before)
        self.assertEqual(self.git(self.origin, 'rev-parse', 'main'), before)

    def test_never_publishes_from_non_main_workflow(self):
        result = self.publish('refs/heads/experimental')
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertEqual(self.git(self.origin, 'show', 'main:site/data.json'), 'prior scan')
