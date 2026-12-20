import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import tempfile
import unittest
from pathlib import Path

from services.storage_guard import (
    create_project_layout,
    ensure_within_root,
    opaque_user_dir,
    safe_join,
    slugify,
)


class StorageGuardTests(unittest.TestCase):
    def test_slugify_and_opaque_user_dir(self):
        self.assertEqual(slugify("My Project 01"), "my-project-01")
        self.assertTrue(opaque_user_dir("person@example.com").startswith("user_"))

    def test_create_project_layout(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = create_project_layout(Path(tmp), "person@example.com", "My Project")
            self.assertTrue((storage.root / "project_manifest.json").is_file())
            self.assertTrue((storage.root / "audit" / "events.jsonl").is_file())
            self.assertIn("user_", str(storage.root))

    def test_path_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            with self.assertRaises(ValueError):
                ensure_within_root(root, root / ".." / "outside")
            inside = safe_join(root, "inputs", "uploaded")
            self.assertTrue(str(inside).startswith(str(root.resolve())))


if __name__ == "__main__":
    unittest.main()
