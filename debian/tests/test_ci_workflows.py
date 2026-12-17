"""Workflow trust/publication gates, separate from Actions' own execution."""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import unittest
try:
    import yaml
except ImportError:
    yaml = None
ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(yaml, 'PyYAML required for workflow checks')
class WorkflowTests(unittest.TestCase):
    def workflow_text(self, name):
        active = ROOT / '.github/workflows' / name
        path = active if active.is_file() else ROOT / '.github/workflows-paused' / name
        return path.read_text()

    def load(self, name):
        return yaml.load(self.workflow_text(name), Loader=yaml.BaseLoader)
    def test_pull_requests_have_no_image_secrets_or_hardware_runner(self):
        source = self.load('ci.yml')
        self.assertIn('pull_request', source['on'])
        self.assertNotIn('pull_request_target', source['on'])
        self.assertNotIn('secrets.', self.workflow_text('ci.yml'))
        self.assertNotIn('pull_request', self.load('image.yml')['on'])
        self.assertEqual(source['permissions'], {'contents':'read'})
    def test_actions_are_commit_pinned_and_image_upload_is_success_only(self):
        for name in ('ci.yml','image.yml'):
            workflow = self.load(name)
            for job in workflow['jobs'].values():
                for step in job.get('steps', []):
                    if 'uses' in step:
                        self.assertRegex(step['uses'], r'^[A-Za-z0-9_-]+/[A-Za-z0-9_-]+@[0-9a-f]{40}$')
        image = self.load('image.yml')['jobs']['image']
        self.assertIn("github.ref == 'refs/heads/main'", image['if'])
        upload = next(s for s in image['steps'] if s.get('name') == 'Publish verified deployable image')
        self.assertNotIn('if', upload)  # Default success(), never always().
        self.assertEqual(upload['with']['path'], 'build/ci-image/publish/')
        self.assertEqual(upload['with']['if-no-files-found'], 'error')
        self.assertLessEqual(int(upload['with']['retention-days']), 30)
    def test_private_input_configuration_and_trusted_branch_gate(self):
        script = self.load('image.yml')['jobs']['configuration']['steps'][0]['run']
        cases = [
            ({}, True, 0),
            ({'REPOSITORY_PRIVATE':'false'}, False, 0),
            ({'INPUT_REPOSITORY':'owner/inputs', 'INPUT_TOKEN':'test-only'}, True, 0),
            ({'INPUT_REPOSITORY':'owner/inputs'}, False, 0),
            ({'INPUT_TAG':'', 'GITHUB_EVENT_NAME':'workflow_dispatch'}, False, 1),
            ({'GITHUB_REF':'refs/heads/untrusted'}, False, 1),
        ]
        for changes, ready, code in cases:
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as tmp:
                output = Path(tmp)/'output'
                env = dict(os.environ, GITHUB_REF='refs/heads/main',
                           GITHUB_EVENT_NAME='push', CURRENT_REPOSITORY='owner/project',
                           INPUT_REPOSITORY='owner/project', INPUT_TAG='inputs-v1',
                           REPOSITORY_PRIVATE='true', INPUT_TOKEN='',
                           GITHUB_OUTPUT=str(output), GITHUB_STEP_SUMMARY=str(Path(tmp)/'summary'))
                env.update(changes)
                result = subprocess.run(['bash','-c',script], env=env, capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(output.exists() and 'ready=true' in output.read_text(), ready)
