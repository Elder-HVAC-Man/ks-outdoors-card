#!/usr/bin/env python3
"""Builds the plugin ZIP, as the Kiosk Satellite SDK's tools/build.py does for
a plugin without code: the manifest, the license and assets/, with fixed
timestamps, plus a SHA-256 file and a copy of the manifest in dist/.

    python3 tools/build.py [--version 1.2.3]

--version (from the release tag) replaces the manifest's version in the
package and in dist/kiosk-satellite-plugin.json. The source file is untouched.
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_BYTES = 4 * 1024 * 1024
ASSET_PART = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}')

parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
parser.add_argument('--version', help='Package version, normally the release tag without a leading v')
args = parser.parse_args()

source = (ROOT / 'kiosk-satellite-plugin.json').read_bytes()
manifest = json.loads(source)
if args.version is not None:
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?', args.version) or len(args.version) > 40:
        parser.error('The version must be major.minor.patch with an optional prerelease suffix')
    manifest['version'] = args.version
    manifest_bytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + '\n').encode('utf-8')
else:
    manifest_bytes = source
if 'entryClass' in manifest:
    raise SystemExit('This build tool is for plugins without code')

assets = []
for file in sorted((ROOT / 'assets').rglob('*')):
    if file.is_symlink():
        raise SystemExit(f'Assets cannot be symbolic links: {file}')
    if not file.is_file():
        continue
    path = file.relative_to(ROOT / 'assets').as_posix()
    if len(path) > 240 or not all(ASSET_PART.fullmatch(p) for p in path.split('/')):
        raise SystemExit(f'Invalid asset path: {path}')
    assets.append(('assets/' + path, file.read_bytes()))

files = [('kiosk-satellite-plugin.json', manifest_bytes), ('LICENSE', (ROOT / 'LICENSE').read_bytes()), *assets]
if sum(len(data) for _, data in files) > MAX_BYTES:
    raise SystemExit('Expanded plugin exceeds 4 MB')

out = ROOT / 'dist'
out.mkdir(exist_ok=True)
package = out / f"{manifest['id']}-{manifest['version']}.zip"
with zipfile.ZipFile(package, 'w') as archive:
    for name, data in files:
        info = zipfile.ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        archive.writestr(info, data)
if package.stat().st_size > MAX_BYTES:
    package.unlink()
    raise SystemExit('Plugin ZIP must be at most 4 MB')
digest = hashlib.sha256(package.read_bytes()).hexdigest()
package.with_suffix('.zip.sha256').write_text(f'{digest}  {package.name}\n')
(out / 'kiosk-satellite-plugin.json').write_bytes(manifest_bytes)
print(f'Package: {package}\nSHA-256: {digest}')
