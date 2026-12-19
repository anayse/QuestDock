"""Update controls use disposable saves and never contact the network."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from questdock.update_ui import UpdateUI
from tests import test_desktop_shell


class InstallConfirmationTests(unittest.TestCase):
    def test_auto_offer_and_manual_install_each_need_one_confirmation(self):
        for automatic in (True,False):
            with self.subTest(automatic=automatic), tempfile.TemporaryDirectory() as tmp:
                a=UpdateUI()
                a.root=Mock()
                a.closing=False
                a.dialog=None
                a.save_error=False
                a.save=Mock()
                a.quit=Mock()
                a.confirm=Mock()
                a.update_ready=({'version':'2.0.0','sha256':'0'*64},Path(tmp)/'QuestDock.exe')
                with patch('questdock.update_ui.sys.frozen',True,create=True), patch('questdock.update_ui.subprocess') as process:
                    process.STARTUPINFO.return_value.dwFlags=0
                    process.STARTF_USESHOWWINDOW=1
                    if automatic:
                        a.offer_update()
                        a.offer_update()
                    else:a.install_ready_update()
                    a.confirm.assert_called_once()
                    process.Popen.assert_not_called()
                    a.quit.assert_not_called()
                    a.confirm.call_args.args[2]()
                    a.confirm.assert_called_once()
                    a.save.assert_called_once()
                    process.Popen.assert_called_once()
                    a.quit.assert_called_once()


class UpdateUITests(test_desktop_shell.ShellTests):
    def test_update_dialog_is_borderless(self):
        self.a.update_settings()
        self.a.root.update()
        self.assertIsNone(self.a.dialog)
        self.assertEqual(self.a.settings_page,'版本与自动更新')
        self.assertIsNone(self.a.root.grab_current())

    def test_automatic_update_respects_explicit_opt_out(self):
        self.a.settings['auto_update']=False
        self.a.check_updates=Mock()
        self.a.automatic_update()
        self.a.check_updates.assert_not_called()
        self.a.settings['auto_update']=True
        self.a.automatic_update()
        self.a.check_updates.assert_called_once_with(silent=True)

    def test_result_delivery_and_source_mode_install(self):
        a=self.a
        a.update_busy=True
        a.update_result.put(('ready',({'version':'1.1.0'},None)))
        a.poll_update(True)
        self.assertFalse(a.update_busy)
        self.assertIn('1.1.0',a.update_status.get())
        with patch('questdock.update_ui.subprocess.Popen') as launch:
            a.install_ready_update()
            launch.assert_not_called()
        self.assertIn('源码',a.update_status.get())

    def test_missing_repository_never_starts_worker(self):
        self.a.settings['update_repository']=''
        with patch('questdock.update_ui.threading.Thread') as worker:
            self.a.check_updates()
            worker.assert_not_called()
        self.assertFalse(self.a.update_busy)
