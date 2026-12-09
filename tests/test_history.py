import unittest
from datetime import datetime, timezone
from history_guard import blocked
S=datetime(2026,12,9,tzinfo=timezone.utc)
def run(conclusion='failure',id=1,created='2026-12-09T01:00:00Z',status='completed'):
    return dict(id=id,created_at=created,status=status,conclusion=conclusion)
class HistoryTests(unittest.TestCase):
    def test_failure(self): self.assertTrue(blocked([run()], '2', S))
    def test_cancel(self): self.assertTrue(blocked([run('cancelled')], '2', S))
    def test_success(self): self.assertFalse(blocked([run('success')], '2', S))
    def test_skip(self): self.assertFalse(blocked([run('skipped')], '2', S))
    def test_old(self): self.assertFalse(blocked([run(created='2026-12-08T23:59:00Z')], '2', S))
    def test_current(self): self.assertFalse(blocked([run(id=2)], '2', S))
    def test_pending(self): self.assertFalse(blocked([run(status='in_progress')], '2', S))
