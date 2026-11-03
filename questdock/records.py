"""Date filtering without inventing years for legacy records."""
import re

def record_rows(history,start='',end=''):
    groups={}
    for line in reversed(history):
        match=re.match(r'^(\d{4}-\d{2}-\d{2}) ',line)
        day=match.group(1) if match else '旧记录（未记录年份）'
        if start and (not match or not start<=day<=end):continue
        groups.setdefault(day,[]).append(line)
    rows=[]
    for day in sorted(groups,reverse=True):
        rows.append('━━ '+day+' ━━')
        rows.extend(groups[day])
    return rows

class RecordsUI:
    def record_filter(self):
        import datetime as dt
        import tkinter as tk
        from questdock.date_picker import DatePicker
        result=self.modal('筛选记录','起止日期相同即查看单日；旧记录缺少年份，仅在全部日期中显示。',350)
        if not result:return
        dialog,body=result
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
            self.record_start=start;self.record_end=end
            self.record_range_label=(start+' 至 '+end) if start else '全部日期 · 筛选记录'
            self.rows_cache=None;self.scroll=0;dialog.destroy();self.draw()
        self.form_button(dialog.action_bar,'全部日期',lambda:apply(True),False).pack(side='left')
        self.form_button(dialog.action_bar,'应用筛选',apply).pack(side='right')
