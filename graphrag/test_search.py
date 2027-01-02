import unittest
from unittest.mock import Mock, patch

import numpy as np

from .search import MiniLM, TOPICS, corpus, search


class SearchTests(unittest.TestCase):
    def test_exact_corpus(self):
        notes = corpus(TOPICS)
        self.assertEqual(len(notes), len(TOPICS))
        self.assertEqual({p.topic for p in notes}, TOPICS)
        self.assertEqual(len({p.revision for p in notes}), 1)

    def test_filtered_before_encoding(self):
        embed = Mock(return_value=np.array([[1, 0], [1, 0]]))
        hits = search("shared merchants", frozenset({"overlap", "untrusted"}), set(), embed=embed)
        self.assertEqual(embed.call_args.args[0], ["shared merchants", hits[0]["passage"]])
        self.assertTrue(hits[0]["source"].endswith("#overlap"))

    def test_graph_only(self):
        embed = Mock()
        self.assertEqual(search("payment", frozenset(), set(), embed=embed), [])
        embed.assert_not_called()

    def test_unrelated_question(self):
        embed = Mock(return_value=np.eye(2))
        self.assertFalse(search("astronomy", frozenset({"card"}), {"card"}, embed=embed))

    def test_deduplication_ties_and_graph_bonus(self):
        a, b = corpus(frozenset({"merchant", "card"}))
        embed = Mock(return_value=np.ones((3, 1)))
        with patch("graphrag.search.corpus", return_value=[a, a, b]):
            matches = search("query", TOPICS, set(), embed=embed)
            self.assertEqual([h["source"] for h in matches], [b.source, a.source])
            matches = search("query", TOPICS, {a.topic}, embed=embed, limit=1)
            self.assertEqual([h["source"] for h in matches], [a.source])

    def test_limits(self):
        for question, limit in ((" ", 1), ("x" * 501, 2), ("cards", 4), ("cards", 0)):
            with self.assertRaises(ValueError):
                search(question, TOPICS, set(), limit=limit)

    def test_unverified_model_is_rejected(self):
        with patch("pathlib.Path.read_bytes", return_value=b"unexpected"):
            with self.assertRaisesRegex(ValueError, "checksum"):
                MiniLM()
