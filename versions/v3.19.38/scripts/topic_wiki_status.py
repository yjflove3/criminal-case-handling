#!/usr/bin/env python3
"""Read-only freshness check for a topic's registered source cards and pages.

No model, network, source editing, or legal/adoption verification is performed.
Exit 0: recorded files unchanged; 1: review needed; 2: invalid input.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

DEFAULT_ROOT = Path.home() / '人生资产/002-创作资产/法律知识卡片'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_topic(root, manifest_path):
    root = Path(root).resolve()
    manifest_path = Path(manifest_path).resolve()
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or manifest.get('schema_version') != 1:
        raise ValueError('Unsupported topic manifest schema')
    sources = manifest.get('sources')
    pages = manifest.get('pages')
    if not isinstance(sources, list) or not sources or not isinstance(pages, list) or not pages:
        raise ValueError('Nonempty sources and pages are required')
    if any(not isinstance(item, dict) for item in sources + pages):
        raise ValueError('Source and page records must be objects')
    if any(not isinstance(s.get('path'), str) or not s['path'] for s in sources):
        raise ValueError('Source paths must be nonempty strings')
    source_ids = [s.get('id') for s in sources]
    if any(not isinstance(s, str) or not s for s in source_ids) or len(set(source_ids)) != len(source_ids):
        raise ValueError('Source IDs must be unique nonempty strings')
    for item in sources + pages:
        if not re.fullmatch(r'[0-9a-f]{64}', str(item.get('sha256', ''))):
            raise ValueError('Each source and page needs its reviewed file fingerprint')
    records = json.loads((root / '00-共享成果索引.json').read_text(encoding='utf-8'))['records']
    source_results = {}
    for source in sources:
        matches = [r for r in records if r.get('id') == source['id']]
        result = {'id': source['id'], 'issues': []}
        if len(matches) != 1:
            result['issues'].append('source_registration_missing_or_ambiguous')
        else:
            record = matches[0]
            current = Path(record['path'])
            current = current if current.is_absolute() else root / current
            result.update(path=str(current), registry_status=record.get('status'))
            if not current.is_file():
                result['issues'].append('source_missing')
            else:
                current_hash = digest(current)
                if current_hash != source['sha256']:
                    result['issues'].append('source_changed')
                if record.get('sha256') != current_hash:
                    result['issues'].append('source_index_fingerprint_differs')
            if record.get('status') != source.get('registry_status'):
                result['issues'].append('source_registry_status_changed')
            if str(current.resolve()) != str((root / source['path']).resolve()):
                result['issues'].append('source_path_changed')
        source_results[source['id']] = result
    page_results = []
    seen_pages = set()
    for page in pages:
        relative = page.get('path')
        if not isinstance(relative, str) or not relative or relative in seen_pages:
            raise ValueError('Page paths must be unique nonempty strings')
        seen_pages.add(relative)
        target = (manifest_path.parent / relative).resolve()
        if not target.is_relative_to(manifest_path.parent):
            raise ValueError('Page escapes its topic directory')
        dependencies = page.get('source_ids')
        if not isinstance(dependencies, list) or not dependencies or any(not isinstance(s, str) or s not in source_results for s in dependencies):
            raise ValueError('Every page must name registered source IDs')
        issues = []
        if not target.is_file():
            issues.append('page_missing')
        elif digest(target) != page['sha256']:
            issues.append('page_changed_since_review_record')
        affected = [s for s in dependencies if source_results[s]['issues']]
        if affected:
            issues.append('source_review_needed')
        page_results.append({'path': relative, 'affected_source_ids': affected, 'issues': issues})
    return {
        'topic_id': manifest.get('topic_id'),
        'needs_review': any(s['issues'] for s in source_results.values()) or any(p['issues'] for p in page_results),
        'sources': list(source_results.values()),
        'pages': page_results,
        'scope': 'Only recorded file versions and index metadata; not legal validity, method adoption, semantic coverage, or discovery of new sources.',
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--root', type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args()
    try:
        result = inspect_topic(args.root, args.manifest)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'error': str(error), 'needs_review': True}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if result['needs_review'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
