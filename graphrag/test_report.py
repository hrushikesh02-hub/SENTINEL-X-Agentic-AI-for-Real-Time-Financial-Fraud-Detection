import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from .__main__ import main
from .evidence import Scope, retrieve
from .report import render
from .test_evidence import fixture


class ReportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "example.html"
        self.scope = Scope("sparkov", "anchor", frozenset())
        with patch("graphrag.evidence.connect"), patch(
                "graphrag.evidence.context", return_value=fixture()):
            self.result = retrieve(self.scope, "anchor", "merchant total <script>")

    def test_escape_and_no_overwrite(self):
        render(self.path, self.scope, self.result)
        html = self.path.read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn('href="#merchant"', html)
        self.assertIn('id="merchant"', html)
        with self.assertRaises(FileExistsError):
            render(self.path, self.scope, self.result)

    def test_refuse_before_write(self):
        with self.assertRaises(PermissionError):
            render(self.path, Scope("other", "anchor"), self.result)
        self.assertFalse(self.path.exists())

    def test_cli_graph_only(self):
        with patch("sys.argv", ["graphrag", "--event-id", "anchor", "--graph-only",
                               "--question", "merchant total", "--report", str(self.path)]), \
                patch("graphrag.__main__.retrieve", return_value=self.result) as query, \
                patch("builtins.print") as output:
            main()
        self.assertFalse(query.call_args.args[0].notes)
        self.assertEqual(json.loads(output.call_args.args[0]), self.result)
        self.assertTrue(self.path.exists())
