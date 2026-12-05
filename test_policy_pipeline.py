import json
import unittest
from unittest.mock import Mock
from policy_pipeline import run_policy_pipeline, generate_v3, V3_SYSTEM, V3_OPTIONS
from types import SimpleNamespace
from pipeline import AUTO, HUMAN


class TestPolicyPipeline(unittest.TestCase):
    def setUp(self):
        self.base = {'status': 'completed', 'validation_passed': True,
                     'campaign_id': 'C103', 'ticket': 'Conversions declined', 'route': HUMAN,
                     'classification': {'category': 'performance', 'priority': 'high'},
                     'review': {'report': {'campaign_id': 'C103'}, 'evidence': {
                         'recorded_changes': [{'event_id': 'EVT003', 'change_type': 'budget'}]}}}
        self.base_fn = Mock(return_value=self.base)
        ids = ['OPS-101', 'OPS-102', 'KPI-401', 'FIN-201', 'CHG-501', 'SEC-301']
        self.index = {'fingerprint': 'test', 'documents': [{'id': i, 'text': i} for i in ids]}
        self.index_fn = Mock(return_value=self.index)
        self.retrieve_fn = Mock(return_value=[{'id': 'OPS-101', 'text': 'OPS-101', 'score': .7}])
        self.generate_fn = Mock(return_value=json.dumps({'status': 'advisory', 'recommendations': [
            {'advice': 'Seek authorized approval', 'source_ids': ['FIN-201']}] }))

    def run_case(self):
        return run_policy_pipeline('C103', 'Conversions declined', base_fn=self.base_fn,
                                   index_fn=self.index_fn, retrieve_fn=self.retrieve_fn,
                                   generate_fn=self.generate_fn)

    def test_success(self):
        out = self.run_case()
        self.assertEqual(out['status'], 'completed')
        self.assertEqual(out['route'], HUMAN)
        self.assertEqual(out['policy_status'], 'advisory')

    def test_required_policies_added(self):
        out = self.run_case()
        self.assertEqual({p['id'] for p in out['passages']},
                         {'OPS-101','OPS-102','KPI-401','FIN-201','CHG-501'})
        self.assertEqual(len(out['semantic_hits']), 1)
        self.assertEqual(next(p for p in out['passages'] if p['id']=='FIN-201')['selection'], 'required_policy')

    def test_failed_base_skips_retrieval(self):
        self.base['status'] = 'failed'
        self.assertEqual(self.run_case()['status'], 'failed')
        self.index_fn.assert_not_called()
        self.generate_fn.assert_not_called()

    def test_stale_index_fails_closed(self):
        self.index_fn.side_effect = ValueError('Stale index')
        out = self.run_case()
        self.assertEqual(out['status'], 'failed')
        self.assertEqual(out['route'], HUMAN)
        self.generate_fn.assert_not_called()

    def test_invented_citation_rejected(self):
        self.generate_fn.return_value = json.dumps({'status': 'advisory', 'recommendations': [
            {'advice': 'Do something', 'source_ids': ['FAKE-999']}]})
        self.assertEqual(self.run_case()['policy_status'], 'failed')

    def test_insufficient_policy_fails_closed(self):
        self.generate_fn.return_value = '{"status":"insufficient","recommendations":[]}'
        out = self.run_case()
        self.assertEqual(out['status'], 'failed')
        self.assertEqual(out['policy_status'], 'insufficient')
        self.assertEqual(out['route'], HUMAN)

    def test_auto_base_still_advisory_only(self):
        self.base['route'] = AUTO
        out = self.run_case()
        self.assertEqual(out['base_route'], AUTO)
        self.assertEqual(out['route'], HUMAN)

    def test_missing_required_policy(self):
        self.index['documents'] = [d for d in self.index['documents'] if d['id'] != 'FIN-201']
        self.assertEqual(self.run_case()['status'], 'failed')
        self.generate_fn.assert_not_called()

    def test_scope_mismatch(self):
        self.base['review']['report']['campaign_id'] = 'C102'
        self.assertEqual(self.run_case()['status'], 'failed')
        self.index_fn.assert_not_called()


    def test_unsupported_complaint_advice_query(self):
        self.base['campaign_id'] = 'C102'
        self.base['ticket'] = 'Campaign seems worse'
        self.base['route'] = AUTO
        self.base['review']['report'] = {
            'campaign_id': 'C102',
            'percentage_changes': {'conversions': 1.25, 'spend_usd': 0.0},
            'event_ids': [], 'causation_status': 'unproven'}
        self.base['review']['evidence']['recorded_changes'] = []
        self.generate_fn.return_value = json.dumps({'status': 'advisory', 'recommendations': [
            {'advice': 'Check reporting freshness and ask for metrics and timeframe.',
             'source_ids': ['OPS-101']}]})
        out = run_policy_pipeline('C102', self.base['ticket'], base_fn=self.base_fn,
                                  index_fn=self.index_fn, retrieve_fn=self.retrieve_fn,
                                  generate_fn=self.generate_fn)
        self.assertEqual(out['status'], 'completed')
        self.assertEqual(out['base_route'], AUTO)
        self.assertEqual(out['route'], HUMAN)
        retrieval_query = json.loads(self.retrieve_fn.call_args.args[0])
        generation_query = json.loads(self.generate_fn.call_args.args[0])
        self.assertEqual(retrieval_query['validated_report'], generation_query['validated_report'])
        self.assertNotIn('insufficient operational evidence', retrieval_query['question'])
        self.assertEqual(retrieval_query, generation_query)
        self.assertEqual(out['policy_version'], 'v3')
        self.assertEqual(out['policy_system_prompt'], V3_SYSTEM)
        self.assertEqual(generation_query['validated_report']['event_ids'], [])
        self.assertEqual(out['required_policy_ids'], ['KPI-401', 'OPS-101', 'OPS-102'])
        self.assertEqual(out['advisory_query'], self.generate_fn.call_args.args[0])


    def test_v3_matches_replay_configuration(self):
        from policy_replay import V3_SYSTEM as REPLAY_SYSTEM, OPTIONS
        raw = '{"status":"insufficient","recommendations":[]}'
        chat = Mock(return_value=SimpleNamespace(done_reason='stop', message=SimpleNamespace(content=raw)))
        passages = [{'id': 'OPS-101', 'text': 'Check freshness.'}]
        self.assertEqual(generate_v3('query', passages, chat_fn=chat), raw)
        kwargs = chat.call_args.kwargs
        self.assertEqual(V3_SYSTEM, REPLAY_SYSTEM)
        self.assertEqual(V3_OPTIONS, OPTIONS)
        self.assertEqual(kwargs['options'], OPTIONS)
        self.assertEqual(kwargs['messages'][0]['content'], REPLAY_SYSTEM)
        self.assertEqual(json.loads(kwargs['messages'][1]['content']), {'question': 'query', 'passages': passages})
        self.assertFalse(kwargs['think'])
        self.assertFalse(kwargs['stream'])
        self.assertEqual(run_policy_pipeline.__kwdefaults__['generate_fn'], generate_v3)

    def test_v3_truncated_output_rejected(self):
        chat = Mock(return_value=SimpleNamespace(done_reason='length', message=SimpleNamespace(content='{}')))
        with self.assertRaisesRegex(RuntimeError, 'Incomplete advisory'):
            generate_v3('query', [], chat_fn=chat)


if __name__ == '__main__':
    unittest.main()
