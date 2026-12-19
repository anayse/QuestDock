"""Combobox field with an in-window dropdown, avoiding native popup chrome."""
import tkinter as tk
from tkinter import ttk
from questdock.slim_scrollbar import SlimScrollbar


def _inside(widget, parent):
    while widget is not None:
        if widget is parent:return True
        widget=getattr(widget,'master',None)
    return False


def dismiss_other_popovers(widget):
    """Also called by controls that consume ButtonPress before it reaches the owner."""
    owner=widget.winfo_toplevel()
    field=getattr(owner,'_open_dropdown',None)
    calendar=getattr(owner,'_open_calendar',None)
    if field is not None and widget is not field and not _inside(widget,field.popup):
        field.close_list()
        if calendar is not None:calendar.focus_set()
    if calendar is not None and not _inside(widget,calendar):
        calendar.destroy()


class DarkCombobox(ttk.Combobox):
    def __init__(self,parent,**kwargs):
        super().__init__(parent,**kwargs)
        self.owner=self.winfo_toplevel()
        self.popup=None;self.outside=None;self.resize_binding=None;self.layout_job=None
        self.bind('<ButtonPress-1>',self.open_list)
        self.bind('<Down>',self.open_list)
        self.bind('<Alt-Down>',self.open_list)
        self.bind('<space>',self.open_list)
        self.bind('<Destroy>',lambda e:self.close_list() if e.widget is self else None)
    def close_list(self):
        if self.layout_job:
            self.after_cancel(self.layout_job);self.layout_job=None
        if self.resize_binding:
            self.owner.unbind('<Configure>',self.resize_binding);self.resize_binding=None
        if self.outside:
            self.owner.unbind('<ButtonPress-1>',self.outside);self.outside=None
        if getattr(self.owner,'_open_dropdown',None) is self:self.owner._open_dropdown=None
        if self.popup:self.popup.destroy();self.popup=None

    def resize_list(self,event):
        if self.popup and event.widget in (self,self.popup.master) and self.layout_job is None:
            self.layout_job=self.after_idle(self.place_list)

    def place_list(self):
        self.layout_job=None
        if not self.popup:return
        host=self.popup.master
        w,h=host.winfo_width(),host.winfo_height()
        width=min(max(110,self.winfo_width()),max(1,w-12))
        height=min(self.list_height,max(1,h-12))
        x=max(6,min(self.winfo_rootx()-host.winfo_rootx(),w-width-6))
        field_y=self.winfo_rooty()-host.winfo_rooty()
        y=field_y+self.winfo_height()+2
        above=field_y-8
        below=h-y-6
        if height>below and above>below:
            height=min(height,max(1,above))
            y=field_y-height-2
        else:
            height=min(height,max(1,below))
        y=max(6,min(y,h-height-6))
        self.popup.place(x=x,y=y,width=width,height=height)

    def open_list(self,e=None):
        if self.instate(['disabled']):return 'break'
        if self.popup:self.close_list();self.focus_set();return 'break'
        dismiss_other_popovers(self)
        owner=self.owner
        host=self.master
        while host.master is not None and not getattr(host,'_overlay_host',False) and host is not owner:host=host.master
        self.popup=tk.Frame(host,bg='#44405e',bd=0,padx=1,pady=1)
        listing=tk.Listbox(self.popup,bg='#191f2e',fg='#eef0fa',selectbackground='#383457',selectforeground='#eef0fa',bd=0,highlightthickness=0,selectborderwidth=0,relief='flat',exportselection=False,font=('Microsoft YaHei UI',10),activestyle='none')
        self.listing=listing
        bar=SlimScrollbar(self.popup,listing.yview);bar.pack(side='right',fill='y')
        listing.pack(side='left',fill='both',expand=True);listing.configure(yscrollcommand=bar.set)
        values=self.cget('values')
        if values:listing.insert('end',*values)
        index=self.current()
        if index>=0:listing.selection_set(index);listing.activate(index);listing.see(index)
        host.update_idletasks()
        row_height=max(1,listing.winfo_reqheight()//int(listing.cget('height')))
        self.list_height=min(max(30,len(values)*row_height+2),200)
        self.place_list();self.popup.lift();listing.focus_force()
        def choose(event=None):
            selection=listing.curselection()
            if selection:self.current(selection[0])
            self.close_list();self.focus_set()
            if selection:self.event_generate('<<ComboboxSelected>>')
            return 'break'
        listing.bind('<ButtonRelease-1>',choose);listing.bind('<Return>',choose)
        listing.bind('<Escape>',lambda e:(self.close_list(),self.focus_set(),'break')[-1])
        # Nested year/month lists share the calendar's outside-click handler.
        if getattr(owner,'_open_calendar',None) is None:
            self.outside=owner.bind('<ButtonPress-1>',lambda e:dismiss_other_popovers(e.widget),add='+')
        self.resize_binding=owner.bind('<Configure>',self.resize_list,add='+')
        owner._open_dropdown=self
        return 'break'
