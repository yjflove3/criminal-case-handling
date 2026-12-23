#!/usr/bin/env python3
"""Read-only environment inventory; availability is not behavioral certification."""
import argparse,json,platform,shutil,sys
from pathlib import Path
from shared_library import DEFAULT_ROOT

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    p.add_argument('--skills-root',type=Path,default=Path.home()/'.codex/skills');a=p.parse_args()
    host=Path(__file__).resolve().parents[1];names=json.loads((host/'references/library-package-roots.json').read_text())
    missing=[n for n in names if not ((host if n=='criminal-case-handling' else a.skills_root/n)/'SKILL.md').is_file()]
    index=a.root/'00-共享成果索引.json';catalog=a.root/'00-文件目录.json';issues=[]
    for f in [index,catalog]:
        try:
            d=json.loads(f.read_text());assert d.get('schema_version')==1 and isinstance(d.get('records'),list)
        except (OSError,ValueError,AssertionError):issues.append(str(f))
    result={'host':str(host),'python':sys.version.split()[0],'platform':platform.system(),'library_root':str(a.root.resolve()),'invalid_or_missing_indexes':issues,'missing_packages':missing,'local_pdf_extractor_prerequisites':{'macOS':sys.platform=='darwin','clang':shutil.which('clang')},'note':'只查环境和索引结构，未运行OCR、未验证模型触发或全部法源。缺依赖时按请求降级到可用入口；不可虚称已调用。'}
    print(json.dumps(result,ensure_ascii=False,indent=2));return int(bool(issues or missing))
if __name__=='__main__':sys.exit(main())
