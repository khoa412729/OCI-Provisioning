"""Static regression for the public read-only monitor contract."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / '.github/workflows/capacity.yml').read_text(encoding='utf-8')

class PublicMonitorTests(unittest.TestCase):
    def test_cadence(self):
        self.assertIn("cron: '17,47 * * * *'", WORKFLOW)
        self.assertEqual(WORKFLOW.count("cron:"), 1)
    def test_no_push_or_pr_trigger(self):
        for event in ('push:', 'pull_request:', 'pull_request_target:', 'repository_dispatch:'):
            self.assertNotIn(event, WORKFLOW)
    def test_exact_repository_and_branch(self):
        for condition in ("github.repository == 'khoa412729/OCI-Provisioning'",
                          "github.repository_id == '1489214707'",
                          "github.ref == 'refs/heads/main'"):
            self.assertIn(condition, WORKFLOW)
    def test_existing_guards(self):
        for condition in ("vars.OCI_MONITOR_ENABLED == 'true'",
                          "vars.OCI_APPLY_ENABLED == 'false'",
                          'python3 history_guard.py', 'cancel-in-progress: false',
                          'python3 engine.py monitor', 'environment: oci-monitor',
                          'persist-credentials: false'):
            self.assertIn(condition, WORKFLOW)
        self.assertNotIn('engine.py provision', WORKFLOW)
        self.assertNotIn('id-token: write', WORKFLOW)
    def test_capacity_audit_omits_request_id(self):
        source = (ROOT / 'engine.py').read_text(encoding='utf-8')
        block = source.split("audit('CAPACITY_RESPONSE',", 1)[1].split('return capacity', 1)[0]
        self.assertNotIn('request_id', block)
