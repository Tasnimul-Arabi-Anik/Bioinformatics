import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from services.input_registry import (
    InputRegistrationError,
    list_input_records,
    register_input_metadata,
    write_uploaded_file,
)
from services.storage_guard import create_project_layout


class InputRegistryTests(unittest.TestCase):
    def test_register_metadata_rejects_bad_filename_and_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = create_project_layout(Path(tmp), "user_a", "Input Demo")
            with self.assertRaises(InputRegistrationError):
                register_input_metadata(storage.root, "user_a", "../sample.fastq.gz", "fastq", 10)
            with self.assertRaises(InputRegistrationError):
                register_input_metadata(storage.root, "user_a", "sample.exe", "other", 10)

    def test_register_metadata_writes_manifest_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = create_project_layout(Path(tmp), "user_a", "Input Demo")
            record = register_input_metadata(storage.root, "user_a", "sample_R1.fastq.gz", "fastq", 123)
            self.assertEqual(record["validation_status"], "REGISTERED_METADATA_ONLY")
            self.assertTrue(record["stored_relative_path"].startswith("inputs/uploaded/input_"))
            self.assertFalse((storage.root / record["stored_relative_path"]).exists())
            self.assertEqual(len(list_input_records(storage.root)), 1)

    def test_linked_inputs_require_external_uri(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = create_project_layout(Path(tmp), "user_a", "Input Demo")
            with self.assertRaises(InputRegistrationError):
                register_input_metadata(storage.root, "user_a", "remote.fastq.gz", "fastq", 10, storage_mode="linked", source_uri="/tmp/remote.fastq.gz")
            record = register_input_metadata(storage.root, "user_a", "remote.fastq.gz", "fastq", 10, storage_mode="linked", source_uri="s3://bucket/remote.fastq.gz")
            self.assertEqual(record["storage_mode"], "linked")

    def test_upload_writes_server_generated_path_and_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            storage = create_project_layout(Path(tmp), "user_a", "Input Demo")
            record = write_uploaded_file(storage.root, "user_a", "contigs.fasta", "fasta", io.BytesIO(b">a\nACGT\n"))
            target = storage.root / record["stored_relative_path"]
            self.assertTrue(target.is_file())
            self.assertEqual(record["size_bytes"], 8)
            self.assertEqual(record["validation_status"], "PASS")


if __name__ == "__main__":
    unittest.main()
