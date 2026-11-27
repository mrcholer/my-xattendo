from datetime import date
import unittest
from streaks import calculate, rules, DEFAULT

class StreakTests(unittest.TestCase):
    def test_unknown_breaks_confirmed_run(self):
        a=calculate({'2026-11-23':4,'2026-11-25':4},date(2026,11,26),DEFAULT)
        self.assertEqual(a['attendance']['current'],1)
        self.assertTrue(a['attendance']['pending'])
    def test_today_not_yet_qualified(self):
        a=calculate({'2026-11-24':4,'2026-11-25':4,'2026-11-26':1},date(2026,11,26),DEFAULT)
        self.assertEqual(a['attendance']['current'],2)
    def test_rest_day_preserves(self):
        a=calculate({'2026-11-23':4,'2026-11-25':4,'2026-11-26':4},date(2026,11,26),dict(DEFAULT,rest=[1]))
        self.assertEqual(a['attendance']['current'],3)
        self.assertEqual(a['attendance']['reached'][3],'2026-11-26')
    def test_holiday_and_goal(self):
        a=calculate({'2026-11-23':7,'2026-11-25':7,'2026-11-26':4},date(2026,11,26),dict(DEFAULT,holidays=['2026-11-24']))
        self.assertEqual(a['attendance']['current'],3)
        self.assertEqual(a['goal']['current'],2)
    def test_known_missed_resets(self):
        a=calculate({'2026-11-24':4,'2026-11-25':0},date(2026,11,26),DEFAULT)
        self.assertEqual(a['attendance']['current'],0)
        self.assertFalse(a['attendance']['pending'])
    def test_invalid_rules(self):
        for r in (dict(DEFAULT,minimum=0),dict(DEFAULT,goal=1),dict(DEFAULT,rest=list(range(7))),dict(DEFAULT,holidays=['bad'])):
            with self.assertRaises(ValueError):
                rules(r)
