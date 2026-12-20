import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fastapi import FastAPI
from fastapi.testclient import TestClient
from routers import storage, tools
from services.auth import CurrentUser, get_current_user

# The historical endpoints are mounted only in this test fixture.
app = FastAPI()
app.include_router(tools.router)
app.include_router(storage.router)
app.dependency_overrides[get_current_user] = lambda: CurrentUser("user_test", "Test")
from services.mock_store import store


class ToolsApiTests(unittest.TestCase):
    def setUp(self):
        store.projects.clear()
        store.runs.clear()
        store.project_roots.clear()
        self.client = TestClient(app)

    def test_list_tools_endpoint(self):
        response = self.client.get("/tools")
        self.assertEqual(response.status_code, 200)
        names = {tool["name"] for tool in response.json()}
        self.assertIn("project.create", names)
        self.assertNotIn("shell.run_anything", names)

    def test_read_tool_invoke_endpoint(self):
        response = self.client.post(
            "/tools/invoke",
            json={"tool_name": "pipeline.list_supported_routes", "arguments": {}},
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "PASS")
        self.assertGreaterEqual(len(payload["result"]["routes"]), 3)

    def test_write_tool_requires_confirmation(self):
        response = self.client.post(
            "/tools/invoke",
            json={"tool_name": "project.create", "arguments": {"title": "No write"}},
        )
        self.assertEqual(response.status_code, 409)

    def test_confirmed_project_create_uses_configured_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("BIOWEB_PROJECTS_ROOT")
            os.environ["BIOWEB_PROJECTS_ROOT"] = tmp
            try:
                response = self.client.post(
                    "/tools/invoke",
                    json={
                        "tool_name": "project.create",
                        "arguments": {"title": "API Demo", "slug": "api-demo"},
                        "confirmed": True,
                    },
                )
                self.assertEqual(response.status_code, 200)
                storage_path = Path(response.json()["result"]["storage_path"])
                self.assertTrue(storage_path.is_dir())
                self.assertTrue(str(storage_path).startswith(str(Path(tmp).resolve())))
            finally:
                if old is None:
                    os.environ.pop("BIOWEB_PROJECTS_ROOT", None)
                else:
                    os.environ["BIOWEB_PROJECTS_ROOT"] = old

    def test_storage_register_and_upload_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.environ.get("BIOWEB_PROJECTS_ROOT")
            os.environ["BIOWEB_PROJECTS_ROOT"] = tmp
            try:
                created = self.client.post(
                    "/tools/invoke",
                    json={
                        "tool_name": "project.create",
                        "arguments": {"title": "Storage Demo", "slug": "storage-demo"},
                        "confirmed": True,
                    },
                )
                self.assertEqual(created.status_code, 200)
                project_id = created.json()["result"]["id"]
                registered = self.client.post(
                    f"/storage/{project_id}/inputs/register",
                    json={
                        "original_filename": "sample_R1.fastq.gz",
                        "file_kind": "fastq",
                        "size_bytes": 12,
                    },
                )
                self.assertEqual(registered.status_code, 200)
                self.assertEqual(
                    registered.json()["validation_status"], "REGISTERED_METADATA_ONLY"
                )
                rejected = self.client.post(
                    f"/storage/{project_id}/inputs/register",
                    json={
                        "original_filename": "../sample.fastq.gz",
                        "file_kind": "fastq",
                        "size_bytes": 12,
                    },
                )
                self.assertEqual(rejected.status_code, 400)
                uploaded = self.client.post(
                    f"/storage/{project_id}/inputs/upload",
                    data={"file_kind": "fasta"},
                    files={"file": ("contigs.fasta", b">a\nACGT\n", "text/plain")},
                )
                self.assertEqual(uploaded.status_code, 200)
                self.assertEqual(uploaded.json()["validation_status"], "PASS")
                listed = self.client.get(f"/storage/{project_id}/inputs")
                self.assertEqual(listed.status_code, 200)
                self.assertEqual(len(listed.json()), 2)
            finally:
                if old is None:
                    os.environ.pop("BIOWEB_PROJECTS_ROOT", None)
                else:
                    os.environ["BIOWEB_PROJECTS_ROOT"] = old


if __name__ == "__main__":
    unittest.main()
