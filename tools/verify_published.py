"""Compare the public update to the Windows build, without running it."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from questdock.updater import download_release, repository, select_release
from questdock.version import VERSION


def verify(data, repo, folder):
    if data.get('tag_name') != 'v' + VERSION:
        raise ValueError('The release tag does not match the build')
    release = select_release(data, repository(repo), current='0.0.0')
    if not release:
        raise ValueError('Expected a published stable release')
    assets = {asset['name']: asset for asset in data['assets']}
    for name in ('QuestDock-Setup.exe', f'QuestDock-v{VERSION}-Windows.zip',
                 'QuestDock-update.bin', 'SHA256SUMS.txt'):
        path = folder / name
        asset = assets[name]
        with path.open('rb') as stream:
            digest = 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()
        if (asset['state'] != 'uploaded' or asset['size'] != path.stat().st_size
                or asset['digest'] != digest):
            raise ValueError(f'Published asset does not match build: {name}')
    with tempfile.TemporaryDirectory() as tmp:
        staged = download_release(release, tmp)
        print(f'Verified all four assets and downloaded {staged.stat().st_size} bytes from the public update URL.')


if __name__ == '__main__':
    verify(json.load(sys.stdin), sys.argv[1], Path('releases') / ('v' + VERSION))
