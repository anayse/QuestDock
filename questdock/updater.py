"""GitHub Releases checks and verified downloads; never touches user saves."""
import hashlib
import http.client
import json
import re
import socket
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from questdock.version import VERSION


MAX_DOWNLOAD=250*1024*1024
RETRY_DELAYS=(1, 2)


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


def _retry(operation, on_status):
    """Only retry temporary network failures, on the update worker thread."""
    for attempt in range(len(RETRY_DELAYS) + 1):
        try:
            return operation(attempt)
        except (OSError, http.client.IncompleteRead) as exc:
            if isinstance(exc, urllib.error.HTTPError):
                exc.close()
            if not _transient(exc):
                raise
            if attempt == len(RETRY_DELAYS):
                raise ValueError('连接 GitHub 多次中断，请检查网络后重新检查更新。') from exc
            delay = RETRY_DELAYS[attempt]
            if on_status:
                on_status(f'网络中断，{delay} 秒后重试（{attempt+1}/{len(RETRY_DELAYS)}）…')
            time.sleep(delay)


def check_release(repo,opener=urllib.request.urlopen,*,on_status=None):
    repo=repository(repo)
    def fetch(attempt):
        with opener(request(f'https://api.github.com/repos/{repo}/releases/latest'),timeout=15) as response:
            return response.read(1024*1024+1)
    raw = _retry(fetch, on_status)
    if len(raw)>1024*1024:raise ValueError('更新信息过大。')
    return select_release(json.loads(raw),repo)


def download_release(release,folder,opener=urllib.request.urlopen,*,on_status=None):
    expected = release['size']
    if not 0 < expected <= MAX_DOWNLOAD:
        raise ValueError('安装包大小无效。')
    folder=Path(folder)/('v'+release['version']);folder.mkdir(parents=True,exist_ok=True)
    target=folder/'QuestDock.exe';temporary=folder/'QuestDock.download'

    def transfer(attempt):
        # Only resume bytes written by this invocation, never a stale partial file.
        offset = output.tell()
        # Keep the same retry budget and checksum across both official routes.
        alternate = attempt == 1 and release.get('asset_api')
        req = request(alternate or release['url'])
        if alternate:
            req.add_header('Accept','application/octet-stream')
        req.add_header('Accept-Encoding', 'identity')
        if 0 < offset < expected:
            req.add_header('Range', f'bytes={offset}-')
        with opener(req, timeout=30) as response:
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
            _retry(transfer, on_status)
            output.seek(0)
            signature = output.read(2)
            output.seek(0)
            if signature != b'MZ' or hashlib.file_digest(output, 'sha256').hexdigest() != release['sha256']:
                raise ValueError('更新包校验失败，已取消更新。')
        temporary.replace(target)
        return target
    finally:
        if temporary.exists():temporary.unlink()
