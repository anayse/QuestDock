import tkinter as tk
import unittest
from types import SimpleNamespace
from questdock.flat_button import FlatButton
class ButtonTests(unittest.TestCase):
    def test_press_keeps_flat_and_cancel_does_not_invoke(self):
        root=tk.Tk();self.addCleanup(root.destroy);calls=[]
        button=FlatButton(root,text='锁定位置',command=lambda:calls.append(1));button.pack();root.update()
        button.event_generate('<ButtonPress-1>',x=4,y=4);root.update()
        self.assertEqual(button.cget('relief'),'flat')
        self.assertEqual(button.cget('bg'),'#30364b')
        button.event_generate('<ButtonRelease-1>',x=-4,y=-4)
        self.assertEqual(calls,[])
        button.event_generate('<ButtonPress-1>',x=4,y=4)
        button.event_generate('<ButtonRelease-1>',x=4,y=4)
        self.assertEqual(calls,[1]);self.assertEqual(button.cget('bg'),'#191f2e')

    def test_changed_background_survives_hover_and_click(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        button=FlatButton(root,text='settings');button.pack();root.update()
        button.configure(bg='#29283f')
        button.event_generate('<Enter>');button.event_generate('<Leave>')
        self.assertEqual(button.cget('bg'),'#29283f')
        button.event_generate('<ButtonPress-1>',x=4,y=4)
        button.event_generate('<ButtonRelease-1>',x=4,y=4)
        self.assertEqual(button.cget('bg'),'#29283f')
