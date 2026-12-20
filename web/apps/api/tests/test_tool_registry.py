import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from services.mock_store import store
from services.tool_registry import (
    PROHIBITED_TOOL_NAMES,
    ToolInvocationError,
    invoke_tool,
    list_tool_definitions,
)


class ToolRegistryTests(unittest.TestCase):
    def setUp(self):
        store.projects.clear()
        store.runs.clear()
        store.project_roots.clear()

    def test_prohibited_tools_are_not_exposed(self):
        names = {tool["name"] for tool in list_tool_definitions()}
        self.assertFalse(names & PROHIBITED_TOOL_NAMES)
        with self.assertRaises(ToolInvocationError):
            invoke_tool("shell.run_anything", None, {}, "user_a", confirmed=True)

    def test_write_tools_require_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("BIOWEB_PROJECTS_ROOT")
            os.environ["BIOWEB_PROJECTS_ROOT"] = tmp
            try:
                with self.assertRaises(ToolInvocationError):
                    invoke_tool("project.create", None, {"title": "Demo"}, "user_a", confirmed=False)
            finally:
                if old is None:
                    os.environ.pop("BIOWEB_PROJECTS_ROOT", None)
                else:
                    os.environ["BIOWEB_PROJECTS_ROOT"] = old

    def test_project_create_context_and_mock_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("BIOWEB_PROJECTS_ROOT")
            os.environ["BIOWEB_PROJECTS_ROOT"] = tmp
            try:
                created = invoke_tool("project.create", None, {"title": "Demo", "slug": "demo"}, "user_a", confirmed=True)
                project_id = created["result"]["id"]
                self.assertTrue(Path(created["result"]["storage_path"]).is_dir())
                context = invoke_tool("project.get_context_pack", project_id, {}, "user_a")
                self.assertIn("supported_routes", context["result"])
                self.assertGreater(len(context["result"].get("sources", [])), 0)
                with self.assertRaises(ToolInvocationError):
                    invoke_tool("pipeline.queue_mock_run", project_id, {"route": "wgs.bactopia"}, "user_a", confirmed=False)
                run = invoke_tool("pipeline.queue_mock_run", project_id, {"route": "wgs.bactopia"}, "user_a", confirmed=True)
                status = invoke_tool("pipeline.get_run_status", project_id, {"run_id": run["result"]["id"]}, "user_a")
                self.assertEqual(status["result"]["status"], "mock_complete")
                with self.assertRaises(ToolInvocationError):
                    invoke_tool("storage.register_input_file", project_id, {"original_filename": "sample_R1.fastq.gz", "file_kind": "fastq", "size_bytes": 1}, "user_a")
                input_record = invoke_tool("storage.register_input_file", project_id, {"original_filename": "sample_R1.fastq.gz", "file_kind": "fastq", "size_bytes": 1}, "user_a", confirmed=True)
                self.assertEqual(input_record["result"]["validation_status"], "REGISTERED_METADATA_ONLY")
                events = invoke_tool("audit.list_events", project_id, {}, "user_a")
                self.assertGreaterEqual(len(events["result"]["events"]), 3)
            finally:
                if old is None:
                    os.environ.pop("BIOWEB_PROJECTS_ROOT", None)
                else:
                    os.environ["BIOWEB_PROJECTS_ROOT"] = old

    def test_missing_project_rejected(self):
        with self.assertRaises(ToolInvocationError):
            invoke_tool("project.get_context_pack", "project_missing", {}, "user_a")

    def test_read_helpers_are_bounded(self):
        templates = invoke_tool("figures.list_templates", None, {}, "user_a")
        self.assertGreaterEqual(len(templates["result"]["templates"]), 2)
        routes = invoke_tool("pipeline.list_supported_routes", None, {}, "user_a")
        self.assertGreaterEqual(len(routes["result"]["routes"]), 3)


if __name__ == "__main__":
    unittest.main()
