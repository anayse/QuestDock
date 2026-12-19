import tkinter as tk
import unittest
from questdock.dark_combobox import DarkCombobox
class DropdownTests(unittest.TestCase):
    def test_inline_list_selection_and_close(self):
        root=tk.Tk();root.geometry('440x590');self.addCleanup(root.destroy)
        field=DarkCombobox(root,values=['每日','每周'],state='readonly');field.pack();root.update()
        field.open_list();root.update()
        self.assertIsInstance(field.popup,tk.Frame)
        self.assertEqual(field.popup.winfo_toplevel(),root)
        self.assertEqual(int(field.listing.cget('highlightthickness')),0)
        field.listing.selection_set(1);field.listing.event_generate('<Return>');root.update()
        self.assertEqual(field.get(),'每周');self.assertIsNone(field.popup)

    def test_keyboard_navigation_starts_at_selected_value(self):
        root=tk.Tk();root.geometry('440x590');self.addCleanup(root.destroy)
        field=DarkCombobox(root,values=['a','b','c','d'],state='readonly');field.pack();field.current(2);root.update()
        field.open_list();root.update()
        field.listing.event_generate('<Down>');field.listing.event_generate('<Return>');root.update()
        self.assertEqual(field.get(),'d')

    def test_switching_fields_replaces_list_and_keeps_field_visible(self):
        root=tk.Tk();root.geometry('360x260');self.addCleanup(root.destroy)
        year=DarkCombobox(root,values=list(range(1,10000)),state='readonly',width=6)
        month=DarkCombobox(root,values=list(range(1,13)),state='readonly',width=3)
        year.place(x=10,y=98);month.place(x=150,y=98);root.update()
        year.event_generate('<ButtonPress-1>',x=4,y=4);root.update()
        self.assertTrue(year.popup.winfo_ismapped())
        month.event_generate('<ButtonPress-1>',x=4,y=4);root.update()
        self.assertIsNone(year.popup)
        self.assertGreaterEqual(month.popup.winfo_y(),month.winfo_y()+month.winfo_height())
        self.assertLessEqual(month.popup.winfo_y()+month.popup.winfo_height(),root.winfo_height())
        month.listing.event_generate('<Escape>');root.update()
        self.assertIsNone(month.popup)
