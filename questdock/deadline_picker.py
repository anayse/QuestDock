from questdock.dark_combobox import DarkCombobox
from questdock.flat_button import FlatButton
"""Optional deadline with a date popover and bounded time selectors."""
import datetime as dt
import tkinter as tk
from tkinter import ttk
from questdock.date_picker import DatePicker

class DeadlinePicker(tk.Frame):
    def __init__(self,parent,value=''):
        super().__init__(parent,bg='#141925')
        self.popup=None
        try:chosen=dt.datetime.strptime(value,'%Y-%m-%d %H:%M:%S')
        except ValueError:chosen=dt.datetime.now().replace(microsecond=0)
        self.enabled=tk.BooleanVar(value=bool(value))
        self.day=tk.StringVar(value=chosen.strftime('%Y-%m-%d'))
        tk.Checkbutton(self,text='设置截止时间（取消勾选为无）',variable=self.enabled,command=self.sync,bg='#141925',fg='#eef0fa',selectcolor='#292f42',activebackground='#141925',activeforeground='#eef0fa').pack(anchor='w')
        row=tk.Frame(self,bg='#141925');row.pack(fill='x',pady=5)
        self.date_button=FlatButton(row,textvariable=self.day,command=self.open_calendar,bg='#202638',fg='#eef0fa',relief='flat',padx=8,pady=6)
        self.date_button.pack(side='left',padx=(0,8))
        self.parts=[];self.controls=[]
        for number,limit,label in [(chosen.hour,24,'时'),(chosen.minute,60,'分'),(chosen.second,60,'秒')]:
            var=tk.StringVar(value=f'{number:02}');self.parts.append(var)
            control=DarkCombobox(row,textvariable=var,values=[f'{i:02}' for i in range(limit)],width=3,state='readonly')
            control.pack(side='left');self.controls.append(control)
            tk.Label(row,text=label,bg='#141925',fg='#9aa4bd').pack(side='left')
        self.sync()
    def sync(self):
        enabled=self.enabled.get()
        self.date_button.configure(state='normal' if enabled else 'disabled')
        for control in self.controls:control.configure(state='readonly' if enabled else 'disabled')
        if not enabled and self.popup and self.popup.winfo_exists():self.popup.destroy()
    def open_calendar(self):
        if self.popup and self.popup.winfo_exists():self.popup.destroy()
        self.popup=DatePicker(self,dt.date.fromisoformat(self.day.get()),lambda day:self.day.set(day.isoformat()),anchor=self.date_button)
    def get(self):
        return self.day.get()+' '+':'.join(v.get() for v in self.parts) if self.enabled.get() else ''
