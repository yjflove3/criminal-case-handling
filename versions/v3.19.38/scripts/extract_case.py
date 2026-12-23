#!/usr/bin/env python3
"""Wrap an existing local PDF extractor with before/after source fingerprints."""
import argparse,json,subprocess,sys
from pathlib import Path
from case_workspace import digest,write

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--extractor',type=Path,required=True);p.add_argument('--source',type=Path,required=True)
    p.add_argument('--pages',required=True);p.add_argument('--ocr',action='store_true');p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if a.output.resolve()==a.source.resolve():p.error('输出不能覆盖原文件')
    before=digest(a.source)
    result=subprocess.run([str(a.extractor.resolve()),str(a.source.resolve()),'--pages',a.pages]+(['--ocr'] if a.ocr else []),capture_output=True,text=True)
    if result.returncode:sys.stderr.write(result.stderr);return result.returncode
    data=json.loads(result.stdout)
    if digest(a.source)!=before:raise ValueError('提取时原文件变化，结果未保存')
    data['source_sha256']=before;write(a.output,data)
    print(json.dumps({'output':str(a.output.resolve()),'source_sha256':before,'extracted_pages':len(data['pages']),'total_pages':data['pageCount']},ensure_ascii=False));return 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,OSError,KeyError) as e:print(str(e),file=sys.stderr);sys.exit(2)
