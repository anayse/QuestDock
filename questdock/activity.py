"""Daily step counts, independent of reward collection and reset periods."""
import datetime as dt
from questdock.flat_button import FlatButton
from questdock.task_types import migrate_types


def migrate_activity(data):
    """Do not assign undated progress in pre-upgrade saves to the current day."""
    if 'activity_floor' in data:
        return
    daily = {rule['name'] for rule in migrate_types(data) if rule.get('reset_daily')}
    recorded = data.get('daily_activity', {}).get(data['date'], {})
    recorded_ids = {key.partition(':')[0] for key in recorded}
    data['activity_floor'] = {
        t['id']: t['progress'] for t in data['tasks']
        if t['progress'] and t['kind'] not in daily and t['id'] not in recorded_ids
    }


def snapshot_daily(data):
    day = data['date']
    data.setdefault('activity_started', day)
    history = data.setdefault('daily_activity', {})
    floor = data.setdefault('activity_floor', {})
    # Preserve snapshots of removed tasks. Rebuild only the current day's
    # live entries so undo, renaming, and repeated saves are idempotent.
    live = {task['id'] for task in data['tasks']}
    entries = {key: title for key, title in history.get(day, {}).items()
               if key.partition(':')[0] not in live}
    for task in data['tasks']:
        task_id = task['id']
        for step in range(floor.get(task_id, 0), min(task['progress'], task['target'])):
            if task['target'] == 1:
                entries[task_id] = task['title']
            else:
                entries[f'{task_id}:{step}'] = f"{task['title']} · 第 {step+1} 步"
    history[day] = entries


def calendar_days(today, offset=0, weeks=20):
    end = today + dt.timedelta(days=6-today.weekday(), weeks=-weeks*offset)
    start = end-dt.timedelta(days=weeks*7-1)
    return [start+dt.timedelta(days=i) for i in range(weeks*7)]


def parse_date(value):
    value=value.strip().replace('年','-').replace('月','-').replace('日','').replace('/','-')
    try:
        year,month,day=map(int,value.split('-'))
        return dt.date(year,month,day)
    except (ValueError,TypeError):
        raise ValueError('请输入有效日期，例如 2026-10-01 或 2026年10月1日') from None


def date_range(mode, today, offset=0, start=None, end=None):
    if mode=='自定义':
        first,last=parse_date(start),parse_date(end)
        if first>last:raise ValueError('开始日期不能晚于结束日期')
        return first,last
    if mode=='周':
        first=today-dt.timedelta(days=today.weekday(),weeks=offset)
        return first,first+dt.timedelta(days=6)
    index=today.year*12+today.month-1-offset
    year,month=divmod(index,12)
    import calendar
    return dt.date(year,month+1,1),dt.date(year,month+1,calendar.monthrange(year,month+1)[1])


class ActivityUI:
    def calendar_mode(self):
        mode=self.settings.get('calendar_mode','月')
        return mode if mode in ('周','月','自定义') else '月'

    def set_calendar_mode(self, mode):
        if mode=='自定义':self.edit_calendar_range();return
        self.settings['calendar_mode']=mode
        self.calendar_offset=0;self.calendar_page=0;self.calendar_selected=None
        self.save();self.draw()

    def current_calendar_range(self):
        today=dt.date.fromisoformat(self.data['date'])
        return date_range(self.calendar_mode(),today,getattr(self,'calendar_offset',0),
                          self.settings.get('calendar_start',today.isoformat()),
                          self.settings.get('calendar_end',today.isoformat()))

    def apply_calendar_range(self, start, end):
        first,last=date_range('自定义',None,start=start,end=end)
        self.settings.update(calendar_mode='自定义',calendar_start=first.isoformat(),calendar_end=last.isoformat())
        self.calendar_offset=0;self.calendar_page=0;self.calendar_selected=None
        if hasattr(self,'calendar_values'):
            self.calendar_values[0].set(first.isoformat());self.calendar_values[1].set(last.isoformat())
        self.save();self.draw()

    def edit_calendar_range(self):
        first,last=self.current_calendar_range()
        self.tab='日历';self.show_settings=False
        self.apply_calendar_range(first.isoformat(),last.isoformat())

    def ensure_calendar_fields(self):
        import tkinter as tk
        from questdock.date_picker import DatePicker
        if hasattr(self,'calendar_range_frame'):return
        frame=tk.Frame(self.canvas,bg='#0d1019');self.calendar_range_frame=frame
        first,last=self.current_calendar_range()
        self.calendar_values=[tk.StringVar(value=first.isoformat()),tk.StringVar(value=last.isoformat())]
        self.calendar_fields=[]
        def pick(index):
            if hasattr(self,'date_picker') and self.date_picker.winfo_exists():self.date_picker.destroy()
            value=self.calendar_values[index]
            self.date_picker=DatePicker(self.root,parse_date(value.get()),lambda day:value.set(day.isoformat()),anchor=self.calendar_fields[index])
        self.open_date_picker=pick
        for i,value in enumerate(self.calendar_values):
            field=FlatButton(frame,textvariable=value,command=lambda n=i:pick(n),bg='#191f2e',fg='#eef0fa',activebackground='#30364b',activeforeground='#eef0fa',relief='flat',bd=0,font=('Segoe UI',9),cursor='hand2')
            field.grid(row=0,column=i*2,sticky='nsew');self.calendar_fields.append(field)
            frame.columnconfigure(i*2,weight=1)
            if i==0:tk.Label(frame,text='至',bg='#0d1019',fg='#9aa4bd').grid(row=0,column=1,padx=3)
        def apply():
            try:self.apply_calendar_range(*(v.get() for v in self.calendar_values))
            except ValueError as exc:self.toast(str(exc))
        FlatButton(frame,text='应用',command=apply,bg='#2b2740',fg='#ac9cff',relief='flat',bd=0,font=('Microsoft YaHei UI',9),cursor='hand2').grid(row=0,column=3,padx=(6,0),ipadx=5,sticky='ns')
        frame.rowconfigure(0,weight=1)

    def move_calendar(self, delta):
        if self.calendar_mode()=='自定义':
            first,last=self.current_calendar_range()
            last_page=((last-first).days+first.weekday())//42
            self.calendar_page=max(0,min(last_page,getattr(self,'calendar_page',0)-delta))
        else:
            offset=getattr(self,'calendar_offset',0)+delta
            try:date_range(self.calendar_mode(),dt.date.fromisoformat(self.data['date']),offset)
            except (ValueError,OverflowError):return
            self.calendar_offset=offset
        self.calendar_selected=None;self.draw()

    def select_calendar(self, day):
        self.calendar_selected=day;self.draw()

    def draw_calendar(self, w, bottom):
        today=dt.date.fromisoformat(self.data['date']);mode=self.calendar_mode()
        first,last=self.current_calendar_range()
        history=self.data.get('daily_activity',{});started=self.data.get('activity_started',self.data['date'])
        # Reserve a complete detail line even with six weeks and a focus timer.
        compact = bottom < 460
        top = 84 if compact else 119
        if not compact:
            self.text(14,89,self.data['date']+' · 完成日历',10,'#9aa4bd')
        for i,label in enumerate(('周','月','自定义')):
            self.button(16+i*74,top,68,26,label,lambda m=label:self.set_calendar_mode(m),key='calendar-mode'+label,color='#83dfc2' if mode==label else '#9aa4bd')
        self.button(w-90,top,32,26,'‹',lambda:self.move_calendar(1),key='calendar-prev')
        self.button(w-52,top,32,26,'›',lambda:self.move_calendar(-1),key='calendar-next')
        if mode=='自定义':
            self.ensure_calendar_fields()
            if not self.show_settings:self.calendar_range_frame.place(x=14,y=top+32,width=w-28,height=25)
        else:self.text(16,top+36,f'{first:%Y.%m.%d} — {last:%Y.%m.%d}',9,'#eef0fa')
        counts=[len(v) for k,v in history.items() if first.isoformat()<=k<=last.isoformat()]
        notice = self.toast_text if not self.undo_record else ''
        summary = notice or f'完成 {sum(counts)} 步 · 活跃 {sum(n>0 for n in counts)} 天'
        self.text(16,top+62,self.fit_text(summary,w-110,8),8,'#edc583' if notice else '#83dfc2')
        colors=['#202839','#175642','#23885d','#39b979','#83dfb0']
        custom=mode=='自定义'
        if custom:
            start=first-dt.timedelta(days=first.weekday())
            pages=((last-start).days)//42+1
            page=min(pages-1,max(0,getattr(self,'calendar_page',0)))
            self.calendar_page=page
            page_start=start+dt.timedelta(days=page*42)
            days=[page_start+dt.timedelta(days=i) for i in range(min(42,(last-page_start).days+1))]
            self.text(w-16,top+62,f'{page+1}/{pages} 页',8,'#9aa4bd',anchor='ne')
            rows=(len(days)+6)//7
        else:
            days=[first+dt.timedelta(days=i) for i in range((last-first).days+1)]
            rows=1 if mode=='周' else (first.weekday()+len(days)+6)//7
        cell=(w-32)/7
        grid_top=top+99
        row_height=min(34,(bottom-grid_top-(64 if compact else 105))/rows)
        grid_bottom=grid_top+rows*row_height
        for i,label in enumerate('一二三四五六日'):self.text(16+i*cell+cell/2,top+81,label,8,'#9aa4bd',anchor='n')
        for i,day in enumerate(days):
            if day<first or day>last:continue
            key=day.isoformat();count=len(history.get(key,{}))
            index=i if custom else i+first.weekday()
            x=16+(index%7)*cell;y=grid_top+(index//7)*row_height;cw=cell-4;ch=row_height-3
            known=started<=key<=self.data['date']
            outline='#ac9cff' if key==getattr(self,'calendar_selected',None) else ('#65718a' if day==today else '')
            self.canvas.create_rectangle(x,y,x+cw,y+ch,fill=colors[min(4,count)] if known else '#101522',outline=outline)
            ink = '#0d241f' if known and count >= 3 else '#eef0fa' if known else '#8791a9'
            self.text(x+cw/2,y+ch/2,str(day.day),8,ink,anchor='center')
            self.hit('day'+key,x,y,cw,ch,lambda d=key:self.select_calendar(d))
        y=grid_bottom+6
        if not compact:
            for i,color in enumerate(colors):self.rect(16+i*14,y,10,10,color,r=2)
            self.text(94,y,'少 → 多 · 当天完成步数',7,'#8791a9')
            y+=24
        selected=getattr(self,'calendar_selected',None)
        visible_first=max(first,days[0]);visible_last=min(last,days[-1])
        if not selected or not visible_first.isoformat()<=selected<=visible_last.isoformat():
            selected=(today if visible_first<=today<=visible_last else visible_first).isoformat()
        entries=history.get(selected,{})
        label=f'{selected}  ·  完成 {len(entries)} 步'
        if selected<started:label=f'{selected}  ·  尚未开始记录'
        elif selected>self.data['date']:label=f'{selected}  ·  尚未到来'
        self.text(16,y,self.fit_text(label,w-32,10,'bold'),10,'#eef0fa','bold')
        self.show_calendar_details(selected,list(entries.values()),w,y+23,bottom)

    def show_calendar_details(self,selected,titles,w,top,bottom):
        import tkinter as tk
        from questdock.slim_scrollbar import SlimScrollbar
        if not hasattr(self,'calendar_details'):
            self.calendar_details=tk.Frame(self.canvas,bg='#141925')
            self.calendar_detail_text=tk.Text(self.calendar_details,bg='#141925',fg='#83dfc2',font=('Microsoft YaHei UI',9),wrap='word',bd=0,highlightthickness=0,padx=6,pady=5,cursor='arrow',spacing3=7)
            bar=SlimScrollbar(self.calendar_details,self.calendar_detail_text.yview)
            bar.pack(side='right',fill='y');self.calendar_detail_text.pack(side='left',fill='both',expand=True)
            self.calendar_detail_text.configure(yscrollcommand=bar.set,state='disabled')
            def wheel(e):
                self.calendar_detail_text.yview_scroll(-int(e.delta/120),'units');return 'break'
            self.calendar_detail_text.bind('<MouseWheel>',wheel)
        key=(selected,tuple(titles))
        if key!=getattr(self,'calendar_detail_key',None):
            self.calendar_detail_key=key
            text=self.calendar_detail_text;text.configure(state='normal');text.delete('1.0','end')
            text.insert('end','\n'.join('✓ '+title for title in titles) if titles else '当天暂无完成记录')
            text.configure(state='disabled');text.yview_moveto(0)
        if not self.show_settings:
            self.calendar_details.place(x=14,y=top,width=w-28,height=max(1,bottom-top-6))
