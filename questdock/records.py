"""Date filtering without inventing years for legacy records."""
import re

RECORD_TYPES=('全部类型','任务结算','奖励兑换','奖励核销')
STAMP=re.compile(r'^(?:(\d{4})-)?(\d{2})-(\d{2}) (\d{2}:\d{2}(?::\d{2})?)\s+(.*)$')

def record_type(line):
    match=STAMP.match(line)
    content=match.group(5) if match else line
    if content.startswith('兑换 '):return '奖励兑换'
    if content.startswith('使用 '):return '奖励核销'
    if content.startswith(('完成 ','推进 ')) and re.search(r'\+\d+ 代币$',content):return '任务结算'
    return '其他记录'

def record_rows(history,start='',end='',kind='全部类型',descending=True):
    groups={}
    for sequence,line in enumerate(history):
        if kind!='全部类型' and record_type(line)!=kind:continue
        match=STAMP.match(line)
        if match:
            year,month,day,clock,_=match.groups()
            date=f'{year}-{month}-{day}' if year else f'{month}月{day}日'
            order=(int(month),int(day),clock if len(clock)==8 else clock+':00',sequence)
        else:year=None;date='无日期记录';order=(0,0,'',sequence)
        if start and (not year or not start<=date<=end):continue
        groups.setdefault(date,[]).append((order,line))
    rows=[]
    # Known years and legacy month/day groups remain separate; no fabricated year.
    dated=sorted((d for d in groups if re.match(r'^\d{4}-',d)),reverse=descending)
    legacy=sorted((d for d in groups if d not in dated and d!='无日期记录'),reverse=descending)
    for day in dated+legacy+(['无日期记录'] if '无日期记录' in groups else []):
        rows.append('━━ '+day+' ━━')
        rows.extend(line for _,line in sorted(groups[day],key=lambda pair:pair[0],reverse=descending))
    return rows

class RecordsUI:
    def toggle_record_order(self):
        self.settings['record_descending']=not self.settings.get('record_descending',True)
        self.rows_cache=None;self.scroll=0;self.save();self.draw()

    def record_filter(self):
        import datetime as dt
        import tkinter as tk
        from questdock.date_picker import DatePicker
        result=self.modal('筛选记录','起止日期相同即查看单日；旧记录缺少年份，仅在全部日期中显示。',450)
        if not result:return
        dialog,body=result
        from questdock.dark_combobox import DarkCombobox
        kind=tk.StringVar(value=getattr(self,'record_kind','全部类型'))
        tk.Label(body,text='业务类型',bg='#141925',fg='#9aa4bd').pack(anchor='w')
        DarkCombobox(body,textvariable=kind,values=RECORD_TYPES,state='readonly').pack(fill='x',pady=(5,12))
        today=dt.date.today().isoformat()
        values=[tk.StringVar(value=getattr(self,'record_start','') or today),tk.StringVar(value=getattr(self,'record_end','') or today)]
        for i,label in enumerate(('开始日期','结束日期')):
            tk.Label(body,text=label,bg='#141925',fg='#9aa4bd').pack(anchor='w')
            button=self.form_button(body,values[i].get(),lambda:None,False);button.configure(textvariable=values[i]);button.pack(fill='x',pady=6)
            def pick(index=i,anchor=button):
                if hasattr(dialog,'picker') and dialog.picker.winfo_exists():dialog.picker.destroy()
                dialog.picker=DatePicker(dialog,dt.date.fromisoformat(values[index].get()),lambda day:values[index].set(day.isoformat()),anchor=anchor)
            button.configure(command=pick)
        error=tk.Label(body,bg='#141925',fg='#edc583');error.pack()
        def apply(all_dates=False):
            start,end=('','') if all_dates else (values[0].get(),values[1].get())
            if start>end:error.configure(text='开始日期不能晚于结束日期');return
            self.record_start=start;self.record_end=end;self.record_kind=kind.get()
            self.record_range_label=((start+' 至 '+end) if start else '全部日期')+' · '+(kind.get() if kind.get()!='全部类型' else '筛选记录')
            self.rows_cache=None;self.scroll=0;dialog.destroy();self.draw()
        self.form_button(dialog.action_bar,'全部日期',lambda:apply(True),False).pack(side='left')
        self.form_button(dialog.action_bar,'应用筛选',apply).pack(side='right')
