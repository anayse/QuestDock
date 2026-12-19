"""Windows-only test: python -m tests.verify_update_restart

Build two distinct, headless PyInstaller one-file clients. Exercise the real
installation handoff without networking, user data, or the uninstall registry.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from questdock.updater import download_release, select_release


ROOT = Path(__file__).resolve().parents[1]
PROBE = r'''
import json, os, sys, traceback
from pathlib import Path
from types import SimpleNamespace

base = Path(os.environ["QUESTDOCK_TEST_HOME"])
try:
    from questdock.app import DATA
    from questdock.launcher import acquire_lock
    if DATA != base / 'profile' / 'QuestDock' / 'save.json':
        raise ValueError("Profile is not isolated")
    if Path(sys.executable) != base / 'install' / 'QuestDock.exe':
        raise ValueError("Wrong target")
    with acquire_lock(DATA.with_name('instance.lock')):
        if OLD:
            from questdock.update_ui import UpdateUI
            class Client(UpdateUI):
                root = SimpleNamespace(state=lambda: 'normal')
                closing = False
                dialog = None
                save_error = False
                confirmed = False
                def confirm(self, title, description, action):
                    if self.confirmed:
                        raise RuntimeError("Duplicate installation prompt")
                    self.confirmed = True
                    action()
                def save(self):
                    DATA.write_text('isolated save', encoding='utf-8')
                def quit(self):
                    pass
                def toast(self, text):
                    raise RuntimeError(text)

            release = json.loads((base / 'release.json').read_text(encoding='utf-8'))
            client = Client()
            client.update_ready = (release, Path(release['source']))
            client.offer_update()
        else:
            result = {
                'save': DATA.read_text(encoding='utf-8'),
                'cwd': str(Path.cwd()),
                'executable': sys.executable,
            }
            marker = base / 'result.tmp'
            marker.write_text(json.dumps(result), encoding='utf-8')
            marker.replace(base / 'started.json')
except Exception:
    (base / 'failure.txt').write_text(traceback.format_exc(), encoding='utf-8')
    sys.exit(1)
'''


@unittest.skipUnless(os.name == 'nt', 'Windows updater')
class RestartTest(unittest.TestCase):
    def test_two_onefile_builds(self):
        with tempfile.TemporaryDirectory(prefix='QuestDock QA 更新 ') as folder:
            base = Path(folder)
            env = dict(os.environ, QUESTDOCK_TEST_HOME=folder, APPDATA=str(base / 'profile'),
                       LOCALAPPDATA=str(base / 'local'), TEMP=folder, TMP=folder)
            (base / 'profile' / 'QuestDock').mkdir(parents=True)
            (base / 'local').mkdir()
            (base / 'install').mkdir()
            script = ROOT / 'questdock' / 'resources' / 'update_install.ps1'
            for name in ('previous', 'next'):
                entry = base / (name + '.py')
                entry.write_text(f"OLD = {name == 'previous'}\n" + PROBE, encoding='utf-8')
                build = subprocess.run([
                    sys.executable, '-m', 'PyInstaller', '--onefile', '--windowed',
                    '--log-level', 'WARN', '--paths', str(ROOT),
                    '--exclude-module', 'questdock.premium', '--exclude-module', 'questdock.system_tray',
                    '--add-data', str(script) + ';questdock/resources', str(entry),
                ], cwd=base, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                   timeout=180, text=True, errors='replace')
                self.assertEqual(build.returncode, 0, build.stdout[-2500:])
            target = base / 'install' / 'QuestDock.exe'
            (base / 'dist' / 'previous.exe').replace(target)
            old = target.read_bytes()
            new = (base / 'dist' / 'next.exe').read_bytes()
            self.assertNotEqual(old, new)
            tag = 'v2.0.0'
            asset = dict(name='QuestDock-update.bin', size=len(new),
                         digest='sha256:' + hashlib.sha256(new).hexdigest(),
                         browser_download_url=f'https://github.com/example/QuestDock/releases/download/{tag}/QuestDock-update.bin')
            info = select_release(dict(tag_name=tag, assets=[asset]), 'example/QuestDock', current='1.0.0')
            source = download_release(info, base / 'profile' / 'QuestDock' / 'updates',
                                      opener=lambda *args, **kwargs: io.BytesIO(new))
            # Omit a numeric release version to bypass the Windows registry branch.
            info.update(version='test', source=str(source))
            (base / 'release.json').write_text(json.dumps(info), encoding='utf-8')
            process = subprocess.run([str(target)], cwd=base, env=env, timeout=45)
            marker = base / 'started.json'
            errors = [base / 'failure.txt', source.with_name('update-error.log')]
            end = time.monotonic() + 45
            while not marker.exists() and not any(p.exists() for p in errors) and time.monotonic() < end:
                time.sleep(.1)
            for path in errors:
                if path.exists():
                    self.fail(path.read_text(encoding='utf-8-sig'))
            self.assertEqual(process.returncode, 0)
            self.assertTrue(marker.exists(), 'Updated client did not restart')
            self.assertEqual(json.loads(marker.read_text(encoding='utf-8')),
                             dict(save='isolated save', cwd=str(target.parent), executable=str(target)))
            self.assertEqual(target.read_bytes(), new)
            self.assertEqual(target.with_name('QuestDock.previous.exe').read_bytes(), old)
            # Wait for the second one-file loader to finish releasing the EXE.
            while True:
                try:
                    target.unlink()
                    break
                except PermissionError:
                    if time.monotonic() >= end:
                        raise
                    time.sleep(.1)


if __name__ == '__main__':
    unittest.main()
