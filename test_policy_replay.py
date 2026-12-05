import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock
from policy_pipeline import policy_query, advisory_query
from policy_replay import validate_artifact, replay, select_artifacts, V1_SYSTEM, V3_SYSTEM


def artifact(campaign):
    base = {'campaign_id': campaign, 'status': 'completed', 'validation_passed': True,
            'ticket': 'Investigate', 'classification': {'category': 'performance'},
            'review': {'report': {'campaign_id': campaign}}}
    return {'campaign_id': campaign, 'base_pipeline': base,
            'advisory_query': advisory_query(policy_query(base)),
            'required_policy_ids': ['OPS-101'],
            'passages': [{'id': 'OPS-101', 'text': 'Check data freshness.'}]}


def response(raw, stop='stop'):
    return SimpleNamespace(message=SimpleNamespace(content=raw), done_reason=stop, eval_count=12)


class TestPolicyReplay(unittest.TestCase):
    def test_fixed_inputs(self):
        a = artifact('C102')
        v1, v2, p = validate_artifact(a)
        self.assertEqual(v1, policy_query(a['base_pipeline']))
        self.assertEqual(v2, a['advisory_query'])
        self.assertEqual(p, a['passages'])

    def test_scope_rejected(self):
        a = artifact('C102')
        a['base_pipeline']['review']['report']['campaign_id'] = 'C101'
        with self.assertRaises(ValueError):
            validate_artifact(a)

    def test_missing_policy_rejected(self):
        a = artifact('C102')
        a['required_policy_ids'].append('FIN-201')
        with self.assertRaises(ValueError):
            validate_artifact(a)

    def test_select_latest_v2(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            for i, c in enumerate(('C101', 'C102', 'C103', 'C102'), 1):
                (root/f'policy_pipeline_{100+i}.json').write_text(json.dumps(artifact(c)))
            chosen = select_artifacts(root)
            self.assertEqual(chosen['C102'][0].name, 'policy_pipeline_104.json')

    def test_select_skips_v3_artifact(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            for i, c in enumerate(('C101', 'C102', 'C103'), 1):
                (root/f'policy_pipeline_{100+i}.json').write_text(json.dumps(artifact(c)))
            newer = artifact('C102')
            newer['policy_version'] = 'v3'
            (root/'policy_pipeline_104.json').write_text(json.dumps(newer))
            self.assertEqual(select_artifacts(root)['C102'][0].name, 'policy_pipeline_102.json')

    def test_valid_response(self):
        p = artifact('C102')['passages']
        chat = Mock(return_value=response('{"status":"advisory","recommendations":[{"advice":"Check freshness","source_ids":["OPS-101"]}]}'))
        out = replay(V3_SYSTEM, 'query', p, chat_fn=chat)
        self.assertEqual(out['outcome'], 'advisory')
        self.assertEqual(out['telemetry']['eval_count'], 12)
        self.assertEqual(chat.call_args.kwargs['messages'][0]['content'], V3_SYSTEM)
        self.assertEqual(out['route'], 'HUMAN_REVIEW')

    def test_insufficient_preserved(self):
        chat = Mock(return_value=response('{"status":"insufficient","recommendations":[]}'))
        self.assertEqual(replay(V1_SYSTEM, 'query', artifact('C102')['passages'], chat_fn=chat)['outcome'], 'insufficient')

    def test_invalid_citation_rejected(self):
        chat = Mock(return_value=response('{"status":"advisory","recommendations":[{"advice":"Do something","source_ids":["FAKE"]}]}'))
        self.assertEqual(replay(V3_SYSTEM, 'query', artifact('C102')['passages'], chat_fn=chat)['outcome'], 'error')

    def test_truncation_rejected(self):
        chat = Mock(return_value=response('{}', 'length'))
        self.assertEqual(replay(V3_SYSTEM, 'query', artifact('C102')['passages'], chat_fn=chat)['outcome'], 'error')


if __name__ == '__main__':
    unittest.main()
