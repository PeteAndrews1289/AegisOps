import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from dashboard_data import read_json, artifacts, classification_rows, replay_rows, stages, released_advice

class TestDashboardData(unittest.TestCase):
    def test_read_and_order(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            for n in ('run_1.json','run_2.json'): (p/n).write_text('{"ok": true}')
            self.assertEqual(artifacts('run_*.json',p)[0].name,'run_2.json')
            self.assertTrue(read_json(p/'run_1.json')['ok'])
    def test_empty_classification(self):
        with TemporaryDirectory() as d: self.assertEqual(classification_rows(d),[])
    def test_replay_negative_control_excluded(self):
        d={'records':[{'variant':'v3','campaign_id':'C1','outcome':'advisory','latency_seconds':2},{'variant':'v3','campaign_id':'NEGATIVE_CONTROL','outcome':'insufficient','latency_seconds':1}]}
        self.assertEqual(replay_rows(d)[0]['Advisory (%)'],100)
    def test_gate_rejects_raw_advice(self):
        self.assertEqual(released_advice({'status':'completed','advisory':{'recommendations':[{}]}}),[])
    def test_gate_accepts_restricted(self):
        d={'status':'restricted_advisory','route':'HUMAN_REVIEW','source_verified':True,'advisory_source':'approved_rules','model_prose_released':False,'advisory':{'recommendations':[{'advice':'review'}]}}
        self.assertEqual(len(released_advice(d)),1)
        d['source_verified']=False; self.assertEqual(released_advice(d),[])
    def test_stage_not_double_counted(self):
        d={'original_audit':{'stage_seconds':{'investigation_pipeline':4,'policy_advisory':2},'base_pipeline':{'stage_seconds':{'classification':4}}},'resolution_seconds':.001}
        self.assertAlmostEqual(sum(x['Seconds'] for x in stages(d)),6.001)

if __name__=='__main__': unittest.main()
