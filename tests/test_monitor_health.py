import unittest
from datetime import datetime,timedelta,timezone
from monitor_health import assess,NAME
NOW=datetime(2026,12,10,17,tzinfo=timezone.utc)
START=NOW-timedelta(days=1)
def row(m=10,**kw):
    return dict(dict(id=m,name=NAME,event='schedule',created_at=(NOW-timedelta(minutes=m)).isoformat(),status='completed',conclusion='success'),**kw)
class HealthTests(unittest.TestCase):
    def a(self,rows): return assess(rows,NOW,START,complete=True)
    def test_stale(self): self.assertEqual(self.a([row(750)])['status'],'SCHEDULE_STALE')
    def test_no_runs(self): self.assertEqual(self.a([])['status'],'SCHEDULE_STALE')
    def test_push(self): self.assertEqual(self.a([row(event='push')])['runs'],0)
    def test_recent(self): self.assertEqual(self.a([row()])['status'],'SCHEDULE_GAPS_OBSERVED')
    def test_complete(self): self.assertEqual(self.a([row(i) for i in range(10,1440,30)])['status'],'RECENT_SCHEDULE_OBSERVED')
    def test_partial(self): self.assertEqual(assess([row()],NOW,START)['status'],'HISTORY_INCOMPLETE')
    def test_failure(self): self.assertEqual(self.a([row(conclusion='failure')])['status'],'CIRCUIT_REVIEW_REQUIRED')
    def test_future(self): self.assertEqual(self.a([row(-1)])['status'],'HISTORY_INVALID')
    def test_conflicting_duplicate(self): self.assertEqual(self.a([row(),row(conclusion='failure')])['status'],'HISTORY_INVALID')
    def test_duplicate(self): self.assertEqual(self.a([row(),row()])['runs'],1)
    def test_bad_date(self): self.assertEqual(self.a([row(created_at='bad')])['status'],'HISTORY_INVALID')
    def test_closed(self): self.assertEqual(assess([],NOW,NOW-timedelta(days=14),complete=True)['status'],'WINDOW_CLOSED')
