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
        self.assertIn('━━ 11月01日 ━━',record_rows(history))
        self.assertFalse(any('年份未知' in row for row in record_rows(history)))

    def test_legacy_records_group_by_month_day(self):
        rows=record_rows(['10-28 09:00 a','10-29 09:00 b','10-28 10:00 c'])
        self.assertEqual(sum(row.startswith('━━') for row in rows),2)
        self.assertTrue(any('10月28日' in row for row in rows))

    def test_business_filter_and_timestamp_order(self):
        history=['2026-11-03 11:00:00 完成 学习 +20 代币','2026-11-03 09:00:00 兑换 休息券 -40 代币','2026-11-03 10:00:00 使用 休息券','2026-11-03 12:00:00 完成专注 · 学习 · 25分0秒','2026-11-03 08:00:00 推进 学习 · 1/3 +20 代币']
        self.assertEqual(len(record_rows(history,kind='任务结算')),3)
        self.assertEqual(len(record_rows(history,kind='奖励兑换')),2)
        self.assertEqual(len(record_rows(history,kind='奖励核销')),2)
        ascending=record_rows(history,descending=False)
        self.assertIn('08:00:00',ascending[1]);self.assertIn('12:00:00',ascending[-1])
        descending=record_rows(history)
        self.assertIn('12:00:00',descending[1]);self.assertIn('08:00:00',descending[-1])
        self.assertEqual(record_rows(history,'2026-11-04','2026-11-04',kind='任务结算'),[])
