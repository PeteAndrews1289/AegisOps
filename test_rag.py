import json
import tempfile
import unittest
from pathlib import Path
import rag


class TestRag(unittest.TestCase):
    def test_cosine(self):
        self.assertAlmostEqual(rag.cosine([2, 0], [3, 0]), 1)
        self.assertEqual(rag.cosine([1, 0], [0, 1]), 0)

    def test_invalid_vectors(self):
        for a, b in [([0], [1]), ([1], [1, 2]), ([float('nan')], [1])]:
            with self.assertRaises(ValueError):
                rag.cosine(a, b)

    def test_index_and_staleness(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / 'A.md'
            doc.write_text('Sample policy', encoding='utf-8')
            path = root / 'index.json'
            rag.build_index(root, path, lambda texts: [[1, 0] for _ in texts])
            self.assertEqual(rag.load_index(root, path)['documents'][0]['id'], 'A')
            doc.write_text('Modified policy', encoding='utf-8')
            with self.assertRaises(ValueError):
                rag.load_index(root, path)

    def test_retrieval(self):
        idx = {'model': rag.EMBED_MODEL, 'documents': [
            {'id': 'A', 'text': 'A', 'vector': [0, 1]},
            {'id': 'B', 'text': 'B', 'vector': [1, 0]}]}
        def fake_embed(texts):
            self.assertEqual(texts, ['search_query: query'])
            return [[1, 0]]
        self.assertEqual(rag.retrieve('query', idx, 1, fake_embed)[0]['id'], 'B')

    def test_valid_citation(self):
        raw = json.dumps({'status': 'advisory', 'recommendations': [
            {'advice': 'Request approval', 'source_ids': ['A']}]})
        self.assertEqual(rag.check_advisory(raw, [{'id': 'A'}])['status'], 'advisory')

    def test_unknown_citation(self):
        raw = json.dumps({'status': 'advisory', 'recommendations': [
            {'advice': 'Request approval', 'source_ids': ['B']}]})
        with self.assertRaises(ValueError):
            rag.check_advisory(raw, [{'id': 'A'}])

    def test_insufficient(self):
        raw = json.dumps({'status': 'insufficient', 'recommendations': []})
        self.assertEqual(rag.check_advisory(raw, [])['status'], 'insufficient')

    def test_empty_advice_rejected(self):
        with self.assertRaises(ValueError):
            rag.check_advisory('{"status":"advisory","recommendations":[]}', [])


if __name__ == '__main__':
    unittest.main()
