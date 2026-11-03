"""Dark rectangular fields without themed bevel corners."""
import tkinter as tk
class FlatEntry(tk.Entry):
    def __init__(self,parent,**kwargs):
        kwargs.setdefault('font',('Microsoft YaHei UI',10))
        super().__init__(parent,bg='#191f2e',fg='#eef0fa',insertbackground='#ac9cff',selectbackground='#383457',selectforeground='#eef0fa',relief='flat',bd=0,highlightthickness=1,highlightbackground='#292f42',highlightcolor='#ac9cff',**kwargs)
        self.bind('<Control-a>',lambda e:(self.selection_range(0,'end'),'break')[-1])
    def pack(self,*args,**kwargs):
        kwargs.setdefault('ipady',8)
        return super().pack(*args,**kwargs)
