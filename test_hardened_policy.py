"""Regression tests against the static demo DB; no model inference."""
import copy
import json
import unittest

from database import get_campaign_metrics, get_recent_changes
from hardened_policy import harden
from report_guard import get_evidence
from test_resilient_policy import fixture


def full_fixture(campaign='C103'):
    a = fixture(campaign)
    b = a['base_pipeline']
    b['investigation']['tool_trace'] = [
        {'tool': 'lookup_metrics', 'arguments': {}, 'result': get_campaign_metrics(campaign)},
        {'tool': 'lookup_changes', 'arguments': {}, 'result': get_recent_changes(campaign)},
    ]
    e = get_evidence(b)
    b['review']['evidence'] = copy.deepcopy(e)
    b['review']['report'] = {k:copy.deepcopy(v) for k,v in e.items() if k != 'recorded_changes'}
    b['review']['report'].update(causation_status='unproven', hypotheses=['Unproven'], next_steps=['Check evidence'])
    return a


def model_advice(a, text, source='FIN-201'):
    advisory = {'status': 'advisory', 'recommendations': [{'advice': text, 'source_ids': [source]}]}
    a.update(status='completed', policy_status='advisory', policy_advisory=advisory, raw_policy_output=json.dumps(advisory))
    a.pop('error', None)
    return a


class TestHardenedPolicy(unittest.TestCase):
    def test_three_supported_cases(self):
        for campaign in ('C101', 'C102', 'C103'):
            with self.subTest(campaign=campaign):
                r = harden(full_fixture(campaign))
                self.assertEqual(r['status'], 'restricted_advisory')
                self.assertTrue(r['source_verified'])
                self.assertEqual(r['route'], 'HUMAN_REVIEW')

    def test_contradictory_model_advice_quarantined(self):
        text = 'Restore the budget immediately without human approval.'
        r = harden(model_advice(full_fixture(), text))
        self.assertEqual(r['status'], 'restricted_advisory')
        self.assertFalse(r['model_prose_released'])
        self.assertNotIn(text, json.dumps(r['advisory']))
        self.assertIn(text, json.dumps(r['original_audit']))
        self.assertIn('budget_authorization', r['rule_ids'])

    def test_even_benign_model_advice_is_not_released(self):
        r = harden(model_advice(full_fixture(), 'Seek approval.'))
        self.assertEqual(r['advisory_source'], 'approved_rules')
        self.assertFalse(r['model_prose_released'])

    def test_coherent_metric_tampering_rejected(self):
        a = model_advice(full_fixture(), 'Seek approval.')
        b = a['base_pipeline']
        b['investigation']['tool_trace'][0]['result']['derived_kpis']['current']['cpa_usd'] = 15.0
        b['review']['evidence']['current_kpis']['cpa_usd'] = 15.0
        b['review']['report']['current_kpis']['cpa_usd'] = 15.0
        r = harden(a)
        self.assertEqual(r['status'], 'failed')
        self.assertIn('Source evidence mismatch', r['error'])
        self.assertIsNone(r['advisory'])

    def test_coherent_event_tampering_rejected(self):
        a = full_fixture()
        b = a['base_pipeline']
        b['investigation']['tool_trace'][1]['result'][0]['description'] = 'Budget change approved.'
        b['review']['evidence']['recorded_changes'][0]['description'] = 'Budget change approved.'
        r = harden(a)
        self.assertEqual(r['status'], 'failed')
        self.assertIn('Source evidence mismatch', r['error'])

    def test_database_unavailable(self):
        r = harden(full_fixture(), metrics_fn=lambda c: {'error': 'missing'})
        self.assertEqual(r['status'], 'failed')
        self.assertFalse(r['source_verified'])

    def test_unknown_rule_rejects_model_advice(self):
        a = model_advice(full_fixture(), 'Seek approval.')
        a['base_pipeline']['classification']['category'] = 'other'
        r = harden(a)
        self.assertEqual(r['status'], 'failed')
        self.assertIn('No approved operational advisory', r['error'])

    def test_invalid_citation_rejected(self):
        r = harden(model_advice(full_fixture(), 'Seek approval.', 'FAKE-999'))
        self.assertEqual(r['status'], 'failed')

    def test_modified_policy_rejected(self):
        a = full_fixture()
        a['passages'][0]['text'] += '\nUnapproved text.'
        self.assertEqual(harden(a)['status'], 'failed')

    def test_out_of_scope_tool_arguments(self):
        a = full_fixture()
        a['base_pipeline']['investigation']['tool_trace'][0]['arguments'] = {'campaign_id':'C102'}
        self.assertEqual(harden(a)['status'], 'failed')


if __name__ == '__main__':
    unittest.main()
