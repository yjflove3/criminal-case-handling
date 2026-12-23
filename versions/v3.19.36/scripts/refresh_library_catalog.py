#!/usr/bin/env python3
"""Refresh local library snapshots and a derived file catalog; never promote review status.

Run after an authorized library/skill update, not automatically at every invocation.
--output-root stages writes elsewhere; --root remains the existing content root.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

DEFAULT_ROOT = Path.home() / '人生资产/002-创作资产/法律知识卡片'
ARCHIVE = Path('07-办案方法/00-共用/已安装技能归档')
SKIP = {'__pycache__', '.git', '.venv', 'node_modules', '.history', '.pytest_cache'}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)

def refresh(root, output, skills, host):
    roots = json.loads((host / 'references/library-package-roots.json').read_text())
    index_path = output/'00-共享成果索引.json'
    index = json.loads((index_path if index_path.exists() else root/index_path.name).read_text())
    manifest_path = root/'00-技能归档清单.json'
    prior = json.loads(manifest_path.read_text()) if manifest_path.exists() else {'files':[]}
    for record in prior['files']:
        current = root/record['path']
        if not current.is_file() or sha(current) != record['sha256']:
            raise ValueError('归档发生未合并的本地修改或缺失，先保留并处理差异：' + str(current))
    files = []
    for name in roots:
        source = host if name == 'criminal-case-handling' else skills/name
        if not (source/'SKILL.md').is_file():
            raise ValueError('Missing skill package: ' + str(source))
        for p in sorted(source.rglob('*')):
            if not p.is_file() or any(x in SKIP for x in p.parts):
                continue
            rel = p.relative_to(source)
            destination = output/ARCHIVE/name/rel
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists() or sha(destination) != sha(p):
                shutil.copy2(p, destination)
            files.append({'path':str(ARCHIVE/name/rel), 'runtime_path':str(skills/name/rel), 'sha256':sha(p)})
    by_runtime = {x['runtime_path']:x for x in files}
    converted = 0
    for rec in index['records']:
        old = Path(rec['path'])
        runtime = rec.get('runtime_path')
        if old.is_absolute() and old.is_relative_to(skills):
            runtime = str(old)
            rec.setdefault('original_path', str(old))
            rec.setdefault('original_sha256', rec.get('sha256'))
            converted += 1
        elif str(old).startswith(str(ARCHIVE)+'/'):
            runtime = str(skills/old.relative_to(ARCHIVE))
        else:
            continue
        if runtime not in by_runtime:
            raise ValueError('No package snapshot for ' + str(runtime))
        f = by_runtime[runtime]
        rec.update(path=f['path'], sha256=f['sha256'], runtime_path=runtime,
                   runtime_sha256=f['sha256'], path_purpose='库内受控归档；运行位置独立登记，状态不变')
    # A changed library document already in the semantic index keeps its identity and state.
    for rec in index['records']:
        rel = Path(rec['path'])
        if not rel.is_absolute() and (output/rel).is_file():
            rec['sha256'] = sha(output/rel)
    dump(index_path, index)
    manifest = {'schema_version':1, 'package_roots':roots, 'files':files,
                'scope':'库内归档与运行版本对应；复制不产生新方法准入，正文不批量加载'}
    dump(output/'00-技能归档清单.json', manifest)
    # Overlay staged content over the live root. Backups are retained but are not search products.
    available = {}
    for base in (root, output):
        for p in base.rglob('*'):
            if not p.is_file():
                continue
            rel = p.relative_to(base)
            if any(x.startswith('.') or x in SKIP for x in rel.parts) or rel.parts[0] == '90-更新记录':
                continue
            if str(rel) in {'00-文件目录.json','00-技能归档清单.json','00-共享成果索引.json'}:
                continue
            available[str(rel)] = p
    indexed = {str(Path(r['path'])) for r in index['records'] if not Path(r['path']).is_absolute()}
    current_archive = {f['path'] for f in files}
    records = []
    for rel, p in sorted(available.items()):
        if rel in indexed:
            continue
        # Native LAW HTML/alias pages mirror canonical Markdown and are not extra products.
        native = rel.startswith('01-专业卡/刑事法律规范库/')
        if native and p.suffix.lower() == '.html' and '/法律卡/' in rel:
            continue
        title = p.stem
        if p.suffix.lower() == '.md':
            with p.open(encoding='utf-8', errors='replace') as handle:
                intro = handle.read(12000)
            if re.search(r'(?m)^kind:\s*redirect\s*$', intro) or (native and len(intro)<300 and '[打开卡片]' in intro):
                continue
            headings = re.findall(r'^#{1,2}\s+(.+)$', intro, re.M)
            if headings:
                title = headings[0]
        else:
            headings = []
        is_source = rel.startswith('80-来源材料/') or (native and ('/来源资料/' in rel or '/agent-kb/' in rel)) or p.suffix.lower() not in {'.md', '.txt'}
        is_history = bool(re.search('早期|历史|改版前|旧稿|备份', rel)) or (rel.startswith(str(ARCHIVE)+'/') and rel not in current_archive)
        kind = ('source' if is_source else 'index' if '索引' in p.stem or '导航' in p.stem
                else 'report' if '报告' in p.stem else 'document')
        role = next((label for segment,label in [('01-公安/','公安'),('02-检察官/','检察官'),('03-法官/','法官'),('04-律师/','律师')] if segment in rel), None)
        records.append({'id':'FILE-'+hashlib.sha256(rel.encode()).hexdigest()[:16],
                        'kind':kind, 'title':title, 'path':rel, 'roles':[role] if role else [],
                        'tasks':[rel], 'keywords':headings[:8],
                        'status':'source_text_reference' if is_source else 'reference_unverified',
                        'catalog_only':True, 'historical':is_history, 'source_file':is_source,
                        'bytes':p.stat().st_size,
                        'use_note':'文件目录只表明可定位；阅读、现行法和方法准入需另查具体记录。'})
    dump(output/'00-文件目录.json', {'schema_version':1,'records':records,
                                  'scope':'补充语义索引之外的文件发现；历史稿和来源缓存默认不参与查询'})
    return {'packages':len(roots),'snapshot_files':len(files),'converted_records':converted,
            'semantic_records':len(index['records']),'catalog_records':len(records)}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    parser.add_argument('--output-root',type=Path)
    parser.add_argument('--skills-root',type=Path,default=Path.home()/'.codex/skills')
    parser.add_argument('--host-source',type=Path,default=Path(__file__).resolve().parents[1])
    a=parser.parse_args()
    print(json.dumps(refresh(a.root.resolve(),(a.output_root or a.root).resolve(),a.skills_root.resolve(),a.host_source.resolve()),ensure_ascii=False))

if __name__ == '__main__':
    main()
