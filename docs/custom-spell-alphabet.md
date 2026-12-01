# Configurable spell alphabet (SPA1)

Optional generic byte-to-text representation. The historical 64 / 128 / 4096
`spell_text`, `spell_bytes`, `save_text`, `save_state` and records.js
remain unchanged. **SPA1 is a new wire format** (not backward-decodable by
legacy spells). No new third-party dependencies.

~~~python
from alphabet_codec import alphabet_combine, alphabet_digest, alphabet_encode, alphabet_decode

symbols = alphabet_combine("あいうえお", "アイウエオ", "漢字", "😀🐉🍠")
spell = alphabet_encode(b"ACGTACGT", symbols)
assert alphabet_decode(spell, symbols) == b"ACGTACGT"
print(alphabet_digest(symbols))  # ordered alphabet's full SHA256
~~~

Or use the browser/Node ES module `workbench/alphabet-codec.mjs`:
~~~js
import {combineAlphabet, alphabetEncode, alphabetDecode}
  from "./workbench/alphabet-codec.mjs";
const symbols = combineAlphabet("あいうえお", "アイウエオ", "漢字", "😀🐉🍠");
const text = await alphabetEncode(new TextEncoder().encode("ACGT"), symbols);
const original = await alphabetDecode(text, symbols);
~~~
JS uses native WebCrypto SHA256 (secure-context browser / Node);
both implementations produce **exactly the same SPA1 string** for equal
uncompressed bytes and equal ordered Unicode codepoints.

## Optional file conversion CLI

Without browser UI, the same small stdlib codec can be used on files.
The input is always **bytes**; the output must be a new path (exclusive
creation). CCCC profiles are loaded explicitly, with full SHA checks:

~~~sh
python -S scripts/spell_alphabet_cli.py encode input.bin spell.txt \
  --profile ../CaChereCyCle/profiles/spell-mixed-v1.json

python -S scripts/spell_alphabet_cli.py decode spell.txt restored.bin \
  --profile ../CaChereCyCle/profiles/spell-mixed-v1.json
~~~

Or supply `--alphabet "あいうアイウ漢字😀🐉"` instead of a profile.
The CLI makes no network requests. This is not encryption or a
compression command and it does not replace Portfolio's existing spell
settings save. Input is limited to 8192 original bytes per SPA1 frame.

## SPA1 framing

`0x01 sentinel | ASCII "SPA1" | first 8 bytes of SHA256(alphabet UTF-8) |
original length (big-endian uint32) | CRC32 | original bytes`.

Treat that entire binary number as unsigned **base-N**, with N = the number
of Unicode codepoints in the alphabet. A leading 0x01 sentinel preserves
leading zero bytes and makes the output unambiguous. The full SHA256
fingerprint is supplied by the profile; the 8-byte embedded prefix catches
a wrong profile. CRC32 detects accidental corruption; neither is an
authenticator or encryption. No whitespace normalization, case folding,
Unicode normalization, prefix insertion or implicit truncation is allowed.

Alphabet order is **part of the data format**. An alphabet is 2..8192
distinct single Unicode codepoints: no whitespace, mark, control, format,
surrogate, regional flag indicators, skin-tone modifiers or non-NFC
characters. In particular, emoji with multiple codepoints (ZWJ families,
flags, skin-tone clusters, variation selectors) are not supported in v1;
individual emoji codepoints such as 😀🐉🍠🧬 are supported.

Raw payloads are limited to 8192 bytes in this first version. Large data
should first use an existing compression method **outside** SPA1, and
be split into independently framed chunks if necessary. A custom alphabet
*reduces displayed characters* relative to fewer symbols; it does **not**
in itself reduce original bytes, UTF-8 transfer size, or LLM token count.
The 20-byte frame adds a fixed overhead, particularly visible for small
state values. Compare against the old 4096 spell, Base64url and DEFLATE
before choosing a representation.

## Optional CCCC shared profile

An opt-in public sample profile has been added to
[CCCC's `profiles/spell-mixed-v1.json`](https://github.com/myon-bioinformatics/CaChereCyCle/blob/feat/spell-alphabet-profile/profiles/spell-mixed-v1.json),
using the id `PySaiyanWeBoo.spell.mixed-v1` and exactly 90 ordered
codepoints (application/json). CCCC's large central `store.jsonl` is
**not yet updated**; the profile can be read as a normal JSON file or
explicitly registered using the existing `cacherecycle.py put` command.
When registered, `CCCC.get(id)` or `cacherecycle.py sync` may
restore it; this codec itself never imports CCCC or reaches the network.
Other projects can pass custom alphabets without any CCCC dependency.

A portable encoding must carry the approved profile's id + full SHA256
outside the SPA1 text, or include the profile definition for a recipient
who does not share CCCC. Never silently replace a profile with a new
character order under the same name.

Run the independent conformance suite:

~~~sh
python -S -m unittest discover -s tests -p test_alphabet_codec.py -v
~~~

The Node 26 interop lane verifies exact emitted strings, leading zeros,
CRC rejection, profile mismatch and arbitrary-base behavior.
