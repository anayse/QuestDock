import hashlib
import io
import tempfile
import time
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from questdock import updater as u

REPO = 'anayse/QuestDock'
API = 'https://api.github.com/repos/'+REPO+'/releases/latest'
WEB = 'https://github.com/'+REPO+'/releases/'
BODY = b'MZtest'
DIGEST = hashlib.sha256(BODY).hexdigest()
SUMS = ''.join(DIGEST+'  '+name+'\n' for name in (
    'QuestDock-update.bin','QuestDock-Setup.exe','QuestDock-v1.4.4-Windows.zip')).encode()


def response(data, status=200, url=WEB+'download/v1.4.4/test', **headers):
    r = io.BytesIO(data)
    r.status, r.headers, r.geturl = status, headers, lambda: url
    return r


def limited():
    return HTTPError(API,403,'denied',{'X-RateLimit-Remaining':'0',
        'X-RateLimit-Reset':str(int(time.time()+600))},None)


class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(u,'_api_resume_at',0))
        self.enterContext(patch.object(u.time,'sleep'))

    def test_limited_download_and_cooldown(self):
        op=Mock(side_effect=[limited(),response(SUMS),
            response(b'M',206,**{'Content-Range':'bytes 0-0/6'}),response(BODY),response(SUMS)])
        release=u.check_release(REPO,op,current='1.4.3')
        self.assertTrue(release['via_web'])
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(u.download_release(release,d,op).read_bytes(),BODY)
        self.assertIsNone(u.check_release(REPO,op,current='1.4.4'))
        urls=[call.args[0].full_url for call in op.call_args_list]
        manifest=WEB+'latest/download/SHA256SUMS.txt'
        binary=WEB+'download/v1.4.4/QuestDock-update.bin'
        self.assertEqual(urls,[API,manifest,binary,binary,manifest])

    def test_invalid_manifest_origin_and_size(self):
        for bad in [response(SUMS+SUMS),response(SUMS,url='https://example.org/'),
                    response(b'bad'),response(SUMS.replace(b'1.4.4',b'1.4.4-beta')),
                    response(b'x'*4097)]:
            u._api_resume_at=0
            with self.assertRaises(ValueError):
                u.check_release(REPO,Mock(side_effect=[limited(),bad]),current='1.4.3')
        for size in ['0',str(u.MAX_DOWNLOAD+1),'']:
            with self.assertRaises(ValueError):
                u.check_release(REPO,Mock(side_effect=[response(SUMS),
                    response(BODY,**{'Content-Length':size})]),current='1.4.3')

    def test_ignored_range_does_not_skip_digest(self):
        op=Mock(side_effect=[limited(),response(SUMS),response(BODY,**{'Content-Length':'6'}),
                             response(b'MZfake')])
        release=u.check_release(REPO,op,current='1.4.3')
        with tempfile.TemporaryDirectory() as d,self.assertRaisesRegex(ValueError,'校验失败'):
            u.download_release(release,d,op)

    def test_download_switch_in_both_directions(self):
        for failures in [[HTTPError(WEB,403,'denied',{},None)],[TimeoutError(),limited()]]:
            op=Mock(side_effect=failures+[response(BODY)])
            release=dict(size=6,version='1.4.4',sha256=DIGEST,url=WEB,asset_api=API)
            with tempfile.TemporaryDirectory() as d:
                self.assertEqual(u.download_release(release,d,op).read_bytes(),BODY)
            self.assertEqual([c.args[0].full_url for c in op.call_args_list],
                             [WEB,API,WEB][:len(failures)+1])

    def test_both_paths_failed(self):
        denied=HTTPError(WEB,403,'denied',{},None)
        self.assertNotIn('受限',u.http_error_message(denied))
        quota=HTTPError(API,429,'limit',{'Retry-After':'120'},None)
        with self.assertRaisesRegex(ValueError,'429.*本地时间.*403'):
            u.check_release(REPO,Mock(side_effect=[quota,denied]))
