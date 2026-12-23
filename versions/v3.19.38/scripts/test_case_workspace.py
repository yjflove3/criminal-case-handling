#!/usr/bin/env python3
"""Synthetic regression tests; no real dossiers, OCR or legal determinations."""
import json
from pathlib import Path
import tempfile
import unittest
import case_workspace as cw

class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.source=self.root/'synthetic.txt'
        self.extract=self.root/'extraction.json';self.patch=self.root/'patch.json'
        cw.init(self.root,'SYNTHETIC','律师','模拟')
        self.source.write_text('source v1');self.ingest('20:00')
        self.report=self.root/'report.md';self.report.write_text('Synthetic conclusion 20:00')
        self.save({'evidence':{'E1':self.evidence('20:00')},
                   'legal_sources':{'L1':self.law('v1')}})
    def state(self):return cw.load(self.root)
    def save(self,data):
        self.patch.write_text(json.dumps(data));return cw.update(self.root,self.patch,self.state()['revision'])
    def law(self,version):return {'title':'Synthetic rule '+version,'url':'https://example.invalid/rule','checked_on':'2026-12-20','scope':'simulation','status':'test-only'}
    def ingest(self,text,**extra):
        self.extract.write_text(json.dumps({'source':self.source.name,'source_sha256':cw.digest(self.source),'pageCount':2,'pages':[{'pdfPage':1,'text':text,**extra}]}))
        return cw.ingest(self.root,self.source,self.extract,self.state()['revision'])
    def evidence(self,text):
        d=self.state()['documents']['DOC-0001']
        return {'summary':text,'source_refs':[{'document_id':'DOC-0001','version':d['active_version'],'page':1}]}
    def issue(self,**extra):return {'question':'time','conclusion':'20:00','status':'已核','evidence_ids':['E1'],'legal_source_ids':['L1'],**extra}
    def deliverable(self,**extra):return {'path':str(self.report),'purpose':'simulation','issue_ids':['I1'],**extra}
    def reviewed(self):
        self.save({'issues':{'I1':self.issue(review_dependencies=True)},'deliverables':{'D1':self.deliverable(review_dependencies=True)}})
    def info(self,kind,key):return cw.status(self.root)['dependency_reviews'][kind][key]
    def test_01_source_change_reaches_issue_and_report(self):
        self.reviewed();self.source.write_text('source v2')
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_02_refreshing_evidence_does_not_clear_old_conclusion(self):
        self.reviewed();self.source.write_text('source v2');self.ingest('21:00')
        self.save({'evidence':{'E1':self.evidence('21:00')}})
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
        self.assertEqual(self.state()['issues']['I1']['conclusion'],'20:00')
        self.assertEqual(self.report.read_text(),'Synthetic conclusion 20:00')
    def test_03_ocr_correction_reaches_dependencies(self):
        self.reviewed();self.ingest('21:00',reviewRequired=True)
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_04_same_id_evidence_edit_reaches_dependents(self):
        self.reviewed();self.save({'evidence':{'E1':self.evidence('new interpretation')}})
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_05_legal_source_change_reaches_dependents(self):
        self.reviewed();self.save({'legal_sources':{'L1':self.law('v2')}})
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_06_explicit_review_clears_only_reviewed_items(self):
        self.reviewed();self.save({'evidence':{'E1':self.evidence('21:00')}})
        self.save({'issues':{'I1':self.issue(conclusion='21:00',review_dependencies=True)}})
        self.assertEqual(self.info('issues','I1')['state'],'dependency_current')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
        self.report.write_text('Synthetic conclusion 21:00')
        self.save({'deliverables':{'D1':self.deliverable(review_dependencies=True)}})
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')
    def test_07_plain_resave_does_not_renew_snapshot(self):
        self.reviewed();self.save({'evidence':{'E1':self.evidence('21:00')}})
        self.save({'issues':{'I1':self.issue()},'deliverables':{'D1':self.deliverable()}})
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_08_unrelated_and_identical_updates_do_not_invalidate(self):
        self.reviewed();self.save({'evidence':{'E2':self.evidence('unrelated'),'E1':self.evidence('20:00')}})
        self.assertEqual(self.info('issues','I1')['state'],'dependency_current')
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')
    def test_09_legacy_state_readonly_then_backed_up(self):
        self.save({'issues':{'I1':self.issue()},'deliverables':{'D1':self.deliverable()}})
        s=self.state();s.pop('dependency_tracking_version',None)
        path=cw.home(self.root)/'state.json';cw.write(path,s);before=path.read_bytes()
        self.assertEqual(self.info('issues','I1')['state'],'dependencies_unregistered')
        self.assertEqual(self.info('deliverables','D1')['state'],'dependencies_unregistered')
        self.assertEqual(path.read_bytes(),before)
        self.save({'pending':['follow up']})
        backup=cw.home(self.root)/'backups/state-before-dependency-tracking.json'
        self.assertEqual(json.loads(backup.read_text()),s)
        self.save({'pending':[]});self.assertEqual(json.loads(backup.read_text()),s)
    def test_10_review_rejects_stale_evidence_without_writing(self):
        self.reviewed();self.source.write_text('changed')
        before=self.state()
        with self.assertRaises(ValueError):self.save({'issues':{'I1':self.issue(review_dependencies=True)}})
        self.assertEqual(self.state(),before)
    def test_11_report_cannot_approve_unreviewed_issue(self):
        self.save({'issues':{'I1':self.issue()}})
        with self.assertRaises(ValueError):self.save({'deliverables':{'D1':self.deliverable(review_dependencies=True)}})
    def test_12_unknown_dependency_rejected_atomically(self):
        before=self.state()
        with self.assertRaises(ValueError):self.save({'pending':['changed'],'issues':{'I1':self.issue(legal_source_ids=['missing'],review_dependencies=True)}})
        self.assertEqual(self.state(),before)
    def test_13_missing_or_empty_dependencies_cannot_be_certified(self):
        with self.assertRaises(ValueError):self.save({'issues':{'I1':{'question':'x','review_dependencies':True}}})
        with self.assertRaises(ValueError):self.save({'issues':{'I1':self.issue(evidence_ids='E1',review_dependencies=True)}})
    def test_14_direct_report_dependencies_and_file_change(self):
        self.save({'deliverables':{'D1':{'path':str(self.report),'evidence_ids':['E1'],'legal_source_ids':['L1'],'review_dependencies':True}}})
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')
        self.report.write_text('edited outside')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_15_reading_and_revision_guards_remain(self):
        status=cw.status(self.root);self.assertEqual(status['documents'][0]['reviewed_current_version_pages'],0)
        self.assertEqual(status['documents'][0]['total_pages'],2)
        self.patch.write_text('{}')
        with self.assertRaises(ValueError):cw.update(self.root,self.patch,0)
        self.ingest('OCR',reviewRequired=True);d=self.state()['documents']['DOC-0001']
        with self.assertRaises(ValueError):self.save({'read':[{'document_id':'DOC-0001','version':d['active_version'],'pages':[1]}]})
    def test_16_changed_dependency_list_requires_review(self):
        self.reviewed();self.save({'evidence':{'E2':self.evidence('other')}})
        self.save({'issues':{'I1':self.issue(evidence_ids=['E2'])}})
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
    def test_17_law_and_issue_can_be_reviewed_in_same_checkpoint(self):
        self.reviewed();self.save({'legal_sources':{'L1':self.law('v2')},'issues':{'I1':self.issue(review_dependencies=True)}})
        self.assertEqual(self.info('issues','I1')['state'],'dependency_current')
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
    def test_18_noop_resave_and_reverted_evidence(self):
        self.reviewed();self.save({'issues':{'I1':self.issue(review_dependencies=True)}})
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')
        self.save({'evidence':{'E1':self.evidence('21:00')}})
        self.save({'evidence':{'E1':self.evidence('20:00')}})
        self.assertEqual(self.info('issues','I1')['state'],'needs_review')
    def test_19_resave_cannot_approve_changed_report_file(self):
        self.reviewed();self.report.write_text('changed report')
        self.save({'deliverables':{'D1':self.deliverable()}})
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
        self.save({'deliverables':{'D1':self.deliverable(review_dependencies=True)}})
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')
    def test_20_path_change_requires_review_even_for_same_bytes(self):
        self.reviewed();other=self.root/'other.md';other.write_bytes(self.report.read_bytes())
        self.save({'deliverables':{'D1':self.deliverable(path=str(other))}})
        self.assertEqual(self.info('deliverables','D1')['state'],'needs_review')
        self.save({'deliverables':{'D1':self.deliverable(path=str(other),review_dependencies=True)}})
        self.assertEqual(self.info('deliverables','D1')['state'],'dependency_current')

if __name__=='__main__':unittest.main(verbosity=2)
