"""Release contents remain complete without invoking PyInstaller in this test."""
import contextlib
import hashlib
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from tools import release, verify_published
from installer.setup_launcher import PAYLOAD_FILES


class ReleaseContentsTests(unittest.TestCase):
    def test_live_download_is_checked_only_for_matching_release_assets(self):
        tag='v'+release.VERSION
        repo='example/QuestDock'
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            assets=[]
            for name in ('QuestDock-Setup.exe',f'QuestDock-{tag}-Windows.zip','QuestDock-update.bin','SHA256SUMS.txt'):
                body=b'MZ'+name.encode()
                (folder/name).write_bytes(body)
                assets.append(dict(name=name,state='uploaded',size=len(body),
                    digest='sha256:'+hashlib.sha256(body).hexdigest(),
                    browser_download_url=f'https://github.com/{repo}/releases/download/{tag}/{name}'))
            data=dict(tag_name=tag,assets=assets)
            with patch.object(verify_published,'download_release',return_value=folder/'QuestDock-update.bin') as download:
                with contextlib.redirect_stdout(io.StringIO()):
                    verify_published.verify(data,repo,folder)
                self.assertEqual(download.call_args.args[0]['url'],assets[2]['browser_download_url'])
                assets[0]['digest']='sha256:'+'0'*64
                with self.assertRaises(ValueError):verify_published.verify(data,repo,folder)
                with self.assertRaises(ValueError):verify_published.verify(dict(data,tag_name='v0.0.0'),repo,folder)
                download.assert_called_once()

    def test_license_and_language_navigation_files_are_distributed(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as tmp:
            root=Path(tmp).resolve()
            for folder in ('tools','build','dist','installer','docs'):(root/folder).mkdir()
            for name in ('README.md','README.en.md','CHANGELOG.md','LICENSE','NOTICE'):
                (root/name).write_text(name,encoding='utf-8')
            for name in ('install.ps1','install_paths.ps1','uninstall.ps1'):
                (root/'installer'/name).write_text(name,encoding='utf-8')
            (root/'docs'/'USER_GUIDE.md').write_text('Guide',encoding='utf-8')
            def fake_build(command,**kwargs):
                name=command[command.index('--name')+1]
                (root/'dist'/(name+'.exe')).write_bytes(b'MZ'+name.encode())
            with patch.object(release,'__file__',str(root/'tools'/'release.py')),patch.object(release.subprocess,'run',side_effect=fake_build),patch.object(release.sys,'argv',['release']),contextlib.redirect_stdout(io.StringIO()):
                release.main()
            target=root/'releases'/('v'+release.VERSION)
            with zipfile.ZipFile(target/('QuestDock-v'+release.VERSION+'-Windows.zip')) as archive:
                for name in ('README.md','README.en.md','LICENSE','NOTICE','docs/USER_GUIDE.md'):
                    self.assertIn(name,archive.namelist())
                self.assertNotIn('QuestDock.exe',archive.namelist())
            with zipfile.ZipFile(root/'build'/'setup-payload.zip') as archive:
                self.assertEqual(set(archive.namelist()),PAYLOAD_FILES)
                self.assertEqual(archive.read('LICENSE'),b'LICENSE')
