import unittest
from datetime import datetime
from questdock.deadlines import parse_deadline,deadline_text
class DeadlineTests(unittest.TestCase):
    def test_optional_and_invalid(self):
        self.assertEqual(parse_deadline('无'),'')
        with self.assertRaises(ValueError):parse_deadline('2026-02-30 12:00:00')
    def test_remaining_and_overdue(self):
        task=dict(deadline='2026-11-03 12:00:00',progress=0,target=2)
        self.assertEqual(deadline_text(task,datetime(2026,11,3,11,59,59)),'剩余 0天 00:00:01')
        self.assertEqual(deadline_text(task,datetime(2026,11,3,12,0,1)),'已超时')
        task['progress']=2
        self.assertEqual(deadline_text(task,datetime(2026,11,4)),'已完成')
