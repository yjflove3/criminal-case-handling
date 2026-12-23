#!/usr/bin/env python3
"""Local versioned case state and page lookup. Extracted pages are never marked read automatically."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys

def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def text_digest(text):return hashlib.sha256(text.encode()).hexdigest()
def now():return datetime.now(timezone.utc).isoformat()
def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def write(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name('.'+path.name+'.tmp')
    fd=os.open(tmp,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def home(case_dir):return Path(case_dir).resolve()/'.criminal-case'
def load(case_dir):
    state=read(home(case_dir)/'state.json')
    if state.get('schema_version')!=1:raise ValueError('不支持的案件状态版本')
    if state.get('dependency_tracking_version',1)!=1:raise ValueError('不支持的依赖记录版本')
    return state

@contextmanager
def lock(case_dir):
    folder=home(case_dir);folder.mkdir(parents=True,exist_ok=True,mode=0o700)
    path=folder/'write.lock'
    try:fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:raise ValueError('工作区正在写入或留有中断锁；先核实写入进程，不能覆盖状态')
    try:
        os.write(fd,str(os.getpid()).encode());os.close(fd);yield
    finally:path.unlink(missing_ok=True)

def commit(case_dir,state,action,details):
    # Preserve the original on the first mutation of a pre-tracking workspace.
    prior_path=home(case_dir)/'state.json'
    if prior_path.is_file():
        prior=read(prior_path)
        if 'dependency_tracking_version' not in prior:
            backup=home(case_dir)/'backups/state-before-dependency-tracking.json'
            if not backup.exists():write(backup,prior)
    state['dependency_tracking_version']=1
    state['revision']+=1;state['updated_at']=now()
    state['events'].append({'revision':state['revision'],'time':state['updated_at'],'action':action,'details':details})
    write(home(case_dir)/'state.json',state)

def init(case_dir,case_id,role,stage):
    with lock(case_dir):
        if (home(case_dir)/'state.json').exists():raise ValueError('工作区已存在，使用status继续，不重置')
        s={'schema_version':1,'revision':0,'case_id':case_id,'role':role,'stage':stage,'documents':{},'read_pages':{},'evidence':{},'issues':{},'legal_sources':{},'deliverables':{},'pending':[],'events':[]}
        commit(case_dir,s,'init',{'role':role,'stage':stage})
    return {'case_id':case_id,'revision':s['revision'],'workspace':str(home(case_dir))}

def expected(s,revision):
    if s['revision']!=revision:raise ValueError(f'状态已变更：当前revision={s["revision"]}，请重新读取后合并')

def cached(case_dir,doc,version=None):
    v=doc['versions'][version or doc['active_version']]
    p=home(case_dir)/v['cache']
    if digest(p)!=v['cache_sha256']:raise ValueError('提取缓存指纹变化，请回查来源并重新登记')
    return read(p)

def ingest(case_dir,source,extraction,revision):
    source=Path(source).resolve();payload=read(extraction);count=payload.get('pageCount');pages=payload.get('pages')
    if type(count)!=int or count<1 or not isinstance(pages,list):raise ValueError('提取JSON需包含pageCount及pages')
    if payload.get('source')!=source.name:raise ValueError('提取JSON的source与原文件名不符，先确认来源对应')
    seen=set();normalized=[]
    for p in pages:
        number=p.get('pdfPage')
        if type(number)!=int or not 1<=number<=count or number in seen or not isinstance(p.get('text'),str):raise ValueError('页码重复、越界或文字字段无效')
        seen.add(number);row=dict(p);row['text_sha256']=text_digest(row['text']);normalized.append(row)
    source_hash=digest(source)
    if payload.get('source_sha256')!=source_hash:raise ValueError('提取结果未绑定当前原文件指纹；用extract_case.py生成，旧缓存先核原文件对应版本')
    with lock(case_dir):
        s=load(case_dir);expected(s,revision)
        doc_id=next((k for k,v in s['documents'].items() if v['source_path']==str(source)),None)
        if doc_id is None:doc_id='DOC-'+str(len(s['documents'])+1).zfill(4);s['documents'][doc_id]={'source_path':str(source),'versions':{}}
        doc=s['documents'][doc_id];version=source_hash
        prior=cached(case_dir,doc,version) if version in doc['versions'] else None
        if prior and prior['pageCount']!=count:raise ValueError('同一源文件的总页数冲突')
        merged={p['pdfPage']:p for p in prior['pages']} if prior else {}
        merged.update({p['pdfPage']:p for p in normalized})
        data={'source':source.name,'source_sha256':source_hash,'pageCount':count,'pages':[merged[n] for n in sorted(merged)]}
        content_hash=text_digest(json.dumps(data,ensure_ascii=False,sort_keys=True))
        rel=Path('cache')/f'{doc_id}-{version[:12]}-{content_hash[:12]}.json'
        write(home(case_dir)/rel,data)
        doc['versions'][version]={'page_count':count,'cache':str(rel),'cache_sha256':digest(home(case_dir)/rel),'source_sha256':source_hash}
        doc['active_version']=version
        commit(case_dir,s,'ingest',{'document_id':doc_id,'source_version':version,'imported_pages':sorted(seen),'extracted_pages':len(merged)})
    return {'revision':s['revision'],'document_id':doc_id,'version':version,'extracted_pages':len(merged),'total_pages':count,'note':'导入没有增加已核读页；OCR变化或源版本变化需重新核读'}

def ref_page(case_dir,s,ref,memo=None):
    doc=s['documents'].get(ref.get('document_id'))
    if not doc or ref.get('version')!=doc['active_version']:raise ValueError('证据引用缺文档或不是当前源版本')
    if memo is None:memo={}
    key=(ref['document_id'],doc['active_version'])
    if key not in memo:
        if not Path(doc['source_path']).is_file() or digest(doc['source_path'])!=doc['active_version']:raise ValueError('原文件缺失或变化，不能为当前源确认引用')
        memo[key]={p['pdfPage']:p for p in cached(case_dir,doc)['pages']}
    page=memo[key].get(ref.get('page'))
    if not page or page.get('method')=='unavailable' or page.get('error'):raise ValueError('引用页未提取或不可用')
    return page

DEPENDENCIES={'evidence_ids':'evidence','legal_source_ids':'legal_sources','issue_ids':'issues'}

def fingerprint(record):
    return text_digest(json.dumps(record,ensure_ascii=False,sort_keys=True,separators=(',',':')))

def store_record(s,section,key,record):
    """No-op writes retain the record revision; substantive changes invalidate users."""
    record=dict(record);record.pop('record_revision',None)
    old=s[section].get(key,{})
    old_body={k:v for k,v in old.items() if k!='record_revision'}
    if record==old_body:
        s[section][key]=dict(old)
    else:
        s[section][key]={**record,'record_revision':s['revision']+1}

def dependency_ids(s,section,record):
    result={}
    for field,target in DEPENDENCIES.items():
        if field not in record:continue
        if section=='issues' and target=='issues':raise ValueError('争点只引用证据或法源，不引用其他争点')
        ids=record[field]
        if not isinstance(ids,list) or any(not isinstance(i,str) or not i for i in ids) or len(ids)!=len(set(ids)):
            raise ValueError(field+'需为不重复的编号列表')
        if any(i not in s[target] for i in ids):raise ValueError(field+'引用了不存在的编号')
        if ids:result[target]=ids
    return result

def evidence_problems(case_dir,s,record,memo):
    reasons=[]
    if not record.get('source_refs'):return ['证据缺原卷引用']
    for ref in record['source_refs']:
        try:
            page=ref_page(case_dir,s,ref,memo)
            if ref.get('text_sha256')!=page['text_sha256']:raise ValueError('OCR文本已变化')
        except (ValueError,OSError,KeyError) as ex:reasons.append(str(ex))
    return list(dict.fromkeys(reasons))

def dependency_review(case_dir,s,section,key,memo):
    """Read-only dependency freshness, never a finding of factual/legal correctness."""
    record=s[section][key];reasons=[]
    try:ids=dependency_ids(s,section,record)
    except ValueError as ex:return {'state':'needs_review','reasons':[str(ex)]}
    snapshot=record.get('dependency_snapshot')
    registered=isinstance(snapshot,dict) and snapshot.get('version')==1 and bool(snapshot.get('records'))
    if not registered:reasons.append('依赖未登记；需实际复核后登记')
    else:
        expected={target:set(values) for target,values in snapshot['records'].items()}
        if expected!={target:set(values) for target,values in ids.items()}:
            reasons.append('依赖编号已变化，尚未复核')
    for target,values in ids.items():
        for identity in values:
            current=s[target][identity]
            if registered and snapshot['records'].get(target,{}).get(identity)!=fingerprint(current):
                reasons.append(target+'/'+identity+'记录版本已变化')
            if target=='evidence':
                reasons.extend('evidence/'+identity+': '+reason for reason in evidence_problems(case_dir,s,current,memo))
            elif target=='issues':
                upstream=dependency_review(case_dir,s,'issues',identity,memo)
                if upstream['state']!='dependency_current':
                    reasons.append('issues/'+identity+': '+upstream['state'])
    if section=='deliverables':
        path=Path(record['path'])
        if not path.is_file() or digest(path)!=record.get('sha256'):reasons.append('交付物缺失或已变化')
        if registered and snapshot.get('artifact')!={'path':record['path'],'sha256':record.get('sha256')}:
            reasons.append('成果路径或文件版本未按当前内容复核')
    reasons=list(dict.fromkeys(reasons))
    state='dependencies_unregistered' if not registered else 'needs_review' if reasons else 'dependency_current'
    return {'state':state,'reasons':reasons}

def track_record(case_dir,s,section,key,record,memo):
    record=dict(record)
    review=record.pop('review_dependencies',False)
    if type(review)!=bool:raise ValueError('review_dependencies需为布尔值')
    ids=dependency_ids(s,section,record)
    # Never trust a caller-supplied snapshot or silently renew an old one.
    record.pop('dependency_snapshot',None)
    prior=s[section].get(key,{})
    if 'dependency_snapshot' in prior:record['dependency_snapshot']=prior['dependency_snapshot']
    if review:
        if not ids:raise ValueError('实际复核须登记至少一项证据、法源或争点依赖')
        for target,values in ids.items():
            for identity in values:
                if target=='evidence' and evidence_problems(case_dir,s,s[target][identity],memo):
                    raise ValueError('依赖证据来源或文字已变化，先复核：'+identity)
                if target=='issues' and dependency_review(case_dir,s,target,identity,memo)['state']!='dependency_current':
                    raise ValueError('依赖争点尚待复核或未登记：'+identity)
        record['dependency_snapshot']={'version':1,'records':{target:{identity:fingerprint(s[target][identity]) for identity in values} for target,values in ids.items()}}
        if section=='deliverables':
            record['dependency_snapshot']['artifact']={'path':record['path'],'sha256':record['sha256']}
    store_record(s,section,key,record)

def update(case_dir,patch_file,revision):
    patch=read(patch_file)
    if not isinstance(patch,dict) or set(patch)-{'read','evidence','issues','pending','stage','legal_sources','deliverables'}:raise ValueError('含未知更新字段')
    with lock(case_dir):
        s=load(case_dir);expected(s,revision);memo={}
        if 'stage' in patch:
            if not isinstance(patch['stage'],str):raise ValueError('stage需为实际阶段文字')
            s['stage']=patch['stage']
        if 'pending' in patch:
            if not isinstance(patch['pending'],list) or any(not isinstance(x,str) for x in patch['pending']):raise ValueError('pending需为文字列表')
            s['pending']=patch['pending']
        for batch in patch.get('read',[]):
            for n in batch['pages']:
                ref={'document_id':batch['document_id'],'version':batch['version'],'page':n};page=ref_page(case_dir,s,ref,memo)
                if page.get('reviewRequired') and n not in batch.get('image_checked_pages',[]):raise ValueError('OCR或待复核页须登记实际回看原页，不能仅凭提取标已读')
                key=f'{batch["document_id"]}:{batch["version"]}:{n}'
                s['read_pages'][key]={'text_sha256':page['text_sha256'],'checked_at':now()}
        for key,record in patch.get('evidence',{}).items():
            if not record.get('source_refs'):raise ValueError('证据记录需有source_refs，不能脱离原卷定位')
            refs=[]
            for ref in record['source_refs']:
                page=ref_page(case_dir,s,ref,memo);refs.append({**ref,'text_sha256':page['text_sha256']})
            store_record(s,'evidence',key,{**record,'source_refs':refs})
        for key,record in patch.get('legal_sources',{}).items():
            if not all(record.get(x) for x in ('title','url','checked_on','scope','status')):raise ValueError('法源记录缺名称、地址、核查日期、适用范围或实际状态')
            if not re.match(r'^https?://',record['url']):raise ValueError('法源地址格式无效')
            store_record(s,'legal_sources',key,record)
        for key,record in patch.get('issues',{}).items():
            track_record(case_dir,s,'issues',key,record,memo)
        for key,record in patch.get('deliverables',{}).items():
            p=Path(record['path']).resolve()
            if not p.is_file():raise ValueError('交付物尚未保存')
            track_record(case_dir,s,'deliverables',key,{**record,'path':str(p),'sha256':digest(p)},memo)
        for doc_id,version in memo:
            if digest(s['documents'][doc_id]['source_path'])!=version:raise ValueError('确认过程中原文件变化，未保存检查点')
        commit(case_dir,s,'checkpoint',{'sections':sorted(patch),'evidence_ids':sorted(patch.get('evidence',{})),'issue_ids':sorted(patch.get('issues',{}))})
    return {'revision':s['revision'],'updated_sections':sorted(patch)}

def status(case_dir):
    s=load(case_dir);docs=[];warnings=[];memo={}
    for identity,doc in s['documents'].items():
        active=doc['active_version'];p=Path(doc['source_path'])
        integrity='missing' if not p.is_file() else 'current' if digest(p)==active else 'changed'
        data=cached(case_dir,doc);read_count=0
        for page in data['pages']:
            mark=s['read_pages'].get(f'{identity}:{active}:{page["pdfPage"]}')
            read_count+=bool(mark and mark['text_sha256']==page['text_sha256'])
        if integrity!='current':warnings.append({'document_id':identity,'source':integrity,'impact':'原版本判断需复核；不得宣称当前源文件已读完'})
        docs.append({'document_id':identity,'source_name':p.name,'version':active,'source_integrity':integrity,'total_pages':data['pageCount'],'extracted_pages':len(data['pages']),'reviewed_current_version_pages':read_count if integrity=='current' else 0,'historical_reviewed_pages':read_count if integrity!='current' else 0})
    for identity,e in s['evidence'].items():
        for ref in e['source_refs']:
            try:
                page=ref_page(case_dir,s,ref,memo)
                if ref.get('text_sha256')!=page['text_sha256']:raise ValueError('OCR文本已变化')
            except ValueError as ex:warnings.append({'evidence_id':identity,'issue':str(ex)})
    reviews={'issues':{},'deliverables':{}}
    for section,label in [('issues','issue_id'),('deliverables','deliverable_id')]:
        for identity in s[section]:
            review=dependency_review(case_dir,s,section,identity,memo);reviews[section][identity]=review
            if review['state']!='dependency_current':warnings.append({label:identity,'issue':'；'.join(review['reasons']),'review_state':review['state']})
    return {'case_id':s['case_id'],'role':s['role'],'stage':s['stage'],'revision':s['revision'],'documents':docs,'evidence_count':len(s['evidence']),'issue_count':len(s['issues']),'legal_source_count':len(s['legal_sources']),'pending':s['pending'],'warnings':warnings,'dependency_reviews':reviews,'events':len(s['events']),'state_path':str(home(case_dir)/'state.json'),'scope':'记录与依赖版本检查；dependency_current仅指已登记依赖未变，不证明实际已读、事实属实、法源有效或已核尽新材料'}

def search(case_dir,query,limit):
    s=load(case_dir);terms=query.casefold().split();found=[];coverage=[]
    if not terms:raise ValueError('查询词不能为空')
    for identity,doc in s['documents'].items():
        source=Path(doc['source_path']);integrity='missing' if not source.is_file() else 'current' if digest(source)==doc['active_version'] else 'changed'
        data=cached(case_dir,doc);coverage.append({'document_id':identity,'source_integrity':integrity,'extracted':len(data['pages']),'total':data['pageCount']})
        for p in data['pages']:
            text=p['text'];fold=text.casefold()
            if not all(t in fold for t in terms):continue
            at=min(fold.index(t) for t in terms);found.append({'document_id':identity,'version':doc['active_version'],'source':doc['source_path'],'source_integrity':integrity,'pdfPage':p['pdfPage'],'pdfPageLabel':p.get('pdfPageLabel'),'method':p.get('method'),'reviewRequired':p.get('reviewRequired'),'snippet':text[max(0,at-70):at+180]})
    return {'matched':len(found),'results':found[:limit],'coverage':coverage,'note':'仅检索已提取文字；无命中不等于原卷不存在，OCR结果需回原页核对'}

def compare(case_dir,key):
    s=load(case_dir);rows=[{'evidence_id':i,**r} for i,r in s['evidence'].items() if r.get('comparison_key')==key]
    return {'comparison_key':key,'rows':rows,'warnings':status(case_dir)['warnings'],'different_values':len({json.dumps(r.get('value'),ensure_ascii=False,sort_keys=True) for r in rows})>1,'note':'按人工已登记的同一命题比较字符串/数值；差异只是候选，须核口径、来源独立性和事实范围'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--case-dir',type=Path,required=True)
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('init');q.add_argument('--case-id',required=True);q.add_argument('--role',default='待核');q.add_argument('--stage',default='待核')
    q=sub.add_parser('ingest');q.add_argument('--source',type=Path,required=True);q.add_argument('--extraction',type=Path,required=True);q.add_argument('--expected-revision',type=int,required=True)
    q=sub.add_parser('checkpoint');q.add_argument('--update',type=Path,required=True);q.add_argument('--expected-revision',type=int,required=True)
    sub.add_parser('status');q=sub.add_parser('search');q.add_argument('query');q.add_argument('--limit',type=int,default=8)
    q=sub.add_parser('compare');q.add_argument('--key',required=True)
    a=p.parse_args()
    try:
        if a.command=='init':result=init(a.case_dir,a.case_id,a.role,a.stage)
        elif a.command=='ingest':result=ingest(a.case_dir,a.source,a.extraction,a.expected_revision)
        elif a.command=='checkpoint':result=update(a.case_dir,a.update,a.expected_revision)
        elif a.command=='status':result=status(a.case_dir)
        elif a.command=='compare':result=compare(a.case_dir,a.key)
        else:
            if not 1<=a.limit<=50:raise ValueError('limit范围1—50')
            result=search(a.case_dir,a.query,a.limit)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as ex:
        print(json.dumps({'error':str(ex)},ensure_ascii=False),file=sys.stderr);return 2

if __name__=='__main__':sys.exit(main())
