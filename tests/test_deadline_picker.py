import tkinter as tk
import unittest
import datetime as dt
from questdock.deadline_picker import DeadlinePicker
class PickerTests(unittest.TestCase):
    def test_optional_date_and_time_selection(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        picker=DeadlinePicker(root);picker.pack();root.update()
        self.assertEqual(picker.get(),'')
        picker.enabled.set(True);picker.sync();picker.open_calendar();root.update()
        picker.popup.choose(dt.date(2027,2,28))
        for var,value in zip(picker.parts,['23','59','58']):var.set(value)
        self.assertEqual(picker.get(),'2027-02-28 23:59:58')
        picker.enabled.set(False);picker.sync();self.assertEqual(picker.get(),'')
    def test_existing_deadline_is_preserved(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        picker=DeadlinePicker(root,'2027-01-01 01:02:03')
        self.assertEqual(picker.get(),'2027-01-01 01:02:03')
