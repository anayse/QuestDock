import unittest
from questdock.records import record_rows
from questdock.ui_icons import level_progress
class RecordLevelTests(unittest.TestCase):
    def test_level_boundaries(self):
        for xp,expected in [(0,(1,0,200)),(199,(1,199,200)),(200,(2,0,300)),(499,(2,299,300)),(500,(3,0,400)),(900,(4,0,500))]:self.assertEqual(level_progress(xp),expected)
        for xp in range(10000):
            level,progress,required=level_progress(xp)
            self.assertTrue(0<=progress<required)
    def test_records_range_and_legacy(self):
        history=['11-01 12:00 old','2026-11-01 12:00:00 a','2026-11-02 12:00:00 b']
        rows=record_rows(history,'2026-11-02','2026-11-02')
        self.assertEqual(len(rows),2);self.assertIn(' b',rows[1])
        self.assertTrue(any('未记录年份' in row for row in record_rows(history)))
