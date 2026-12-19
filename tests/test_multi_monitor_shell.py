"""Deterministic monitor layouts. No actual windows, displays or user profile."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from questdock.desktop_shell import DesktopShell


PRIMARY = (0, 0, 1600, 860)
LEFT = (-1440, -120, 0, 820)
ABOVE = (0, -900, 1600, -40)


def synthetic_area(root, point=None):
    if point is not None:
        x, y = point
        if x < 0:
            return LEFT
        if y < 0:
            return ABOVE
    return PRIMARY


def pointer(x, y):
    return SimpleNamespace(x_root=x, y_root=y)


class Clock:
    def tick(self):
        self.ticks += 1


class Shell(DesktopShell, Clock):
    pass


class MonitorShellTests(unittest.TestCase):
    def setUp(self):
        lookup = patch('questdock.desktop_shell.work_area', side_effect=synthetic_area)
        self.area = lookup.start()
        self.addCleanup(lookup.stop)

    def shell(self, **settings):
        shell = Shell()
        shell.ticks = 0
        shell.settings = dict(desktop_layout_version=2, **settings)
        shell.root = Mock()
        shell.save = Mock()
        shell.quit = Mock()
        shell.paint_ball = Mock()
        shell.show_settings = False
        with (patch('questdock.desktop_shell.tk.Toplevel'),
              patch('questdock.desktop_shell.tk.Canvas'),
              patch('questdock.desktop_shell.tk.Menu'),
              patch('questdock.desktop_shell.LayeredOrb')):
            shell.create_ball()
        shell.refresh_orb_surface = Mock()
        return shell

    def test_startup_and_initial_panel_on_negative_screen(self):
        a = self.shell(ball_x=-56, ball_y=-90, dock_side='right')
        a.ball.geometry.assert_called_once_with('56x56+-56+-90')
        a.place_panel()
        a.root.geometry.assert_called_once_with('380x600+-444+-90')
        self.assertEqual(a.area, LEFT)

    def test_drag_resolves_pointer_once_per_frame_and_on_final_release(self):
        a = self.shell(ball_x=100, ball_y=200)
        a.ball_press(pointer(110, 210))
        self.area.reset_mock()
        for x in range(90, -700, -1):
            a.ball_drag(pointer(x, 280))
        self.area.assert_not_called()
        a.flush_ball_move()
        self.area.assert_called_once_with(a.root, (-699, 280))
        self.assertEqual(a.ball_anchor, (-709, 270))
        # Last release is on a third display with its taskbar at the bottom.
        a.ball_release(pointer(400, -12))
        self.assertEqual(a.area, ABOVE)
        self.assertEqual(a.dock_side, 'bottom')
        self.assertEqual(a.ball_anchor, (390, -96))
        self.assertEqual(a.settings['ball_y'], -96)
        a.hide_ball()
        a.ball.geometry.assert_called_with('+390+-56')
        a.reveal_ball()
        self.assertEqual(a.ball_anchor, (390, -96))
        a.save.assert_called_once()

    def test_saved_panel_does_not_move_orb_to_another_monitor(self):
        a = self.shell(ball_x=-56, ball_y=300, dock_side='right',
                       panel_x=1530, panel_y=700)
        a.hide_ball()
        a.ball.geometry.assert_called_with('+-16+300')
        a.place_panel()
        a.root.geometry.assert_called_once_with('380x600+1220+228')
        self.assertEqual(a.area, LEFT)
        a.reveal_ball()
        a.ball.geometry.assert_called_with('+-56+300')
        self.assertEqual(a.area, LEFT)

    def test_disconnect_recovers_hidden_orb_and_locked_panel(self):
        a = self.shell(ball_x=-1440, ball_y=-120, dock_side='left',
                       panel_x=-900, panel_y=-70, panel_height=1000, position_locked=True)
        a.hide_ball()
        a.ball.geometry.assert_called_with('+-1480+-120')
        self.area.side_effect = None
        self.area.return_value = PRIMARY
        a.tick()
        self.assertEqual(a.ticks, 1)
        self.assertEqual(a.ball_anchor, (0, 0))
        a.ball.geometry.assert_called_with('+-40+0')
        a.reveal_ball()
        a.ball.geometry.assert_called_with('+0+0')
        a.restore_panel_position()
        a.root.geometry.assert_called_once_with('380x814+0+0')
        self.assertEqual((a.settings['panel_x'], a.settings['panel_y']), (0, 0))
        self.assertTrue(a.settings['position_locked'])

    def test_taskbar_change_is_respected_on_next_reveal(self):
        a = self.shell(ball_x=1544, ball_y=400, dock_side='right')
        a.hide_ball()
        a.ball.geometry.assert_called_with('+1584+400')
        self.area.side_effect = None
        self.area.return_value = (0, 0, 1540, 900)
        a.reveal_ball()
        self.assertEqual(a.ball_anchor, (1484, 400))
        a.ball.geometry.assert_called_with('+1484+400')

    def test_open_panel_is_recovered_after_its_display_disappears(self):
        a = self.shell(ball_x=900, ball_y=300, panel_x=260, panel_y=-620)
        a.root.state.return_value = 'normal'
        a.root.winfo_x.return_value = 260
        a.root.winfo_y.return_value = -620
        a.tick()
        a.root.geometry.assert_not_called()
        self.area.side_effect = None
        self.area.return_value = PRIMARY
        a.tick()
        a.root.geometry.assert_called_once_with('380x600+260+0')
        self.assertEqual(a.ball_anchor, (900, 300))
