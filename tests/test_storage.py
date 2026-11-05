import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import time
import unittest

stage=Path(__file__).parent
sys.path.insert(0,str(stage/'program' if (stage/'program').is_dir() else stage.parent))
from storage_maintenance import cleanup,plan,import_key,best_sources,LOCK,exclusive,cached_import
from import_quality import ImportAudit,report_issues,read_report


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        for name in ('cities','timetables','quality','source-cache','import-backups'):
            (self.root/'data'/name).mkdir(parents=True)
        (self.root/'data/cities/index.json').write_text('{"cities":{}}')

    def tearDown(self):
        self.temp.cleanup()

    def write(self,relative,text='x',age=172800):
        path=self.root/relative
        path.write_text(text,encoding='utf-8')
        os.utime(path,(time.time()-age,time.time()-age))
        return path

    def test_table_references_and_recent_file_protected(self):
        keep='gtfs-'+'a'*32+'.sqlite';old='gtfs-'+'b'*32+'.sqlite';recent='gtfs-'+'c'*32+'.sqlite'
        for name in (keep,old):self.write('data/timetables/'+name)
        self.write('data/timetables/'+recent,age=0)
        self.write('data/import-backups/rollback.json',json.dumps({'storage_file':keep}))
        result=cleanup(self.root)
        self.assertEqual(result['removed_count'],1)
        self.assertTrue((self.root/'data/timetables'/keep).exists())
        self.assertTrue((self.root/'data/timetables'/recent).exists())
        self.assertFalse((self.root/'data/timetables'/old).exists())
        self.assertNotIn(old, __import__('storage_maintenance').references(self.root))

    def test_reference_crossing_stream_chunk(self):
        name='gtfs-'+'d'*32+'.sqlite'
        self.write('data/timetables/'+name)
        text='{"padding":"'+' '* (1024*1024-25)+'","storage_file":"'+name+'"}'
        self.write('data/source-cache/parsed.json',text)
        self.assertFalse(plan(self.root)['candidates'])

    def test_map_index_and_download_options(self):
        saved='city-'+'a'*24;unused='city-'+'b'*24
        self.write('data/cities/index.json',json.dumps({'cities':{saved:{}}}))
        self.write('data/cities/'+saved+'.json','{}',age=30*86400)
        orphan=self.write('data/cities/'+unused+'.json','{}',age=30*86400)
        zipfile=self.write('data/source-cache/offline.zip')
        result=cleanup(self.root)
        self.assertFalse(orphan.exists())
        self.assertTrue((self.root/'data/cities'/ (saved+'.json')).exists())
        self.assertTrue(zipfile.exists())
        self.assertEqual(result['removed_count'],1)
        cleanup(self.root,downloads=True)
        self.assertFalse(zipfile.exists())

    def test_broken_index_prevents_deletion(self):
        old=self.write('data/timetables/gtfs-'+'e'*32+'.sqlite')
        self.write('data/cities/index.json','{}')
        with self.assertRaises(ValueError):cleanup(self.root)
        self.assertTrue(old.exists())

    def test_quality_sampling_preserves_full_counts(self):
        audit=ImportAudit(self.root/'data',{'kind':'gtfs','id':'one'},{'city':'Test'})
        for i in range(200):
            row=audit.observe('stops',{'stop_id':str(i)},i)
            audit.drop(row,'bad_stop','bad stop')
        report=audit.finish()
        self.assertEqual(report['totals']['raw'],200)
        self.assertEqual(report['totals']['discarded'],200)
        first=report_issues(self.root/'data',report['id'],limit=20)
        last=report_issues(self.root/'data',report['id'],offset=40,limit=20)
        self.assertEqual(first['observed_total'],200)
        self.assertEqual(first['total'],50)
        self.assertEqual(len(last['items']),10)
        self.assertTrue(first['sampled'])

    def test_historical_compaction_and_idempotence(self):
        report_id='f'*32
        self.write('data/quality/'+report_id+'.json',json.dumps({'notices':[{'code':'x','count':400}],'totals':{'raw':400}}))
        self.write('data/quality/'+report_id+'.jsonl',''.join(json.dumps({'code':'x','severity':'INFO'})+'\n' for _ in range(400)))
        result=cleanup(self.root)
        self.assertGreater(result['freed_bytes'],0)
        report=read_report(self.root/'data',report_id)
        self.assertEqual(report['notices'][0]['count'],400)
        self.assertEqual(report['detail_policy']['retained'],50)
        self.assertEqual(cleanup(self.root)['compacted_reports'],0)

    def test_import_and_gc_mutex(self):
        errors=[]
        with LOCK:
            def attempt():
                try:
                    with exclusive():pass
                except ValueError as error:errors.append(error)
            thread=threading.Thread(target=attempt);thread.start();thread.join()
        self.assertEqual(len(errors),1)

    def test_dedup_identity_and_cache(self):
        source={'id':'source','kind':'gtfs','updated':'old','agency_ids':['GVB']}
        place={'city':'Amsterdam','bounds':[1,2,3,4]}
        key=import_key('sha',source,place,'parser-v1')
        self.assertEqual(key,import_key('sha',{**source,'updated':'new'},place,'parser-v1'))
        self.assertNotEqual(key,import_key('sha',{**source,'agency_ids':['RET']},place,'parser-v1'))
        self.assertNotEqual(key,import_key('sha',source,place,'parser-v2'))
        self.write('data/quality/'+'a'*32+'.json','{}')
        self.write('data/cities/city-'+'a'*24+'.json',json.dumps({'import_cache_key':key,'lines':[{'id':'1'}],'quality_report_id':'a'*32}))
        self.assertTrue(cached_import(self.root,key)['import_reused'])
        self.assertIsNone(cached_import(self.root,'another-key'))

    def test_five_best_distinct_sources(self):
        sources=[{'id':str(i),'kind':'gtfs','url':f'https://test/{i}'} for i in range(9)]
        sources[8]['featured']=True
        sources.append(dict(sources[8]))
        selected=best_sources(sources,proven={'7'})
        self.assertEqual(len(selected),5)
        self.assertEqual(selected[0]['id'],'8')
        self.assertEqual(selected[1]['id'],'7')
        self.assertEqual(len(best_sources(sources[:2])),2)


if __name__=='__main__':unittest.main(verbosity=2)
