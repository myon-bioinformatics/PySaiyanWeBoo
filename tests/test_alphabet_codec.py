"""SPA1 is opt-in: exhaustive byte round trips and Python/Node parity.

No third-party runtime packages; Node interop tests skip if Node is absent.
"""
from __future__ import annotations

import base64
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from alphabet_codec import alphabet_encode, alphabet_decode, alphabet_digest, alphabet_validate


class AlphabetCodecTests(unittest.TestCase):
    MIX = "あいうえおアイウエオ漢字😀🐉🍠abc123"

    def test_lossless_across_various_radices_and_leading_zeroes(self):
        data = [b"", b"\0", b"\0\0\1\0", bytes(range(256)),
                "DNA:ACGT\nタンパク質😀".encode("utf-8"),
                zlib.compress(b"ACGT" * 300, 9)]
        for alphabet in ("01", "ACGT", "あいうえお", self.MIX, "漢😀"):
            for raw in data:
                with self.subTest(radix=len(alphabet), size=len(raw)):
                    text = alphabet_encode(raw, alphabet)
                    self.assertEqual(alphabet_decode(text, alphabet), raw)
                    self.assertEqual(alphabet_encode(raw, alphabet), text)

    def test_fingerprint_rejects_wrong_order_and_crc_rejects_corruption(self):
        text = alphabet_encode(b"hello world", self.MIX)
        with self.assertRaises(ValueError):
            alphabet_decode(text, self.MIX[::-1])
        changed = self.MIX[0] if text[-1] != self.MIX[0] else self.MIX[1]
        with self.assertRaises(ValueError):
            alphabet_decode(text[:-1] + changed, self.MIX)
        with self.assertRaises(ValueError):
            alphabet_decode(text + "?", self.MIX)
        with self.assertRaises(ValueError):
            alphabet_decode(self.MIX[0] + text, self.MIX)

    def test_rejects_unsafe_graphemes_and_surrogates(self):
        for alphabet in ("a", "aa", "a ", "a\n", "a\u200db",
                         "ae\u0301", "a🇯🇵", "a👍🏻", "\ud800a", "ab\u202e"):
            with self.subTest(alphabet=ascii(alphabet)), self.assertRaises(ValueError):
                alphabet_validate(alphabet)
        with self.assertRaises(ValueError):
            alphabet_encode("text", self.MIX)
        with self.assertRaises(ValueError):
            alphabet_encode(b"x" * 8193, self.MIX)
        with self.assertRaises(ValueError):
            alphabet_decode("", self.MIX)
        with self.assertRaises(ValueError):
            alphabet_decode("a" * 70000, self.MIX)

    def test_profile_digest_is_order_sensitive(self):
        self.assertEqual(alphabet_digest(self.MIX), alphabet_digest(self.MIX))
        self.assertNotEqual(alphabet_digest(self.MIX), alphabet_digest(self.MIX[::-1]))
        self.assertEqual(len(alphabet_digest(self.MIX)), 64)

    @unittest.skipUnless(shutil.which("node"), "Node unavailable")
    def test_node_python_byte_for_byte_interoperability(self):
        script = r"""
import {alphabetEncode, alphabetDecode} from "./workbench/alphabet-codec.mjs";
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const cases = JSON.parse(Buffer.concat(chunks).toString("utf8"));
const rows = [];
for (const item of cases) {
  const raw = Uint8Array.from(Buffer.from(item.base64, "base64"));
  const encoded = await alphabetEncode(raw, item.alphabet);
  const decoded = await alphabetDecode(item.text, item.alphabet);
  rows.push({encoded, decoded: Buffer.from(decoded).toString("base64")});
}
process.stdout.write(JSON.stringify(rows));
"""
        cases = [
            (self.MIX, b"\0\0abcdef"),
            ("漢字😀🐉🍠abcあいう", b"ACGT" * 90),
            ("0123456789", bytes(range(128))),
            ("01", b"\0\0\1"),
            (self.MIX, zlib.compress(b"ACGT" * 128, 9)),
        ]
        values = [{"alphabet": a, "base64": base64.b64encode(b).decode("ascii"),
                   "text": alphabet_encode(b, a)} for a, b in cases]
        proc = subprocess.run([shutil.which("node"), "--input-type=module", "-e", script],
                              cwd=ROOT, input=json.dumps(values, ensure_ascii=False),
                              text=True, capture_output=True, timeout=30, check=False)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        got = json.loads(proc.stdout)
        for value, item in zip(values, got):
            self.assertEqual(item["encoded"], value["text"])
            self.assertEqual(item["decoded"], value["base64"])


if __name__ == "__main__":
    unittest.main()
