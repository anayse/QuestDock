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

    def test_calendar_month_change_keeps_six_rows_visible(self):
        from questdock.date_picker import DatePicker
        root=tk.Tk();root.geometry('480x600');root.update();self.addCleanup(root.destroy)
        picker=DatePicker(root,dt.date(2021,2,1),lambda day:None);root.update()
        height=picker.winfo_height()
        picker.move(3);root.update()
        self.assertEqual(picker.winfo_height(),height)
        button=picker.day_buttons[31]
        self.assertLess(button.winfo_rooty()+button.winfo_height(),picker.winfo_rooty()+height)

    def test_compact_high_dpi_calendar_has_all_days_and_actions(self):
        from questdock.date_picker import DatePicker
        from questdock.flat_button import FlatButton
        for dpi in (96,144,192):
            with self.subTest(dpi=dpi):
                root=tk.Tk()
                original_scaling=root.tk.call('tk','scaling')
                try:
                    root.tk.call('tk','scaling',dpi/72)
                    root.geometry('360x460');root.update()
                    chosen=[]
                    picker=DatePicker(root,dt.date(2021,2,28),chosen.append)
                    root.update();picker.move(3);root.update()
                    actions={button.cget('text'):button for row in picker.winfo_children()
                             for button in row.winfo_children() if isinstance(button,FlatButton)}
                    x,y=picker.winfo_rootx(),picker.winfo_rooty()
                    for button in (*picker.day_buttons.values(),actions['选今天'],actions['取消']):
                        self.assertTrue(button.winfo_ismapped(),button.cget('text'))
                        self.assertGreaterEqual(button.winfo_rootx(),x)
                        self.assertLessEqual(button.winfo_rootx()+button.winfo_width(),x+picker.winfo_width())
                        self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),y+picker.winfo_height())
                    self.assertLess(picker.day_buttons[31].winfo_rooty()+picker.day_buttons[31].winfo_height(),
                                    actions['取消'].winfo_rooty())
                    picker.day_buttons[31].invoke()
                    self.assertEqual(chosen,[dt.date(2021,5,31)])
                finally:
                    root.tk.call('tk','scaling',original_scaling)
                    root.destroy()
