"""Combobox field with an in-window dropdown, avoiding native popup chrome."""
import tkinter as tk
from tkinter import ttk
from questdock.slim_scrollbar import SlimScrollbar

class DarkCombobox(ttk.Combobox):
    def __init__(self,parent,**kwargs):
        super().__init__(parent,**kwargs)
        self.popup=None;self.outside=None
        self.bind('<ButtonPress-1>',self.open_list)
        self.bind('<Down>',self.open_list)
        self.bind('<Alt-Down>',self.open_list)
        self.bind('<space>',self.open_list)
        self.bind('<Destroy>',lambda e:self.close_list() if e.widget is self else None)
    def close_list(self):
        if self.outside:
            owner=self.winfo_toplevel()
            owner.unbind('<ButtonPress-1>',self.outside);self.outside=None
            if getattr(owner,'_open_dropdown',None) is self:owner._open_dropdown=None
        if self.popup:self.popup.destroy();self.popup=None
    def open_list(self,e=None):
        if self.instate(['disabled']):return 'break'
        if self.popup:self.close_list();return 'break'
        # The field consumes ButtonPress, so a previous field's outside-click
        # binding would never see a direct switch between two dropdowns.
        owner=self.winfo_toplevel()
        previous=getattr(owner,'_open_dropdown',None)
        if previous is not None:previous.close_list()
        host=self.master
        while host.master is not None and not getattr(host,'_overlay_host',False) and host is not self.winfo_toplevel():host=host.master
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
        height=min(max(30,len(values)*row_height+2),200,max(30,host.winfo_height()-12))
        width=min(max(110,self.winfo_width()),host.winfo_width()-12)
        x=max(6,min(self.winfo_rootx()-host.winfo_rootx(),host.winfo_width()-width-6))
        field_y=self.winfo_rooty()-host.winfo_rooty()
        y=field_y+self.winfo_height()+2
        above=field_y-8
        below=host.winfo_height()-y-6
        if height>below and above>below:
            height=min(height,max(1,above))
            y=field_y-height-2
        else:
            height=min(height,max(1,below))
        self.popup.place(x=x,y=y,width=width,height=height);self.popup.lift();listing.focus_force()
        def choose(event=None):
            selection=listing.curselection()
            if selection:self.current(selection[0]);self.event_generate('<<ComboboxSelected>>')
            self.close_list();self.focus_set();return 'break'
        listing.bind('<ButtonRelease-1>',choose);listing.bind('<Return>',choose)
        listing.bind('<Escape>',lambda e:(self.close_list(),self.focus_set(),'break')[-1])
        def outside(event):
            node=event.widget
            while node is not None:
                if node is self.popup or node is self:return
                node=getattr(node,'master',None)
            self.close_list()
        self.outside=owner.bind('<ButtonPress-1>',outside,add='+')
        owner._open_dropdown=self
        return 'break'
