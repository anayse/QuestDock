import tkinter as tk
import unittest
import datetime as dt
from questdock.deadline_picker import DeadlinePicker
from questdock.dark_combobox import DarkCombobox
from questdock.date_picker import DatePicker
from questdock.flat_button import FlatButton


def selectors(picker):
    return [c for row in picker.winfo_children() for c in row.winfo_children() if isinstance(c,DarkCombobox)]


class PickerTests(unittest.TestCase):
    def test_opening_popovers_keeps_owner_mapped_and_uses_dark_surfaces(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        root.overrideredirect(True)
        root.configure(bg='#141925');root.geometry('480x600')
        deadline=DeadlinePicker(root,'2026-12-05 01:02:03');deadline.pack();root.update()
        unmaps=[]
        root.bind('<Unmap>',lambda e:unmaps.append(e.widget) if e.widget is root else None)
        for _ in range(3):
            deadline.open_calendar();root.update()
            calendar=deadline.popup
            year,_=selectors(calendar)
            year.open_list();root.update()
            self.assertEqual(calendar.cget('highlightbackground'),calendar.cget('highlightcolor'))
            for widget in (calendar,year.popup,year.listing):
                self.assertIs(widget.winfo_toplevel(),root)
                self.assertTrue(widget.winfo_ismapped())
                self.assertLess(max(root.winfo_rgb(widget.cget('background'))), 0x8000)
            calendar.destroy();root.update()
            self.assertIsNone(root._open_dropdown)
        self.assertTrue(root.winfo_ismapped())
        self.assertEqual(unmaps,[])

    def test_switching_between_calendar_time_and_nested_selectors(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('620x640')
        deadline=DeadlinePicker(root,'2026-12-05 01:02:03');deadline.pack();root.update()
        hour=deadline.controls[0]
        hour.open_list();root.update()
        deadline.open_calendar();root.update()
        self.assertIsNone(hour.popup)
        calendar=deadline.popup
        year,month=selectors(calendar)
        year.open_list();root.update()
        month.event_generate('<ButtonPress-1>',x=4,y=4);root.update()
        self.assertIsNone(year.popup)
        self.assertTrue(month.popup.winfo_ismapped())
        self.assertTrue(calendar.winfo_ismapped())
        hour.event_generate('<ButtonPress-1>',x=4,y=4);root.update()
        self.assertFalse(calendar.winfo_exists())
        self.assertIsNone(month.popup)
        self.assertTrue(hour.popup.winfo_ismapped())
        deadline.date_button.event_generate('<ButtonPress-1>',x=4,y=4)
        deadline.date_button.event_generate('<ButtonRelease-1>',x=4,y=4);root.update()
        self.assertIsNone(hour.popup)
        self.assertTrue(deadline.popup.winfo_ismapped())
        day=deadline.popup.day_buttons[21]
        day.event_generate('<ButtonPress-1>',x=4,y=4)
        day.event_generate('<ButtonRelease-1>',x=4,y=4);root.update()
        self.assertEqual(deadline.get(),'2026-12-21 01:02:03')
        self.assertIsNone(root._open_calendar)
        self.assertIsNone(root._open_dropdown)

    def test_escape_closes_one_layer_and_removes_only_its_bindings(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('480x620');root.update()
        escaped=[]
        root.bind('<Escape>',lambda e:escaped.append(1))
        original={key:root.bind(key).strip() for key in ('<ButtonPress-1>','<Configure>','<Escape>')}
        calendar=DatePicker(root,dt.date(2026,6,1),lambda day:None);root.update()
        year,_=selectors(calendar)
        year.open_list();root.update()
        year.listing.event_generate('<Escape>');root.update()
        self.assertTrue(calendar.winfo_ismapped())
        self.assertIsNone(year.popup)
        year.event_generate('<Escape>');root.update()
        self.assertFalse(calendar.winfo_exists())
        self.assertEqual(escaped,[])
        for key,binding in original.items():
            self.assertEqual(root.bind(key).strip(),binding)

    def test_shrinking_owner_repositions_open_calendar_and_nested_list(self):
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('760x750')
        anchor=FlatButton(root,text='2026-06-01')
        anchor.place(relx=1,rely=1,x=-12,y=-12,anchor='se');root.update()
        calendar=DatePicker(root,dt.date(2026,6,1),lambda day:None,anchor=anchor);root.update()
        _,month=selectors(calendar)
        month.open_list();root.update()
        root.geometry('360x460');root.update()
        for popup,host in ((calendar,root),(month.popup,calendar)):
            self.assertTrue(popup.winfo_ismapped())
            self.assertGreaterEqual(popup.winfo_x(),0)
            self.assertGreaterEqual(popup.winfo_y(),0)
            self.assertLessEqual(popup.winfo_x()+popup.winfo_width(),host.winfo_width())
            self.assertLessEqual(popup.winfo_y()+popup.winfo_height(),host.winfo_height())
        self.assertEqual(month.listing.curselection(),(5,))
        root.event_generate('<ButtonPress-1>',x=1,y=1);root.update()
        self.assertFalse(calendar.winfo_exists())
        self.assertIsNone(root._open_dropdown)
        self.assertIsNone(root._open_calendar)
        self.assertFalse(root.bind('<Configure>').strip())
        self.assertFalse(root.bind('<ButtonPress-1>').strip())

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
        root=tk.Tk();root.geometry('480x600');root.update();self.addCleanup(root.destroy)
        picker=DatePicker(root,dt.date(2021,2,1),lambda day:None);root.update()
        height=picker.winfo_height()
        picker.move(3);root.update()
        self.assertEqual(picker.winfo_height(),height)
        button=picker.day_buttons[31]
        self.assertLess(button.winfo_rooty()+button.winfo_height(),picker.winfo_rooty()+height)

    def test_compact_high_dpi_calendar_has_all_days_and_actions(self):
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
