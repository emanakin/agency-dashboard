import importlib.util
import json
import sqlite3
import tempfile
import unittest
from unittest import mock
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/research.py'
spec=importlib.util.spec_from_file_location('research',SCRIPT)
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)


class LedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.db=r.connect(self.root)
        self.batch={'schema_version':1,'batch_id':'synthetic-test','sources':[{'id':'test-source','url':'https://example.org/apply','title':'Synthetic','source_type':'official','checked_at':'2026-12-06T00:00:00+00:00','summary':'Synthetic acceptance instruction'}],
            'organizations':[{'id':'test-org','name':'=FAKE()','kind':'agency','website':'https://example.org','country':'CA','city':'Toronto','categories':['film_tv'],'verification_status':'official_verified','activity_status':'official_site_present','source_ids':['test-source']}],
            'jobs':[{'id':'test-job','kind':'verify','scope':'Synthetic','instruction':'Test only'}]}

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def ingest(self,batch=None,name='batch.json'):
        target=self.root/name
        target.write_text(json.dumps(batch or self.batch),encoding='utf-8')
        return r.ingest(self.db,target)

    def test_idempotence_and_changed_batch_rejected(self):
        self.ingest()
        self.assertTrue(self.ingest()['already_imported'])
        self.assertEqual(len(r.rows(self.db,'organizations')),1)
        self.batch['summary']='changed'
        with self.assertRaises(ValueError):self.ingest()

    def test_invalid_reference_commits_nothing(self):
        self.batch['organizations'][0]['source_ids']=['missing']
        with self.assertRaises(ValueError):self.ingest()
        self.assertEqual(self.db.execute('SELECT count(*) FROM records').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM batches').fetchone()[0],0)

    def test_directory_cannot_establish_open_route(self):
        self.batch['sources'][0]['source_type']='industry_directory'
        self.batch['organizations'][0]['verification_status']='directory_only'
        self.batch['routes']=[{'id':'test-route','organization_id':'test-org','category':'film_tv','channel':'email','status':'open','url':'https://example.org/apply','email':'submit@example.org','requirements':'Synthetic','source_ids':['test-source']}]
        with self.assertRaises(ValueError):self.ingest()

    def test_leases_and_owner_validation(self):
        self.ingest()
        self.assertEqual(r.claim(self.db,'worker-one',45)['id'],'test-job')
        self.assertIsNone(r.claim(self.db,'worker-two',45))
        with self.assertRaises(ValueError):r.finish(self.db,'test-job','worker-two','wrong')
        with self.db:self.db.execute("UPDATE jobs SET lease_until='2000-01-01T00:00:00+00:00'")
        self.assertEqual(r.claim(self.db,'worker-two',45)['attempts'],2)
        r.finish(self.db,'test-job','worker-two','complete')
        self.assertEqual(r.status(self.db)['jobs'],{'done':1})

    def test_export_formula_escape_manifest_and_checkpoint(self):
        self.ingest()
        saved=r.checkpoint(self.db,self.root,'Synthetic saved','Next synthetic action')
        folder=self.root/saved['export']
        self.assertIn("'=FAKE()",(folder/'organizations.csv').read_text(encoding='utf-8-sig'))
        manifest=json.loads((self.root/'exports/LATEST.json').read_text())
        self.assertEqual(next(x for x in manifest['files'] if x['path']=='organizations.csv')['rows'],1)
        for entry in manifest['files']:
            self.assertEqual(r.hashlib.sha256((folder/entry['path']).read_bytes()).hexdigest(),entry['sha256'])
        self.assertIn('Next synthetic action',(self.root/'state/HANDOFF.md').read_text())

    def test_failed_sql_batch_rolls_back(self):
        self.batch['jobs'].append({'id':'invalid-job','kind':None,'scope':'X','instruction':'bad'})
        with self.assertRaises(sqlite3.IntegrityError):self.ingest()
        self.assertEqual(self.db.execute('SELECT count(*) FROM records').fetchone()[0],0)

    def test_source_observation_cannot_be_rewritten(self):
        self.ingest()
        correction={'schema_version':1,'batch_id':'correction','sources':[dict(self.batch['sources'][0],summary='Changed history')]}
        with self.assertRaises(ValueError):self.ingest(correction,'correction.json')
        self.assertEqual(r.rows(self.db,'sources')[0]['summary'],'Synthetic acceptance instruction')

    def test_failed_export_does_not_publish_partial_snapshot(self):
        self.ingest()
        old=r.export_snapshot(self.db,self.root)
        correction={'schema_version':1,'batch_id':'correction','organizations':[dict(self.batch['organizations'][0],name='Updated synthetic agency')]}
        self.ingest(correction,'correction.json')
        original=r.atomically
        def fail_json(path,content):
            if path.name=='records.json':raise OSError('Synthetic disk failure')
            return original(path,content)
        with mock.patch.object(r,'atomically',side_effect=fail_json):
            with self.assertRaises(OSError):r.export_snapshot(self.db,self.root)
        self.assertEqual(json.loads((self.root/'exports/LATEST.json').read_text())['snapshot_id'],old['snapshot_id'])


if __name__=='__main__':unittest.main()
