"""Build the extension, independent of file mtimes and permissions."""
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'dist/devin-review-toggle-store-upload.zip'
FILES = ('manifest.json', 'routes.mjs', 'links.mjs', 'worker.mjs', 'toolbar.mjs', '128.png') + tuple(
    f'{prefix}{size}.png' for prefix in ('', 'devin-', 'github-') for size in (16, 24, 32, 48))


def numbers(version):
    if not re.fullmatch(r'(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){0,3}', version):
        raise ValueError('Invalid Chrome version')
    parts = tuple(map(int, version.split('.')))
    if not 0 < max(parts) <= 65535:
        raise ValueError('Chrome version out of range')
    return parts + (0,) * (4 - len(parts))


def build(tag=None):
    data = {}
    for name in FILES:
        path = ROOT / name
        if path.is_symlink() or not path.is_file():
            raise ValueError(f'Expected regular file {name}')
        data[name] = path.read_bytes()
    m = json.loads(data['manifest.json'])
    version = m['version']
    numbers(version)
    if tag is not None and tag != 'v' + version:
        raise ValueError('Tag must match v plus manifest version')
    if (m['manifest_version'] != 3 or not m['name'].strip() or
            m['permissions'] != ['activeTab', 'scripting', 'declarativeContent'] or
            m['background'] != {'service_worker': 'worker.mjs', 'type': 'module'} or
            set(m) - {'manifest_version', 'name', 'description', 'version', 'permissions',
                      'background', 'action', 'icons'} or
            m['icons'] != {str(n): f'{n}.png' for n in (16, 24, 32, 48, 128)} or
            m['action']['default_icon'] != {str(n): f'{n}.png' for n in (16, 24, 32, 48)} or
            set(m['action']) - {'default_icon', 'default_title'}):
        raise ValueError('Unexpected extension configuration')
    OUTPUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUTPUT, 'w') as archive:
        for name, payload in data.items():
            # Preserve the original 1.0.0 archive metadata for reproducible builds.
            entry = zipfile.ZipInfo(name, (2026, 12, 28, 19, 0, 20))
            entry.create_system = 3
            entry.external_attr = 0o600 << 16
            archive.writestr(entry, payload, zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(OUTPUT) as archive:
        if archive.namelist() != list(FILES) or any(archive.read(n) != data[n] for n in FILES):
            raise ValueError('ZIP verification failed')
    print(version, hashlib.sha256(OUTPUT.read_bytes()).hexdigest(), OUTPUT.name)
    return version


if __name__ == '__main__':
    if len(sys.argv) > 2:
        raise SystemExit('Usage: python3 scripts/package.py [vVERSION]')
    build(*sys.argv[1:])
