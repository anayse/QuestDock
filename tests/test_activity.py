import datetime as dt
import json
import unittest
from unittest.mock import patch
from questdock import app
from questdock.activity import migrate_activity, snapshot_daily, calendar_days, date_range, parse_date
from tests.test_desktop_shell import ShellTests


class DailyTests(ShellTests):
    def test_all_types_record_only_new_steps_and_keep_rewards_separate(self):
        a = self.a
        kinds = [*app.TYPES, '自定义练习']
        a.data['tasks'] = [app.task(name, name, '', 3, 5) for name in kinds]
        a.data['task_types'].append(dict(name=kinds[-1], auto_today=False))
        day = a.data['date']
        for t in a.data['tasks']:
            a.advance(t, 1)
        a.save()
        history = a.data['daily_activity']
        self.assertCountEqual(history[day].values(), [f'{kind} · 第 1 步' for kind in kinds])
        t = a.data['tasks'][-1]
        a.undo_progress()
        self.assertEqual(len(history[day]), len(kinds)-1)
        a.advance(t, 1)
        self.assertEqual(a.data['coins'], 5*len(kinds))
        self.assertEqual(len(history[day]), len(kinds))

    def test_weekly_and_continuous_tasks_across_restart_and_monday(self):
        a = self.a
        weekly = app.task('周计划','每周任务','',3)
        story = app.task('长期','剧情任务','',3)
        a.data.update(date='2026-11-14', tasks=[weekly,story], daily_activity={})
        with patch('questdock.app.today', return_value='2026-11-14'):
            for t in (weekly,story):a.advance(t,1)
        with patch('questdock.app.today', return_value='2026-11-15'):
            a.reset_day()
            self.assertFalse(a.data['daily_activity']['2026-11-15'])
            a.advance(story,-1)
            a.advance(story,1)
            a.advance(weekly,1)
            a.data = json.loads(app.DATA.read_text(encoding='utf-8'))
            migrate_activity(a.data)
            a.save()
            self.assertEqual(list(a.data['daily_activity']['2026-11-15'].values()),['周计划 · 第 2 步'])
        with patch('questdock.app.today', return_value='2026-11-16'):
            a.reset_day()
            weekly,story = a.data['tasks']
            self.assertEqual((weekly['progress'],story['progress']),(0,1))
            for t in (weekly,story):a.advance(t,1)
            history=a.data['daily_activity']
            self.assertCountEqual(history['2026-11-16'].values(),['周计划 · 第 1 步','长期 · 第 2 步'])
            self.assertEqual(len(history['2026-11-14']),2)

    def test_compact_calendar_retains_details_during_focus(self):
        a=self.a
        a.toggle_panel();a.root.geometry('360x460');a.root.update()
        a.start_focus(a.data['tasks'][0])
        a.apply_calendar_range('2026-11-01','2026-11-30')
        a.switch('日历');a.root.update()
        self.assertEqual(len([h for h in a.hits if h[0].startswith('day')]),30)
        self.assertGreaterEqual(a.calendar_details.winfo_height(),27)
        self.assertLessEqual(a.calendar_details.winfo_y()+a.calendar_details.winfo_height(),a.content_bottom)

    def test_midnight_preserves_history_and_resets_only_daily(self):
        a=self.a
        daily=a.data['tasks'][0];story=a.data['tasks'][6]
        daily['progress']=daily['target'];story['progress']=1
        old=a.data['date'];a.save()
        tomorrow=(dt.date.fromisoformat(old)+dt.timedelta(days=1)).isoformat()
        with patch('questdock.app.today',return_value=tomorrow):a.reset_day()
        self.assertEqual(daily['progress'],0)
        self.assertFalse(daily['claimed'])
        self.assertEqual(story['progress'],1)
        self.assertIn(daily['id'],a.data['daily_activity'][old])
        self.assertEqual(a.data['daily_activity'][tomorrow],{})

    def test_reward_does_not_double_count_and_undo_removes_completion(self):
        a=self.a;t=a.data['tasks'][0]
        a.advance(t,1)
        self.assertEqual(len(a.data['daily_activity'][a.data['date']]),1)
        a.undo_progress()
        self.assertEqual(len(a.data['daily_activity'][a.data['date']]),0)
        a.advance(t,1);a.claim(t);a.claim(t)
        self.assertEqual(len(a.data['daily_activity'][a.data['date']]),1)

    def test_calendar_borderless_and_small_window(self):
        a=self.a;a.toggle_panel();a.root.geometry('360x460');a.root.update()
        self.assertTrue(a.root.overrideredirect())
        a.switch('日历');a.root.update()
        self.assertTrue(any(h[0].startswith('day') for h in a.hits))
        a.move_calendar(1);self.assertEqual(a.calendar_offset,1)
        a.move_calendar(-1);self.assertEqual(a.calendar_offset,0)
        self.assertTrue(any(h[0]=='quit' for h in a.hits))

    def test_calendar_modes_and_bounded_custom_pages(self):
        a=self.a;a.toggle_panel();a.root.geometry('360x460');a.root.update();a.switch('日历')
        a.set_calendar_mode('周')
        self.assertEqual(len([h for h in a.hits if h[0].startswith('day')]),7)
        a.apply_calendar_range('2024年2月29日','2024年2月29日')
        self.assertEqual(len([h for h in a.hits if h[0].startswith('day')]),1)
        a.apply_calendar_range('2020-01-01','2030-12-31')
        self.assertLessEqual(len([h for h in a.hits if h[0].startswith('day')]),140)
        a.move_calendar(-1);self.assertEqual(a.calendar_page,1)
        self.assertEqual(a.settings['calendar_start'],'2020-01-01')
        a.move_calendar(1);self.assertEqual(a.calendar_page,0)
        a.edit_calendar_range();a.root.update()
        self.assertTrue(a.calendar_range_frame.winfo_ismapped())
        self.assertIsNone(a.dialog)


class CalendarTests(unittest.TestCase):
    def test_migration_keeps_legacy_history_and_does_not_backfill(self):
        data = app.initial()
        t = app.task('论文','科研','',4)
        t.update(progress=2,rewarded_steps=2)
        data.update(tasks=[t],daily_activity={'2020-01-01':{'old':'历史任务'}})
        migrate_activity(data)
        snapshot_daily(data)
        self.assertEqual(data['daily_activity'][data['date']],{})
        t['progress']=3
        migrate_activity(data)
        snapshot_daily(data)
        self.assertEqual(list(data['daily_activity'][data['date']].values()),['论文 · 第 3 步'])
        self.assertEqual(data['daily_activity']['2020-01-01'],{'old':'历史任务'})

    def test_week_month_and_leap_boundaries(self):
        self.assertEqual(date_range('周',dt.date(2025,1,1)),(dt.date(2024,12,30),dt.date(2025,1,5)))
        self.assertEqual(date_range('月',dt.date(2024,3,12),1),(dt.date(2024,2,1),dt.date(2024,2,29)))
        self.assertEqual(date_range('月',dt.date(2024,12,12),-1),(dt.date(2025,1,1),dt.date(2025,1,31)))

    def test_custom_validation_and_inclusive_single_day(self):
        self.assertEqual(parse_date('2026年2月3日'),dt.date(2026,2,3))
        self.assertEqual(date_range('自定义',None,start='2026-2-3',end='2026-2-3'),(dt.date(2026,2,3),)*2)
        for start,end in [('2026-02-30','2026-03-01'),('2026-03-01','2026-02-01'),('oops','2026-03-01')]:
            with self.assertRaises(ValueError):date_range('自定义',None,start=start,end=end)

    def test_grid_crosses_year_and_leap_day(self):
        days=calendar_days(dt.date(2024,3,1))
        self.assertEqual(len(days),140)
        self.assertEqual(days[0].weekday(),0)
        self.assertIn(dt.date(2024,2,29),days)
        self.assertEqual(calendar_days(dt.date(2024,3,1),1)[-1]+dt.timedelta(days=1),days[0])
