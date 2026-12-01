"""Encode/decode arbitrary bytes using a stable SPA1 Unicode alphabet.

Examples:
 python -S scripts/spell_alphabet_cli.py encode INPUT.bin OUTPUT.txt --alphabet あいう漢字😀
 python -S scripts/spell_alphabet_cli.py decode OUTPUT.txt RESTORED.bin --profile profile.json
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from alphabet_codec import alphabet_decode, alphabet_encode, alphabet_validate


def _bounded(path, size):
    with Path(path).open("rb") as file:
        content = file.read(size+1)
    if len(content) > size:
        raise ValueError(f"input exceeds {size} bytes")
    return content


def _profile(path):
    raw = _bounded(path, 128 * 1024)
    def reject_duplicates(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate profile field: "+key)
            result[key] = value
        return result
    profile = json.loads(raw.decode("utf-8"), object_pairs_hook=reject_duplicates)
    if not isinstance(profile, dict) or profile.get("schema") != "spell-alphabet-profile/1":
        raise ValueError("expected spell-alphabet-profile/1")
    alphabet = alphabet_validate(profile.get("alphabet"))
    digest = hashlib.sha256(alphabet.encode("utf-8")).hexdigest()
    if profile.get("alphabet_sha256") != digest:
        raise ValueError("alphabet SHA256 mismatch")
    return alphabet


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reversible SPA1 Unicode text for bytes")
    parser.add_argument("mode", choices=("encode", "decode"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path, help="new output path (never overwrites)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--alphabet", help="ordered stable Unicode symbols")
    source.add_argument("--profile", type=Path, help="JSON profile, e.g. CCCC's public example")
    args = parser.parse_args(argv)
    try:
        alphabet = _profile(args.profile) if args.profile else alphabet_validate(args.alphabet)
        if args.mode == "encode":
            result = alphabet_encode(_bounded(args.input, 8192), alphabet).encode("utf-8")
        else:
            result = alphabet_decode(_bounded(args.input, 270000).decode("utf-8"), alphabet)
        with args.output.open("xb") as file:
            file.write(result)
    except (OSError, ValueError, TypeError, UnicodeError) as error:
        parser.exit(2, f"{parser.prog}: error: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
