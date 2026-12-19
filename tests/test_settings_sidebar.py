import tkinter as tk
from tests.test_desktop_shell import ShellTests


class SidebarTests(ShellTests):
    def test_desktop_settings_do_not_override_panel_opacity_or_lose_editor(self):
        a=self.a
        a.change_opacity(40)
        a.open_desktop_settings();a.root.update()
        a.type_settings();a.edit_type('每日任务');a.root.update()
        a.focus_search()
        self.assertTrue(a.show_settings)
        self.assertTrue(a.settings_surface.winfo_ismapped())
        a.close_settings();a.root.update()
        self.assertAlmostEqual(float(a.root.attributes('-alpha')),0.4,places=2)

    def test_header_drag_and_position_lock(self):
        a=self.a;a.open_settings();a.root.geometry('+100+100');a.root.update()
        header=a.settings_header
        def drag():
            x=header.winfo_rootx()+30;y=header.winfo_rooty()+20
            header.event_generate('<ButtonPress-1>',x=30,y=20,rootx=x,rooty=y)
            header.event_generate('<B1-Motion>',x=70,y=50,rootx=x+40,rooty=y+30)
            header.event_generate('<ButtonRelease-1>',x=70,y=50,rootx=x+40,rooty=y+30)
            a.root.update()
        a.settings['position_locked']=False
        drag()
        self.assertEqual((a.root.winfo_x(),a.root.winfo_y()),(140,130))
        a.toggle_position_lock();drag()
        self.assertEqual((a.root.winfo_x(),a.root.winfo_y()),(140,130))
        a.close_settings();a.root.update()
        self.assertEqual((a.root.winfo_x(),a.root.winfo_y()),(140,130))
        self.assertEqual(a.root.winfo_width(),380)

    def test_navigation_is_inline_and_restores_geometry(self):
        a=self.a
        a.toggle_panel();a.root.update()
        geometry=a.root.geometry()
        size=(a.settings['panel_width'],a.settings['panel_height'])
        a.open_settings();a.root.update()
        self.assertEqual(a.settings_page,'基础设置')
        for page in ('版本与自动更新','任务类型','基础设置'):
            a.settings_navigation[page].invoke();a.root.update()
            self.assertEqual(a.settings_page,page)
            self.assertIsNone(a.dialog)
            self.assertTrue(a.settings_surface.winfo_ismapped())
        self.assertEqual(size,(a.settings['panel_width'],a.settings['panel_height']))
        a.close_settings();a.root.update()
        self.assertEqual(a.root.geometry(),geometry)
        self.assertFalse(a.show_settings)

    def test_type_editor_stays_in_settings(self):
        a=self.a;a.open_settings('任务类型');a.root.update()
        a.edit_type('每日任务');a.root.update()
        self.assertIsNone(a.dialog)
        self.assertTrue(a.settings_right.winfo_ismapped())
        a.type_settings();a.root.update()
        self.assertEqual(a.settings_page,'任务类型')

    def test_restore_defaults_leaves_settings(self):
        a=self.a;a.open_settings();a.root.update()
        a.recover_display();a.root.update()
        self.assertFalse(a.show_settings)
        self.assertEqual(a.root.winfo_width(),380)
        self.assertEqual(a.root.winfo_height(),600)
