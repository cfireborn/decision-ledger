import sys
import textwrap
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from decision_ledger import native_memory


class NativeMemoryTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.helper = Path(directory) / "native helper"
        self.enterContext(patch.object(native_memory, "COGNEE_BIN", self.helper))
        self.enterContext(patch.object(
            native_memory, "DATABASE_URL", "postgresql://tester@127.0.0.1:5432/ledger",
        ))

    def write_helper(self, program: str) -> None:
        self.helper.write_text(f"#!{sys.executable}\n" + textwrap.dedent(program))
        self.helper.chmod(0o700)

    def test_database_and_native_ollama_share_configuration(self):
        dsn = "postgresql://test%40user:pass%23%25@[::1]:5433/ledger%20db?sslmode=require"
        with (
            patch.object(native_memory, "LLM_ENDPOINT", "http://127.0.0.1:11434/v1"),
            patch.dict("os.environ", {"OTHER_SERVICE_TOKEN": "not-for-cognee"}),
        ):
            env = native_memory.bridge_environment(dsn)
        self.assertNotIn("OTHER_SERVICE_TOKEN", env)
        self.assertEqual(env["COGNEE_DISABLE_DOTENV"], "1")
        self.assertEqual(env["DB_HOST"], "[::1]")
        self.assertEqual(env["DB_PORT"], "5433")
        self.assertEqual(env["DB_NAME"], "ledger db")
        self.assertEqual(env["DB_USERNAME"], "test@user")
        self.assertEqual(env["DB_PASSWORD"], "pass#%")
        self.assertEqual(env["DB_SSLMODE"], "require")
        self.assertEqual(env["GRAPH_DATABASE_URL"], dsn)
        self.assertEqual(env["VECTOR_DB_URL"], dsn)
        self.assertEqual(env["LLM_ENDPOINT"], "http://127.0.0.1:11434/v1")

    async def test_index_and_recall_use_the_native_json_protocol(self):
        self.write_helper("""
            import json
            import sys
            request = json.load(sys.stdin)
            assert request["dataset"] == "decision_ledger"
            if request["operation"] == "index":
                assert request["paths"] == ["/samples/Atlas design note.md"]
                print(json.dumps({"status": "completed"}))
            else:
                assert request == {
                    "operation": "recall", "dataset": "decision_ledger", "question": "Why queue it?"
                }
                print(json.dumps({"passages": ["Source ID: DEC-014\\nDecision: Use a queue."]}))
        """)
        await native_memory.index_sources("decision_ledger", ["/samples/Atlas design note.md"])
        self.assertEqual(
            await native_memory.recall_passages("decision_ledger", "Why queue it?"),
            ["Source ID: DEC-014\nDecision: Use a queue."],
        )

    async def test_an_oversized_bridge_response_is_rejected(self):
        self.write_helper("print('a' * 1000)")
        with patch.object(native_memory, "BRIDGE_RESPONSE_LIMIT", 128):
            with self.assertRaisesRegex(ValueError, "size limit"):
                await native_memory.recall_passages("decision_ledger", "Why queue it?")
