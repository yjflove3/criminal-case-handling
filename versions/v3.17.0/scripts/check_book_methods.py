#!/usr/bin/env python3
"""Read-only verification of installed book methods; no legal validity claims."""
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(root):
    manifest = json.loads((root / 'references/book-method-installation.json').read_text())
    registry = json.loads((root / 'references/cangjie-adoptions.json').read_text())
    adopted = {(x['bundle_id'], x['capability_id'], x['revision']): x
               for x in registry['adoptions']}
    errors = []
    checked = 0
    for package in manifest['packages']:
        groups = [(root / package['runtime_root'], package['files']),
                  (Path(package['canonical_root']), package['canonical_files']),
                  (root / package['source_snapshot'], package['source_files'])]
        for directory, files in groups:
            for relative, expected in files.items():
                path = directory / relative
                checked += 1
                if not path.is_file():
                    errors.append({'path': str(path), 'error': 'missing'})
                elif digest(path) != expected:
                    errors.append({'path': str(path), 'error': 'changed'})
    keys = []
    for cap in manifest['capabilities']:
        key = (cap['bundle_id'], cap['capability_id'], cap['revision'])
        keys.append(key)
        record = adopted.get(key)
        if record is None:
            errors.append({'capability': key, 'error': 'not adopted'})
            continue
        for field in ('card_sha256', 'resources_sha256', 'routing'):
            if record[field] != cap[field]:
                errors.append({'capability': key, 'error': 'registry differs: ' + field})
        path = root / cap['routing']['material']
        if not path.is_file() or digest(path) != cap['runtime_sha256']:
            errors.append({'capability': key, 'error': 'runtime differs'})
    if len(keys) != len(set(keys)):
        errors.append({'error': 'duplicate capabilities'})
    return {'ok': not errors, 'release': manifest['release'],
            'packages': len(manifest['packages']), 'capabilities': len(keys),
            'files_checked': checked, 'errors': errors,
            'scope': 'file hashes and adoption routing only; not legal validation'}


if __name__ == '__main__':
    result = check(Path(__file__).resolve().parents[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result['ok'] else 1)
