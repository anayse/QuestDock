"""Exercise virtual desktop positions without changing the host display settings."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from questdock.desktop_geometry import child_geometry, move_window, recover_window
from questdock.orb_art import edge_artwork
from questdock.premium import App
from questdock.settings_ui import SettingsUI


def window_at(x, y, width, height):
    window = Mock()
    window.winfo_x.return_value = x
    window.winfo_y.return_value = y
    window.winfo_width.return_value = width
    window.winfo_height.return_value = height
    return window


class MonitorLayoutTests(unittest.TestCase):
    def test_display_removal_recovers_modal_without_moving_visible_windows(self):
        modal=window_at(-890,150,480,780)
        visible=window_at(580,120,380,500)
        with patch('questdock.desktop_geometry.work_area',return_value=(0,28,1280,700)):
            recover_window(modal)
            recover_window(visible)
        modal.geometry.assert_called_once_with('480x672+0+28')
        visible.geometry.assert_not_called()

    def test_editor_and_settings_use_negative_origin_and_taskbar(self):
        owner = window_at(-120, -280, 380, 600)
        with patch('questdock.desktop_geometry.work_area', return_value=(-1280, -1024, 0, -48)):
            self.assertEqual(child_geometry(owner,480,600,30,100,(380,240)), '480x600+-480+-648')
            self.assertEqual(child_geometry(owner,720,560,0,0,(360,460)), '720x560+-720+-608')

    def test_drag_from_primary_to_upper_screen(self):
        panel = window_at(120, 100, 380, 600)
        event = SimpleNamespace(x_root=150, y_root=-100)
        with patch('questdock.desktop_geometry.work_area', return_value=(0,-1080,1920,-48)) as area:
            self.assertEqual(move_window(panel,(130,110,120,100),event), (140,-648))
            area.assert_called_once_with(panel,(150,-100))
            panel.geometry.assert_called_once_with('+140+-648')

    def test_panel_and_settings_can_follow_pointer_to_left_screen(self):
        root = window_at(100, 100, 380, 600)
        origin = (130,110,100,100)
        app = SimpleNamespace(root=root, settings={}, panel_drag=origin, settings_drag=origin)
        event = SimpleNamespace(x_root=-680, y_root=120)
        with patch('questdock.desktop_geometry.work_area', return_value=(-1280,0,0,1000)):
            App.drag(app,event)
            root.geometry.assert_called_once_with('+-710+110')
            root.geometry.reset_mock()
            root.winfo_width.return_value=720
            SettingsUI.move_settings_drag(app,event)
            root.geometry.assert_called_once_with('+-720+110')
            self.assertEqual(app.settings,dict(panel_x=-720,panel_y=110))

    def test_dialog_fits_small_work_area(self):
        owner=window_at(1500,900,380,600)
        with patch('questdock.desktop_geometry.work_area',return_value=(1280,28,1720,628)):
            self.assertEqual(child_geometry(owner,480,840,30,100,(380,240)), '428x588+1292+40')

    def test_resize_stays_inside_work_area(self):
        root=window_at(-950,100,380,600)
        app=SimpleNamespace(root=root,pressed=('resize',),settings={})
        with patch('questdock.premium.work_area',return_value=(-1280,0,0,1000)):
            App.drag(app,SimpleNamespace(x=1450,y=1100))
            root.geometry.assert_called_once_with('950x900')


class EdgeArtworkTests(unittest.TestCase):
    def test_hidden_pixels_never_extend_to_the_neighboring_screen(self):
        for size in (56,70,84,112):
            visible=size*16//56
            bounds={'left':(size-visible,0,size,size),'right':(0,0,visible,size),
                    'top':(0,size-visible,size,size),'bottom':(0,0,size,visible)}
            for edge,(left,top,right,bottom) in bounds.items():
                with self.subTest(size=size, edge=edge):
                    alpha=edge_artwork(size,size,10,edge).getchannel('A')
                    x0,y0,x1,y1=alpha.getbbox()
                    self.assertTrue(left<=x0<x1<=right and top<=y0<y1<=bottom)
                    self.assertTrue(any(0<a<255 for a in alpha.tobytes()))

    def test_zero_progress_has_no_fill_and_progress_advances_consistently(self):
        for edge in ('left','right','top','bottom'):
            x,y={'left':(48,38),'right':(8,38),'top':(17,48),'bottom':(17,8)}[edge]
            for level in (0,10,20):
                image=edge_artwork(56,56,level,edge)
                before=image.getpixel((x,y))
                after=image.getpixel((55-x,y) if edge in ('top','bottom') else (x,55-y))
                self.assertEqual(before[2]>200,level>0)
                self.assertEqual(after[2]>200,level==20)
