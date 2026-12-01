"""Files and profile CLI use only stdlib and never overwrite existing output."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "spell_alphabet_cli.py"


class AlphabetCliTests(unittest.TestCase):
    def test_round_trip_exact_binary_via_direct_alphabet_and_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = b"\x00\x00ACGT\xff\xfe\x80" * 23
            source = root / "input.bin"
            encoded = root / "spell.txt"
            decoded = root / "restored.bin"
            source.write_bytes(original)
            chars = "あいうえおアイウエオ漢字😀🐉🍠"
            profile = root / "profile.json"
            profile.write_text(json.dumps({
                "schema": "spell-alphabet-profile/1", "id": "test-v1",
                "alphabet": chars,
                "alphabet_sha256": hashlib.sha256(chars.encode("utf-8")).hexdigest()
            }, ensure_ascii=False), encoding="utf-8")
            first = subprocess.run(
                [sys.executable, "-S", str(CLI), "encode", str(source), str(encoded),
                 "--alphabet", chars], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(first.returncode, 0, first.stderr)
            second = subprocess.run(
                [sys.executable, "-S", str(CLI), "decode", str(encoded), str(decoded),
                 "--profile", str(profile)], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(decoded.read_bytes(), original)
            # The CLI must never replace original evidence even on retry.
            repeated = subprocess.run(
                [sys.executable, "-S", str(CLI), "decode", str(encoded), str(decoded),
                 "--profile", str(profile)], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(repeated.returncode, 2)
            self.assertEqual(decoded.read_bytes(), original)

    def test_profile_mismatch_and_corruption_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            chars = "あいう😀漢字"
            profile = root / "profile.json"
            profile.write_text(json.dumps({
                "schema": "spell-alphabet-profile/1",
                "alphabet": chars,
                "alphabet_sha256": "0" * 64}), encoding="utf-8")
            source = root / "input.bin"
            source.write_bytes(b"sample")
            destination = root / "spell.txt"
            run = subprocess.run(
                [sys.executable, "-S", str(CLI), "encode", str(source), str(destination),
                 "--profile", str(profile)], capture_output=True, text=True, cwd=ROOT)
            self.assertEqual(run.returncode, 2)
            self.assertIn("SHA256 mismatch", run.stderr)
            self.assertFalse(destination.exists())


if __name__ == "__main__":
    unittest.main()
