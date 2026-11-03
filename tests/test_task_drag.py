from tests.test_premium import DesktopTests
from types import SimpleNamespace
class DragTests(DesktopTests):
    def test_long_press_preview_and_drop(self):
        a=self.a;a.toggle_panel();a.root.update();a.draw()
        rows=a.get_rows();source=rows[0];target=rows[1]
        e=SimpleNamespace(x=180,y=a.content_top+35,x_root=180,y_root=300)
        a.press(e)
        self.assertFalse(a.task_drag['active'])
        a.root.after_cancel(a.task_drag_job);a.task_drag_job=None;a.start_task_drag()
        self.assertTrue(a.canvas.find_withtag('drag-preview'))
        e.y=a.content_top+170;a.drag(e);a.release(e)
        self.assertLess(a.get_rows().index(target),a.get_rows().index(source))
        self.assertIsNone(a.task_drag_job)
        self.assertFalse(a.canvas.find_withtag('drag-preview'))
    def test_short_press_does_not_reorder(self):
        a=self.a;a.toggle_panel();a.root.update();a.draw();before=list(a.data['tasks'])
        e=SimpleNamespace(x=180,y=a.content_top+35,x_root=180,y_root=300)
        a.press(e);a.release(e)
        self.assertEqual(a.data['tasks'],before);self.assertIsNone(a.task_drag_job)
