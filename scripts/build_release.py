"""Build and inspect a HACS integration ZIP using only tracked runtime extensions."""
from pathlib import Path
import argparse
import json
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED


def build(destination):
    root = Path(__file__).resolve().parents[1] / 'custom_components' / 'cosa'
    required = {'manifest.json', '__init__.py', 'adaptive/engine.py', 'translations/en.json', 'translations/tr.json'}
    with ZipFile(destination, 'w', ZIP_DEFLATED) as archive:
        for path in sorted(root.rglob('*')):
            if path.is_file() and path.suffix in ('.py', '.json', '.yaml', '.png') and '__pycache__' not in path.parts:
                archive.write(path, path.relative_to(root).as_posix())
    with ZipFile(destination) as archive:
        names = set(archive.namelist())
        assert required <= names
        assert not any('__pycache__' in name or name.startswith(('tests/', '.storage/')) for name in names)
        assert json.loads(archive.read('manifest.json'))['domain'] == 'cosa'
        assert archive.testzip() is None
    return len(names)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--output', default='cosa.zip')
    args = parser.parse_args()
    if args.check:
        with TemporaryDirectory() as folder:
            count = build(Path(folder) / 'cosa.zip')
    else:
        count = build(args.output)
    print(f'Validated {count} runtime files')
