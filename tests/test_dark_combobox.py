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
