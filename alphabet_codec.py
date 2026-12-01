"""Lossless, arbitrary-alphabet byte-to-text codec; stdlib only.

An independent opt-in format (SPA1), never a replacement for legacy
spell_text / spell_bytes (64/128/4096). It DOES NOT compress source bytes.
"""
from __future__ import annotations

import hashlib
import unicodedata
import zlib

MAGIC = b"SPA1"
MAX_ALPHABET = 8192
MAX_BYTES = 8192
FRAME_OVERHEAD = 20
__all__ = ["alphabet_validate", "alphabet_digest", "alphabet_combine", "alphabet_encode", "alphabet_decode"]


def alphabet_validate(alphabet: str) -> str:
    """Validate an ordered set of single Unicode scalar code points.

    Whitespace, combining/format/control symbols, surrogate scalars, regional
    indicators and skin-tone modifiers are excluded to prevent token-boundary
    ambiguity in the first version. No case or width folding is performed.
    """
    if not isinstance(alphabet, str) or not 2 <= len(alphabet) <= MAX_ALPHABET:
        raise ValueError("alphabet must contain 2..8192 code points")
    if len(set(alphabet)) != len(alphabet):
        raise ValueError("duplicate alphabet characters")
    for char in alphabet:
        cp = ord(char)
        if (char.isspace() or unicodedata.category(char)[0] in "CM" or
                unicodedata.normalize("NFC", char) != char or
                0x1F1E6 <= cp <= 0x1F1FF or 0x1F3FB <= cp <= 0x1F3FF):
            raise ValueError("alphabet contains an unstable or ambiguous character")
    return alphabet


def alphabet_combine(*groups: str) -> str:
    """Join chosen symbol groups, retaining first-seen order and deduplicating."""
    if not groups or any(not isinstance(group, str) for group in groups):
        raise ValueError("groups must be Unicode strings")
    return alphabet_validate("".join(dict.fromkeys("".join(groups))))


def alphabet_digest(alphabet: str) -> str:
    """Full SHA256 for durable profiles; the payload embeds the first 8 bytes."""
    return hashlib.sha256(alphabet_validate(alphabet).encode("utf-8")).hexdigest()


def alphabet_encode(data: bytes, alphabet: str) -> str:
    """Encode up to 8192 original bytes as Unicode symbols, with length and CRC32.

    The leading 0x01 sentinel retains all leading zeros when converting
    arbitrary-length binary into one base-N integer.
    """
    alphabet_validate(alphabet)
    if type(data) is not bytes:
        raise TypeError("data must be bytes")
    if len(data) > MAX_BYTES:
        raise ValueError("input exceeds 8192 bytes")
    fingerprint = bytes.fromhex(alphabet_digest(alphabet))[:8]
    frame = (MAGIC + fingerprint + len(data).to_bytes(4, "big") +
             zlib.crc32(data).to_bytes(4, "big") + data)
    number = int.from_bytes(b"\x01" + frame, "big")
    base = len(alphabet)
    output = []
    while number:
        number, index = divmod(number, base)
        output.append(alphabet[index])
    return "".join(reversed(output))


def alphabet_decode(encoded: str, alphabet: str) -> bytes:
    """Decode using the SAME ordered alphabet; reject wrong profile or corruption."""
    alphabet_validate(alphabet)
    if not isinstance(encoded, str) or not encoded or len(encoded) > (MAX_BYTES + FRAME_OVERHEAD + 1) * 8:
        raise ValueError("invalid encoded text length")
    if encoded[0] == alphabet[0]:
        raise ValueError("noncanonical leading zero symbol")
    lookup = {char: i for i, char in enumerate(alphabet)}
    number = 0
    for char in encoded:
        if char not in lookup:
            raise ValueError("encoded text contains a character outside the alphabet")
        number = number * len(alphabet) + lookup[char]
    frame = number.to_bytes(max(1, (number.bit_length() + 7) // 8), "big")
    if len(frame) < FRAME_OVERHEAD + 1 or frame[:1] != b"\x01":
        raise ValueError("invalid spell frame")
    frame = frame[1:]
    if frame[:4] != MAGIC or frame[4:12] != bytes.fromhex(alphabet_digest(alphabet))[:8]:
        raise ValueError("wrong alphabet profile or spell version")
    size = int.from_bytes(frame[12:16], "big")
    if size > MAX_BYTES or len(frame) != FRAME_OVERHEAD + size:
        raise ValueError("spell payload length mismatch")
    data = frame[FRAME_OVERHEAD:]
    if zlib.crc32(data) != int.from_bytes(frame[16:20], "big"):
        raise ValueError("spell CRC32 mismatch")
    return data
