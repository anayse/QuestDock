"""Disposable visual QA with sample data, independent of user progress."""
from pathlib import Path
import sys
from questdock import app
from questdock import premium
from tests.test_fixtures import sample_data
app.DATA=Path(__file__).resolve().parents[1]/'test-output'/'premium-preview.json'
a=premium.App()
a.preview_label='开发预览'
if '--single-click-review' in sys.argv:a.preview_label='单击修复预览'
from questdock.system_tray import SystemTray
a.system_tray=SystemTray(a)
a.data=sample_data()
a.focus=None
a.settings=a.data.setdefault('settings',{})
a.data['coins']=240;a.data['earned']=340
a.data['tasks'][1]['progress']=2
a.data['tasks'][0]['tracked']=True
if '--demo' in sys.argv:
    import datetime
    now=datetime.datetime.now()
    a.data['tasks']=[
        app.task('长按这张卡片，试试拖动排序','每日任务','按住约 0.3 秒，再上下拖动；显示预览和落位线。',3,20),
        app.task('有截止时间的任务','剧情任务','编辑可修改截止时间；留空表示无截止时间。',2,30),
        app.task('已超时的任务示例','科研','未完成且超过截止时间，会显示已超时。',1,40),
        app.task('每周复盘','每周任务','可在设置的类型管理中选择每日、每周或不重置。',1,50),
    ]
    a.data['tasks'][0]['progress']=1
    a.data['tasks'][1]['deadline']=(now+datetime.timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S')
    a.data['tasks'][2]['deadline']=(now-datetime.timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
    a.settings['auto_update']=False
    a.rows_cache=None
a.change_opacity(100)
a.toggle_panel()
a.root.overrideredirect('--framed-qa' not in sys.argv)
a.root.title('QuestDock · 弹窗样式预览')
if '--review' in sys.argv:
    original_modal=a.modal
    def review_modal(*args,**kwargs):
        result=original_modal(*args,**kwargs)
        if result:result[0].overrideredirect(False)
        return result
    a.modal=review_modal
if '--calendar' in sys.argv:
    import datetime
    now=datetime.date.today()
    a.data['activity_started']=(now-datetime.timedelta(days=140)).isoformat()
    a.data['daily_activity']={(now-datetime.timedelta(days=i)).isoformat():{str(j):'演示任务 '+str(j+1) for j in range((i*7%5) if i%3 else 0)} for i in range(140)}
    a.switch('日历')
if '--custom-calendar' in sys.argv:
    a.switch('日历');a.set_calendar_mode('自定义')
if '--date-review' in sys.argv:
    import datetime
    today=datetime.date.today().isoformat()
    a.data['activity_started']=today
    a.data['daily_activity'][today]={str(i):f'示例完成事项 {i+1} · 可向下滚动查看完整列表' for i in range(20)}
    a.data['history']=['10-28 09:00 完成 旧任务 A +20 代币','10-28 12:00 兑换 休息券 -40 代币','10-29 10:00 完成 旧任务 B +30 代币',today+' 09:00:00 完成 今日任务 +20 代币',today+' 10:00:00 兑换 休息券 -40 代币',today+' 11:00:00 使用 休息券']
    a.rows_cache=None;a.switch('日历');a.select_calendar(today)
    a.root.title('QuestDock 日期分组与滚动明细预览')
    a.toast('日期与滚动明细预览：也可点击“记录”查看分组')
if '--records' in sys.argv:
    a.switch('记录')
    a.toast_text='';a.draw()
if '--picker' in sys.argv:
    def show_picker():
        a.edit_calendar_range()
        a.open_date_picker(0)
    a.root.after(400,show_picker)
if '--onboarding' in sys.argv:a.root.after(400,a.show_onboarding)
if '--record-filter' in sys.argv:a.root.after(400,a.record_filter)
if '--settings' in sys.argv:a.root.after(400,a.toggle_settings)
if '--updates' in sys.argv:a.root.after(400,a.update_settings)
if '--types' in sys.argv:a.root.after(400,a.type_settings)
if '--form' in sys.argv:a.root.after(400,lambda:a.edit(a.data['tasks'][1]))
if '--focus' in sys.argv:
    a.focus=None
    a.toggle_today(a.data['tasks'][0]);a.toggle_today(a.data['tasks'][6])
    a.filter('今日');a.start_focus(a.data['tasks'][0])
a.root.after(1800000 if '--demo' in sys.argv else 300000,a.quit)
a.root.mainloop()
