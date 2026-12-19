"""Dark popup calendar; dates are selected rather than typed."""
import calendar
import datetime as dt
import tkinter as tk
from tkinter import font
from questdock.dark_combobox import DarkCombobox, dismiss_other_popovers
from questdock.flat_button import FlatButton


class DatePicker(tk.Frame):
    def __init__(self,parent,selected,on_select,anchor=None):
        self.owner=parent.winfo_toplevel()
        dismiss_other_popovers(self.owner)
        super().__init__(self.owner,bg='#191f2e',highlightbackground='#44405e',
                         highlightcolor='#44405e',highlightthickness=1,bd=0)
        self._overlay_host=True
        self.anchor=anchor or parent
        self.layout_job=None
        self.selected=selected;self.on_select=on_select
        # Keep day text legible when a high-DPI calendar is constrained by the
        # compact panel. Let the grid absorb the remaining space as padding.
        self.owner.update_idletasks()
        self.calendar_font=font.Font(root=self.owner,family='Microsoft YaHei UI',size=self.font_size())
        self.year=tk.StringVar(value=str(selected.year));self.month=tk.StringVar(value=str(selected.month))
        top=tk.Frame(self,bg='#191f2e');top.pack(fill='x',padx=12,pady=12)
        self.button(top,'‹',lambda:self.move(-1)).pack(side='left')
        year=DarkCombobox(top,textvariable=self.year,values=list(range(1,10000)),width=6,state='readonly');year.pack(side='left',padx=4)
        month=DarkCombobox(top,textvariable=self.month,values=list(range(1,13)),width=3,state='readonly');month.pack(side='left',padx=4)
        year.bind('<<ComboboxSelected>>',lambda e:self.render());month.bind('<<ComboboxSelected>>',lambda e:self.render())
        self.button(top,'›',lambda:self.move(1)).pack(side='left')
        self.grid_frame=tk.Frame(self,bg='#191f2e')
        footer=tk.Frame(self,bg='#191f2e');footer.pack(side='bottom',fill='x',padx=12,pady=12)
        self.grid_frame.pack(fill='both',expand=True,padx=12)
        for column in range(7):
            self.grid_frame.columnconfigure(column,weight=1,uniform='days')
        for row in range(1,7):
            self.grid_frame.rowconfigure(row,weight=1,uniform='weeks')
        self.button(footer,'选今天',lambda:self.choose(dt.date.today())).pack(side='left')
        self.button(footer,'取消',self.destroy).pack(side='right')
        for widget in (self,year,month):
            widget.bind('<Escape>',self.cancel)
        self.render();self.update_idletasks()
        self.owner._open_calendar=self
        self.outside_binding=self.owner.bind('<ButtonPress-1>',lambda e:dismiss_other_popovers(e.widget),add='+')
        self.resize_binding=self.owner.bind('<Configure>',self.resize_calendar,add='+')
        self.place_calendar()
        self.show_job=self.after_idle(self.show_above_owner)

    def font_size(self):
        max_pixels=max(12,min((self.owner.winfo_width()-40)//14,(self.owner.winfo_height()-80)//18))
        return -min(round(self.winfo_fpixels('10p')),max_pixels)

    def resize_calendar(self,event):
        if event.widget not in (self.owner,self.anchor):return
        if event.widget is self.owner and (event.width,event.height)!=self.owner_size:
            size=self.font_size()
            if size!=self.calendar_font.cget('size'):self.calendar_font.configure(size=size)
        if self.layout_job is None:self.layout_job=self.after_idle(self.place_calendar)

    def place_calendar(self):
        self.layout_job=None
        anchor=self.anchor
        if not anchor.winfo_exists():
            self.destroy();return
        self.owner_size=w,h=self.owner.winfo_width(),self.owner.winfo_height()
        width=min(self.winfo_reqwidth(),max(1,w-12))
        height=min(self.winfo_reqheight(),max(1,h-12))
        x=max(6,min(anchor.winfo_rootx()-self.owner.winfo_rootx(),w-width-6))
        anchor_y=anchor.winfo_rooty()-self.owner.winfo_rooty()
        y=anchor_y+anchor.winfo_height()+4
        if y+height>h-6:y=anchor_y-height-4
        y=max(6,min(y,h-height-6))
        self.place(x=x,y=y,width=width,height=height)

    def show_above_owner(self):
        self.show_job=None
        self.lift()
        if getattr(self.owner,'_open_dropdown',None) is None:self.focus_set()

    def cancel(self,event):
        self.destroy()
        return 'break'

    def destroy(self):
        if getattr(self.owner,'_open_calendar',None) is self:
            self.owner._open_calendar=None
        if getattr(self,'show_job',None):
            self.after_cancel(self.show_job);self.show_job=None
        if self.layout_job:
            self.after_cancel(self.layout_job);self.layout_job=None
        if getattr(self,'resize_binding',None):
            self.owner.unbind('<Configure>',self.resize_binding);self.resize_binding=None
        if getattr(self,'outside_binding',None):
            self.owner.unbind('<ButtonPress-1>',self.outside_binding);self.outside_binding=None
        super().destroy()

    def button(self,parent,text,command,selected=False):
        button=FlatButton(parent,text=text,command=command,bg='#ac9cff' if selected else '#202638',fg='#0d1019' if selected else '#eef0fa',activebackground='#39344e',activeforeground='#eef0fa',relief='flat',bd=0,font=self.calendar_font,padx=7,pady=6)
        button.bind('<Escape>',self.cancel)
        return button

    def move(self,delta):
        value=(int(self.year.get())-1)*12+int(self.month.get())-1+delta
        if not 0<=value<9999*12:return
        year,month=divmod(value,12);self.year.set(str(year+1));self.month.set(str(month+1));self.render()

    def choose(self,day):self.on_select(day);self.destroy()

    def render(self):
        for child in self.grid_frame.winfo_children():child.destroy()
        for col,label in enumerate('一二三四五六日'):
            tk.Label(self.grid_frame,text=label,bg='#191f2e',fg='#a9a3c4',font=self.calendar_font).grid(row=0,column=col,pady=4)
        year,month=int(self.year.get()),int(self.month.get())
        self.day_buttons={}
        weeks=calendar.monthcalendar(year,month)
        weeks += [[0]*7 for _ in range(6-len(weeks))]
        for row,week in enumerate(weeks,1):
            for col,day in enumerate(week):
                if not day:
                    tk.Label(self.grid_frame,text='',bg='#191f2e',font=self.calendar_font,padx=7,pady=6).grid(row=row,column=col,padx=2,pady=2,sticky='nsew')
                    continue
                date=dt.date(year,month,day)
                button=self.button(self.grid_frame,str(day),lambda d=date:self.choose(d),date==self.selected)
                button.grid(row=row,column=col,padx=2,pady=2,sticky='nsew');self.day_buttons[day]=button
