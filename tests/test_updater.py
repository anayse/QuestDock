import hashlib
import http.client
import io
import json
import ssl
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import Mock, call, patch
from questdock.updater import repository,version_tuple,select_release,download_release,check_release
from questdock.version import VERSION


class UpdateTests(unittest.TestCase):
    def release(self,tag=None,body=b'MZtest application'):
        if tag is None:tag='v'+str(version_tuple(VERSION)[0]+1)+'.0.0'
        name='QuestDock-update.bin' if version_tuple(tag)>=(1,2,0) else 'QuestDock.exe'
        return dict(tag_name=tag,draft=False,prerelease=False,assets=[dict(name=name,size=len(body),digest='sha256:'+hashlib.sha256(body).hexdigest(),browser_download_url='https://github.com/anayse/QuestDock/releases/download/'+tag+'/'+name)])

    def test_installer_is_never_used_as_runtime(self):
        data=self.release();data['assets'][0]['name']='QuestDock-Setup.exe'
        with self.assertRaises(ValueError):select_release(data,'anayse/QuestDock')
        data['assets'][0]['name']='QuestDock.exe'
        with self.assertRaises(ValueError):select_release(data,'anayse/QuestDock')

    def test_semantic_versions_and_repository_validation(self):
        self.assertEqual(version_tuple('V1.0'),(1,0,0))
        self.assertGreater(version_tuple('1.10.0'),version_tuple('1.9.9'))
        self.assertEqual(repository('https://github.com/anayse/QuestDock.git'),'anayse/QuestDock')
        for value in ('https://evil.example/a/b','../bad','a/..','a/b?token=secret'):
            with self.assertRaises(ValueError):repository(value)

    def test_older_current_and_prerelease_are_ignored(self):
        for tag in ('v0.9.0','v1.0','v1.0.0','v'+VERSION):
            self.assertIsNone(select_release(self.release(tag),'anayse/QuestDock'))
        release=self.release();release['prerelease']=True
        self.assertIsNone(select_release(release,'anayse/QuestDock'))

    def test_unknown_source_missing_digest_and_oversize_are_rejected(self):
        for field,value in [('digest',None),('size',999999999),('browser_download_url','https://evil.example/file.exe')]:
            data=self.release();data['assets'][0][field]=value
            with self.assertRaises(ValueError):select_release(data,'anayse/QuestDock')

    @patch('questdock.updater.time.sleep',return_value=None)
    def test_verified_download_and_failure_do_not_replace_cached_exe(self, sleep):
        good=b'MZtest application'
        release=select_release(self.release(body=good),'anayse/QuestDock')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            path=download_release(release,folder,opener=lambda *a,**kw:io.BytesIO(good))
            self.assertEqual(path.read_bytes(),good)
            for bad in (b'MZwrong same size!',b'MZtoo big'*100,b''):
                with self.assertRaises(ValueError):download_release(release,folder,opener=lambda *a,**kw:io.BytesIO(bad))
                self.assertEqual(path.read_bytes(),good)
                self.assertFalse((path.parent/'QuestDock.download').exists())

    @patch('questdock.updater.time.sleep')
    def test_retry_uses_same_github_asset_and_continues_at_verified_range(self,sleep):
        body=b'MZabcdefgh'
        data=self.release(body=body)
        data['assets'][0].update(id=123,url='https://example.invalid/other')
        release=select_release(data,'anayse/QuestDock')
        tail=io.BytesIO(body[4:])
        tail.status=206
        tail.headers={'Content-Range':'bytes 4-9/10'}
        opener=Mock(side_effect=[io.BytesIO(body[:4]),tail])
        with tempfile.TemporaryDirectory() as folder:
            result=download_release(release,folder,opener)
            self.assertEqual(result.read_bytes(),body)
        self.assertEqual(opener.call_args_list[0].args[0].full_url,release['url'])
        retry=opener.call_args_list[1].args[0]
        self.assertEqual(retry.full_url,'https://api.github.com/repos/anayse/QuestDock/releases/assets/123')
        self.assertEqual(retry.get_header('Accept'),'application/octet-stream')
        self.assertEqual(retry.get_header('Range'),'bytes=4-')

    @patch('questdock.updater.time.sleep')
    def test_retry_returns_to_browser_url_without_extra_attempts(self,sleep):
        data=self.release()
        data['assets'][0]['id']=123
        release=select_release(data,'anayse/QuestDock')
        opener=Mock(side_effect=TimeoutError())
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(ValueError):download_release(release,folder,opener)
        self.assertEqual([c.args[0].full_url for c in opener.call_args_list],
                         [release['url'],release['asset_api'],release['url']])
        for invalid in (True,0,-1,'123','123/../../x',None):
            data['assets'][0]['id']=invalid
            self.assertNotIn('asset_api',select_release(data,'anayse/QuestDock'))

    @patch('questdock.updater.time.sleep')
    def test_metadata_handshake_timeout_and_remote_disconnect(self,sleep):
        data=self.release()
        opener=Mock(side_effect=[urllib.error.URLError(TimeoutError('handshake')),
                                http.client.RemoteDisconnected(),io.BytesIO(json.dumps(data).encode())])
        status=[]
        result=check_release('anayse/QuestDock',opener,on_status=status.append)
        self.assertEqual(result['version'],data['tag_name'][1:])
        self.assertEqual(sleep.call_args_list,[call(1),call(2)])
        self.assertEqual(len(status),2)

    def test_certificate_and_permanent_http_errors_do_not_retry(self):
        for exc in [urllib.error.URLError(ssl.SSLCertVerificationError()),
                    urllib.error.HTTPError('https://github.com',404,'missing',{},None)]:
            opener=Mock(side_effect=exc)
            with self.assertRaises(urllib.error.URLError):
                check_release('anayse/QuestDock',opener)
            self.assertEqual(opener.call_count,1)

    @patch('questdock.updater.time.sleep')
    def test_timeout_resumes_at_last_written_byte_and_checks_whole_file(self,sleep):
        body=b'MZ12345678'
        release=select_release(self.release(body=body),'anayse/QuestDock')
        class Interrupted(io.BytesIO):
            def read(self,n):
                if self.tell():raise TimeoutError()
                return super().read(n)
        tail=io.BytesIO(body[4:])
        tail.status=206
        tail.headers={'Content-Range':'bytes 4-9/10'}
        opener=Mock(side_effect=[Interrupted(body[:4]),tail])
        status=[]
        with tempfile.TemporaryDirectory() as tmp:
            path=download_release(release,tmp,opener,on_status=status.append)
            self.assertEqual(path.read_bytes(),body)
        self.assertIsNone(opener.call_args_list[0].args[0].get_header('Range'))
        self.assertEqual(opener.call_args_list[1].args[0].get_header('Range'),'bytes=4-')
        self.assertIn('40%',status[0])
        self.assertIn('重试',status[1])
        self.assertIn('校验',status[-1])
        sleep.assert_called_once_with(1)

    @patch('questdock.updater.time.sleep')
    def test_server_ignoring_range_replaces_partial_response(self,sleep):
        body=b'MZ12345678'
        release=select_release(self.release(body=body),'anayse/QuestDock')
        opener=Mock(side_effect=[io.BytesIO(b'wrong'),io.BytesIO(body)])
        with tempfile.TemporaryDirectory() as tmp:
            path=download_release(release,tmp,opener)
            self.assertEqual(path.read_bytes(),body)
        self.assertEqual(opener.call_args.args[0].get_header('Range'),'bytes=5-')

    @patch('questdock.updater.time.sleep')
    def test_bad_resume_or_exhausted_retries_preserve_cached_file(self,sleep):
        body=b'MZ12345678'
        release=select_release(self.release(body=body),'anayse/QuestDock')
        with tempfile.TemporaryDirectory() as tmp:
            path=download_release(release,tmp,lambda *a,**kw:io.BytesIO(body))
            path.write_bytes(b'MZcached')
            for span,content in [('bytes 3-9/10',body[4:]),('bytes 4-9/11',body[4:]),
                                 ('bytes 4-9/10',b'broken')]:
                tail=io.BytesIO(content)
                tail.status=206
                tail.headers={'Content-Range':span}
                opener=Mock(side_effect=[io.BytesIO(body[:4]),tail])
                with self.assertRaises(ValueError):download_release(release,tmp,opener)
                self.assertEqual(opener.call_count,2)
                self.assertEqual(path.read_bytes(),b'MZcached')
                self.assertFalse(path.with_suffix('.download').exists())
            opener=Mock(side_effect=TimeoutError())
            with self.assertRaisesRegex(ValueError,'多次中断'):download_release(release,tmp,opener)
            self.assertEqual(opener.call_count,3)
            self.assertEqual(path.read_bytes(),b'MZcached')
            self.assertFalse(path.with_suffix('.download').exists())

    def test_non_executable_even_with_matching_hash_is_rejected(self):
        body=b'not an executable'
        release=select_release(self.release(body=body),'anayse/QuestDock')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            with self.assertRaises(ValueError):download_release(release,folder,opener=lambda *a,**kw:io.BytesIO(body))

    def test_windows_installer_preserves_backup_and_rejects_bad_checksum(self):
        import os,subprocess
        if os.name!='nt':self.skipTest('Windows updater')
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            folder=Path(folder);source=folder/'new.exe';target=folder/'QuestDock.exe'
            source.write_bytes(b'MZnew');target.write_bytes(b'MZold')
            def install(checksum):
                script=Path(__file__).resolve().parents[1]/'questdock'/'resources'/'update_install.ps1'
                return subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(script),'-Source',str(source),'-Target',str(target),'-Sha256',checksum,'-AppProcessId','2147483647','-SkipLaunch'],capture_output=True)
            self.assertNotEqual(install('0'*64).returncode,0)
            self.assertEqual(target.read_bytes(),b'MZold')
            result=install(hashlib.sha256(source.read_bytes()).hexdigest())
            self.assertEqual(result.returncode,0,(result.stderr.decode(errors='replace'),(folder/'update-error.log').read_text(encoding='utf-8-sig') if (folder/'update-error.log').exists() else ''))
            self.assertEqual(target.read_bytes(),b'MZnew')
            self.assertEqual((folder/'QuestDock.previous.exe').read_bytes(),b'MZold')
