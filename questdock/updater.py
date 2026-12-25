"""GitHub Releases checks and verified downloads; never touches user saves."""
import hashlib
import datetime
import email.utils
import http.client
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from pathlib import Path
from questdock.version import VERSION


MAX_DOWNLOAD=250*1024*1024
RETRY_DELAYS=(1, 2)
_api_resume_at = 0


def _retry_time(exc):
    headers = exc.headers or {}
    value = headers.get('Retry-After')
    try:
        if value:
            return time.time()+int(value) if value.isdigit() else email.utils.parsedate_to_datetime(value).timestamp()
        if headers.get('X-RateLimit-Remaining') == '0':
            return int(headers.get('X-RateLimit-Reset', 0))
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    return 0


def http_error_message(exc):
    headers = exc.headers or {}
    if exc.code in (403,429):
        if exc.code==429 or headers.get('X-RateLimit-Remaining')=='0' or headers.get('Retry-After'):
            when = _retry_time(exc)
            if time.time() < when < time.time()+86400*7:
                local = datetime.datetime.fromtimestamp(when).strftime('%m-%d %H:%M:%S')
                return f'GitHub 请求受限（HTTP {exc.code}），请在本地时间 {local} 后重试。'
            return f'GitHub 请求受限（HTTP {exc.code}），请稍后重试。'
        return '访问被拒绝（HTTP 403），请检查仓库权限和网络代理。'
    if exc.code==404:
        return '未找到公开版本或发布文件（HTTP 404），请检查仓库地址。'
    return f'GitHub 返回 HTTP {exc.code}。'


def _verify_origin(response, repo):
    # Never trust a checksum manifest redirected to another site or repository.
    url = urlsplit(response.geturl())
    if url.scheme == 'https' and url.netloc in ('release-assets.githubusercontent.com',
                                                  'objects.githubusercontent.com'):
        return
    if url.scheme == 'https' and url.netloc == 'github.com' and url.path.startswith('/'+repo+'/releases/'):
        return
    raise ValueError('发布文件重定向到了不受信任的地址。')


def _web_release(repo, opener, current):
    base = f'https://github.com/{repo}/releases'
    req = request(base+'/latest/download/SHA256SUMS.txt')
    req.add_header('Accept','application/octet-stream')
    req.add_header('Cache-Control','no-cache')
    with opener(req,timeout=15) as response:
        _verify_origin(response,repo)
        raw = response.read(4097)
    if len(raw)>4096:
        raise ValueError('发布校验清单过大。')
    files={}
    for line in raw.decode('utf-8-sig').splitlines():
        row = re.fullmatch(r'([0-9a-fA-F]{64})  ([A-Za-z0-9_.-]+)',line)
        if not row or row[2] in files:
            raise ValueError('发布校验清单格式错误。')
        files[row[2]]=row[1].lower()
    # The existing Windows ZIP name identifies the stable tag without an API call.
    tags=[m[1] for name in files if (m:=re.fullmatch(r'QuestDock-(v[0-9]+[.][0-9]+[.][0-9]+)-Windows[.]zip',name))]
    digest=files.get('QuestDock-update.bin')
    if len(tags)!=1 or not digest or 'QuestDock-Setup.exe' not in files:
        raise ValueError('校验清单缺少唯一版本号或必要的发布文件。')
    tag=tags[0]
    if version_tuple(tag)<=version_tuple(current):
        return None
    url=f'{base}/download/{tag}/QuestDock-update.bin'
    req=request(url)
    req.add_header('Accept','application/octet-stream')
    req.add_header('Range','bytes=0-0')
    req.add_header('Accept-Encoding','identity')
    with opener(req,timeout=20) as response:
        _verify_origin(response,repo)
        if response.status==206:
            span=re.fullmatch('bytes 0-0/([0-9]+)',response.headers.get('Content-Range',''))
            size=span[1] if span else ''
        elif response.status==200:
            size=response.headers.get('Content-Length','')
        else:
            size=''
    if not re.fullmatch('[0-9]{1,10}',size) or not 0<int(size)<=MAX_DOWNLOAD:
        raise ValueError('无法确认更新组件大小，已停止下载。')
    return dict(version=tag[1:],url=url,size=int(size),sha256=digest,notes='',via_web=True)


def version_tuple(value):
    match=re.fullmatch(r'[vV]?(\d+)\.(\d+)(?:\.(\d+))?',value)
    if not match:raise ValueError('版本号须为 v1.0 或 v1.0.0；仅支持正式版。')
    return tuple(int(n or 0) for n in match.groups())


def repository(value):
    value=value.strip().removeprefix('https://github.com/').rstrip('/').removesuffix('.git')
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+',value):
        raise ValueError('请输入 GitHub 仓库地址或 owner/repository。')
    if value.split('/')[1] in ('.','..'):raise ValueError('仓库名无效。')
    return value


def request(url):
    return urllib.request.Request(url,headers={'User-Agent':f'QuestDock/{VERSION}','Accept':'application/vnd.github+json'})


def select_release(data,repo,current=VERSION):
    if data.get('draft') or data.get('prerelease'):return None
    tag=data.get('tag_name','')
    if version_tuple(tag)<=version_tuple(current):return None
    asset_name='QuestDock-update.bin' if version_tuple(tag)>=(1,2,0) else 'QuestDock.exe'
    asset=next((a for a in data.get('assets',[]) if a.get('name')==asset_name),None)
    if not asset:raise ValueError('新版尚未上传应用更新组件，请到发布页下载安装器。')
    digest=asset.get('digest') or ''
    if not re.fullmatch(r'sha256:[0-9a-fA-F]{64}',digest):
        raise ValueError('新版缺少 SHA-256 校验信息，暂不下载。')
    url=asset.get('browser_download_url','')
    if not url.startswith(f'https://github.com/{repo}/releases/download/'):
        raise ValueError('下载地址与当前仓库不匹配。')
    size=asset.get('size',0)
    if not isinstance(size,int) or not 0<size<=MAX_DOWNLOAD:raise ValueError('安装包大小无效。')
    release=dict(version=tag.lstrip('vV'),url=url,sha256=digest[7:].lower(),size=size,notes=str(data.get('body') or '')[:4000])
    # Only use the numeric identifier from the matching asset. Never take an
    # alternative host or URL from release metadata.
    asset_id=asset.get('id')
    if type(asset_id) is int and asset_id>0:
        release['asset_api']=f'https://api.github.com/repos/{repository(repo)}/releases/assets/{asset_id}'
    return release


def _transient(exc):
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code in (408, 500, 502, 503, 504)
    if isinstance(exc, urllib.error.URLError):
        exc = exc.reason
    return isinstance(exc, (TimeoutError, ConnectionError, socket.gaierror,
                            ssl.SSLEOFError, http.client.IncompleteRead))


def _retry(operation, on_status, switch_route=None):
    """Only retry temporary network failures, on the update worker thread."""
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            return operation(attempt)
        except (OSError, http.client.IncompleteRead) as exc:
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
                if switch_route and attempt < len(RETRY_DELAYS) and switch_route(attempt,exc):
                    if on_status:on_status('正在切换 GitHub 下载地址…')
                    continue
            if not _transient(exc):
                raise
            if attempt == len(RETRY_DELAYS):
                raise ValueError('连接 GitHub 多次中断，请检查网络后重新检查更新。') from exc
            delay = RETRY_DELAYS[attempt]
            if on_status:
                on_status(f'网络中断，{delay} 秒后重试（{attempt+1}/{len(RETRY_DELAYS)}）…')
            time.sleep(delay)


def check_release(repo,opener=urllib.request.urlopen,*,on_status=None,current=VERSION):
    global _api_resume_at
    repo=repository(repo)
    def fetch(attempt):
        with opener(request(f'https://api.github.com/repos/{repo}/releases/latest'),timeout=15) as response:
            return response.read(1024*1024+1)
    reason='GitHub API 暂停请求'
    if time.time() >= _api_resume_at:
        try:
            raw = _retry(fetch, on_status)
        except urllib.error.HTTPError as exc:
            if exc.code not in (403,429,408,500,502,503,504):raise
            reason=http_error_message(exc)
            now=time.time()
            _api_resume_at=min(now+7*86400,max(now+60,_retry_time(exc)+1))
        except ValueError as exc:
            if not _transient(exc.__cause__):raise
            reason='GitHub API 连接中断'
        else:
            if len(raw)>1024*1024:raise ValueError('更新信息过大。')
            return select_release(json.loads(raw),repo,current)
    if on_status:on_status(reason+' 正在检查 GitHub 发布页…')
    try:
        return _retry(lambda _: _web_release(repo,opener,current),on_status)
    except urllib.error.HTTPError as exc:
        raise ValueError(reason+' 发布页检查失败：'+http_error_message(exc)) from exc
    except (OSError,http.client.HTTPException) as exc:
        raise ValueError(reason+' 无法连接 GitHub 发布页，请检查网络和代理。') from exc


def download_release(release,folder,opener=urllib.request.urlopen,*,on_status=None):
    expected = release['size']
    if not 0 < expected <= MAX_DOWNLOAD:
        raise ValueError('安装包大小无效。')
    folder=Path(folder)/('v'+release['version']);folder.mkdir(parents=True,exist_ok=True)
    target=folder/'QuestDock.exe';temporary=folder/'QuestDock.download'

    blocked_web=False
    def switch_route(attempt,exc):
        nonlocal blocked_web
        global _api_resume_at
        if not release.get('asset_api') or exc.code not in (403,429):
            return False
        if attempt==0 and time.time()>=_api_resume_at:
            blocked_web=True
            return True
        if attempt==1 and exc.url.startswith('https://api.github.com/'):
            now=time.time()
            _api_resume_at=min(now+7*86400,max(now+60,_retry_time(exc)+1))
            return not blocked_web
        return False

    def transfer(attempt):
        # Only resume bytes written by this invocation, never a stale partial file.
        offset = output.tell()
        # Keep the same retry budget and checksum across both official routes.
        alternate = (attempt == 1 or blocked_web) and time.time() >= _api_resume_at and release.get('asset_api')
        req = request(alternate or release['url'])
        req.add_header('Accept','application/octet-stream')
        req.add_header('Accept-Encoding', 'identity')
        if 0 < offset < expected:
            req.add_header('Range', f'bytes={offset}-')
        with opener(req, timeout=30) as response:
            if release.get('via_web'):
                _verify_origin(response,'/'.join(urlsplit(release['url']).path.split('/')[1:3]))
            status = getattr(response, 'status', 200)
            if status == 206:
                span = response.headers.get('Content-Range')
                if not 0 < offset < expected or span != f'bytes {offset}-{expected-1}/{expected}':
                    raise ValueError('服务器返回的续传范围与更新包不符。')
            elif status == 200:
                # Servers may ignore Range and return the entire file.
                output.seek(0)
                output.truncate()
            else:
                raise ValueError('更新服务器返回了意外的下载状态。')
            last = -1
            while True:
                chunk = response.read(64*1024)
                if not chunk:
                    if output.tell() < expected:
                        raise http.client.IncompleteRead(b'', expected - output.tell())
                    return
                if output.tell() + len(chunk) > expected:
                    raise ValueError('下载大小超出发布信息。')
                output.write(chunk)
                percent = output.tell()*100//expected
                if on_status and percent != last:
                    on_status(f"正在下载 V{release['version']} · {percent}%" if percent < 100 else '正在校验更新包…')
                    last = percent

    try:
        with temporary.open('w+b') as output:
            _retry(transfer, on_status, switch_route)
            output.seek(0)
            signature = output.read(2)
            output.seek(0)
            if signature != b'MZ' or hashlib.file_digest(output, 'sha256').hexdigest() != release['sha256']:
                raise ValueError('更新包校验失败，已取消更新。')
        temporary.replace(target)
        return target
    finally:
        if temporary.exists():temporary.unlink()
