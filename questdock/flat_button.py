"""Flat button feedback without native sunken relief or palette changes."""
import tkinter as tk
from questdock.dark_combobox import dismiss_other_popovers

class FlatButton(tk.Button):
    def __init__(self,parent,**kwargs):
        background=kwargs.get('bg','#191f2e');foreground=kwargs.get('fg','#eef0fa')
        kwargs.setdefault('activebackground','#30364b')
        kwargs.setdefault('activeforeground',foreground)
        kwargs.update(relief='flat',overrelief='flat',bd=0,highlightthickness=0)
        super().__init__(parent,**kwargs)
        self._down=False;self._base=background;self._foreground=foreground
        self.bind('<Enter>',self._enter)
        self.bind('<Leave>',self._leave)
        self.bind('<ButtonPress-1>',self._press)
        self.bind('<ButtonRelease-1>',self._release)
        self.bind('<KeyPress-space>',self._key_press)
        self.bind('<KeyRelease-space>',self._key_release)
    def configure(self,cnf=None,**kwargs):
        options=dict(cnf) if isinstance(cnf,dict) else {}
        options.update(kwargs)
        if 'bg' in options or 'background' in options:
            self._base=options.get('bg',options.get('background'))
        return super().configure(cnf,**kwargs)
    config=configure

    def _key_press(self,e):
        if not self._down:self._press(e)
        return 'break'
    def _key_release(self,e):
        invoke=self._down;self._down=False;super().configure(bg=self._base)
        if invoke and str(self.cget('state'))!='disabled':self.invoke()
        return 'break'
    def _enter(self,e=None):
        if str(self.cget('state'))!='disabled':super().configure(bg=self.cget('activebackground'))
    def _leave(self,e=None):super().configure(bg=self._base)
    def _press(self,e):
        if str(self.cget('state'))!='disabled':
            dismiss_other_popovers(self)
            self._down=True;super().configure(bg=self.cget('activebackground'))
        return 'break'
    def _release(self,e):
        invoke=self._down and 0<=e.x<self.winfo_width() and 0<=e.y<self.winfo_height()
        self._down=False;super().configure(bg=self._base)
        if invoke and str(self.cget('state'))!='disabled':self.invoke()
        return 'break'
