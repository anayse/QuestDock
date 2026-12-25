"""Update controls use disposable saves and never contact the network."""
import queue
import tempfile
import unittest
from urllib.error import HTTPError
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import Mock,patch
from questdock.update_ui import UpdateUI
from tests import test_desktop_shell


class UpdateProgressTests(unittest.TestCase):
    def setUp(self):
        self.a=UpdateUI()
        self.a.update_result=queue.Queue()
        self.a.update_status=Mock()
        self.a.root=Mock()
        self.a.toast=Mock()
        self.a.closing=False
        self.a.update_busy=True
        self.a.update_ready=None
        for i in range(100):
            self.a.update_result.put(('progress',f'{i}%'))

    def test_paints_only_latest_progress(self):
        self.a.poll_update(False)
        self.a.update_status.set.assert_called_once_with('99%')
        self.assertTrue(self.a.update_busy)
        self.a.root.after.assert_called_once()

    def test_download_denial_is_not_reported_as_api_quota(self):
        a=self.a
        a.settings={}
        a.update_busy=False
        denied=HTTPError('https://github.com/',403,'denied',{},None)
        with patch('questdock.update_ui.threading.Thread',
                   side_effect=lambda **kw:SimpleNamespace(start=kw['target'])), \
             patch('questdock.update_ui.check_release',return_value={'version':'2.0.0'}), \
             patch('questdock.update_ui.download_release',side_effect=denied):
            a.check_updates()
            a.poll_update(False)
        message=a.update_status.set.call_args.args[0]
        self.assertIn('下载更新失败',message)
        self.assertIn('拒绝',message)
        self.assertNotIn('受限',message)
        self.assertIsNone(a.update_ready)

    def test_ready_does_not_wait_for_progress_backlog(self):
        ready=({'version':'2.0.0'},Path('QuestDock.exe'))
        self.a.update_result.put(('ready',ready))
        self.a.poll_update(False)
        self.assertFalse(self.a.update_busy)
        self.assertEqual(self.a.update_ready,ready)
        self.a.root.after.assert_called_once_with(500,self.a.offer_update)

    def test_error_after_progress_never_offers_install(self):
        self.a.update_result.put(('error','网络中断'))
        self.a.poll_update(False)
        self.assertFalse(self.a.update_busy)
        self.a.update_status.set.assert_called_once_with('网络中断')
        self.a.root.after.assert_not_called()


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
