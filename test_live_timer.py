import unittest
from datetime import datetime
from live_timer import ZONE, live_timer

class TimerTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 26, 14, 0, tzinfo=ZONE).timestamp()
        self.base = self.now - 10
        self.snapshot = {'sessions': {'active': True}, 'dashboard': {'report': {
            'date': '2026-11-26', 'username': 'student', 'accounted_through': datetime.fromtimestamp(self.base, ZONE).isoformat(),
            'logged_seconds': 100, 'attendo_seconds': 150, 'locked_seconds': 50, 'attendo_source': '42_intra_locations',
            'attendo_recorded_seconds': 20, 'attendance_goal': {'daily_seconds': 200}}}}
    def tick(self, intervals=(), now=None):
        return live_timer(self.snapshot, self.now if now is None else now, lambda *_: intervals)
    def test_unlocked(self):
        t = self.tick()
        self.assertEqual((t['state'], t['logged_seconds'], t['location_seconds'], t['locked_seconds']), ('running', 110, 160, 50))
        self.assertEqual(self.tick(now=self.now+1)['logged_seconds'], 111)
    def test_lock_and_unlock(self):
        start = self.now-3
        self.assertEqual(self.tick([(start,None)])['logged_seconds'], 107)
        self.assertEqual(self.tick([(start,None)])['state'], 'locked')
        self.assertEqual(self.tick([(start,None)], self.now+1)['logged_seconds'], 107)
        self.assertEqual(self.tick([(start,self.now)], self.now+1)['logged_seconds'], 108)
    def test_overlapping_locks_not_double_counted(self):
        self.assertEqual(self.tick([(self.now-5,self.now-2),(self.now-4,self.now-1)])['locked_seconds'],54)
    def test_no_api_proof_required(self):
        self.assertNotIn('live_clock', self.snapshot)
        self.assertEqual(self.tick()['state'],'running')
        self.assertEqual(self.tick()['logged_seconds'],110)
    def test_invalid_source(self):
        self.snapshot['dashboard']['report']['attendo_source'] = 'attendo_recorded'
        self.assertEqual(self.tick()['state'],'unverified')
        self.assertEqual(self.tick()['logged_seconds'],100)
    def test_stale(self):
        self.assertEqual(self.tick(now=self.now+76)['state'],'stale')
    def test_missing_lock_state(self):
        def fail(*_):
            raise OSError()
        self.assertEqual(live_timer(self.snapshot,self.now,fail)['state'],'lock-unavailable')
    def test_signed_out(self):
        self.snapshot['sessions']['active'] = False
        self.assertEqual(self.tick(), {'type':'timer','state':'waiting'})
    def test_recorded_unchanged(self):
        self.tick()
        self.assertEqual(self.snapshot['dashboard']['report']['attendo_recorded_seconds'],20)
