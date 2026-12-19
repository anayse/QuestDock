import tkinter as tk
import unittest
from questdock.dark_combobox import DarkCombobox
class DropdownTests(unittest.TestCase):
    def test_list_follows_resized_host_and_preserves_existing_bindings(self):
        root=tk.Tk();self.addCleanup(root.destroy)
        root.geometry('640x520')
        root.bind('<Configure>',lambda e:None)
        root.bind('<ButtonPress-1>',lambda e:None)
        original={key:root.bind(key).strip() for key in ('<Configure>','<ButtonPress-1>')}
        field=DarkCombobox(root,values=list(range(60)),width=5,state='readonly')
        field.place(relx=1,rely=1,x=-12,y=-12,anchor='se')
        field.current(40);root.update();field.open_list();root.update()
        root.geometry('300x180');root.update()
        popup=field.popup
        self.assertTrue(popup.winfo_ismapped())
        self.assertGreaterEqual(popup.winfo_x(),6)
        self.assertLessEqual(popup.winfo_x()+popup.winfo_width(),root.winfo_width()-6)
        self.assertGreaterEqual(popup.winfo_y(),6)
        self.assertLess(popup.winfo_y()+popup.winfo_height(),field.winfo_y())
        self.assertEqual(field.listing.curselection(),(40,))
        field.destroy();root.update()
        self.assertFalse(popup.winfo_exists())
        self.assertIsNone(root._open_dropdown)
        for key,binding in original.items():
            self.assertEqual(root.bind(key).strip(),binding)

    def test_click_on_a_flat_button_dismisses_list_and_still_invokes(self):
        from questdock.flat_button import FlatButton
        root=tk.Tk();self.addCleanup(root.destroy);root.geometry('400x400')
        field=DarkCombobox(root,values=['a','b'],state='readonly');field.pack()
        invoked=[]
        button=FlatButton(root,text='应用',command=lambda:invoked.append(1));button.pack(side='bottom')
        root.update();field.open_list();root.update()
        button.event_generate('<ButtonPress-1>',x=4,y=4)
        button.event_generate('<ButtonRelease-1>',x=4,y=4)
        self.assertIsNone(field.popup)
        self.assertEqual(invoked,[1])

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
