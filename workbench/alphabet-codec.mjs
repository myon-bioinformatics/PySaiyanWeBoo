/** SPA1 reversible arbitrary-codepoint alphabet codec.
 * Opt-in to preserve records.js's historic spellText/spellBytes byte-for-byte.
 * No compression; use existing saveText/DEFLATE or another explicit compressor.
 */
const MAX_BYTES = 8192;
const MAX_ALPHABET = 8192;
const OVERHEAD = 20;
const encoder = new TextEncoder();

export function validateAlphabet(alphabet) {
  if (typeof alphabet !== "string") throw new Error("alphabet must be a string");
  const chars = Array.from(alphabet);
  if (chars.length < 2 || chars.length > MAX_ALPHABET) throw new Error("alphabet length must be 2..8192");
  if (new Set(chars).size !== chars.length) throw new Error("duplicate alphabet characters");
  for (const char of chars) {
    const cp = char.codePointAt(0);
    if (/\s|\p{C}|\p{M}/u.test(char) ||
        char.normalize("NFC") !== char ||
        (cp >= 0x1F1E6 && cp <= 0x1F1FF) ||
        (cp >= 0x1F3FB && cp <= 0x1F3FF)) {
      throw new Error("alphabet contains an unstable or ambiguous character");
    }
  }
  return chars;
}

export function combineAlphabet(...groups) {
  if (!groups.length || groups.some(group => typeof group !== "string")) throw new Error("groups must be Unicode strings");
  const result = Array.from(new Set(groups.flatMap(group => Array.from(group)))).join("");
  validateAlphabet(result);
  return result;
}

async function fingerprint(alphabet) {
  if (!globalThis.crypto?.subtle) throw new Error("WebCrypto SHA256 is required");
  return new Uint8Array(await globalThis.crypto.subtle.digest("SHA-256", encoder.encode(alphabet)));
}

function crc32(data) {
  let crc = 0xffffffff;
  for (const byte of data) {
    crc ^= byte;
    for (let k = 0; k < 8; k++) crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
  }
  return (crc ^ 0xffffffff) >>> 0;
}

function storeUint32(frame, at, value) {
  frame[at] = (value >>> 24) & 255;
  frame[at + 1] = (value >>> 16) & 255;
  frame[at + 2] = (value >>> 8) & 255;
  frame[at + 3] = value & 255;
}
function loadUint32(frame, at) {
  return (((frame[at] << 24) | (frame[at + 1] << 16) |
           (frame[at + 2] << 8) | frame[at + 3]) >>> 0);
}

export async function alphabetEncode(data, alphabet) {
  const chars = validateAlphabet(alphabet);
  if (!(data instanceof Uint8Array) || data.length > MAX_BYTES) throw new Error("data must be a Uint8Array <=8192 bytes");
  const digest = await fingerprint(alphabet);
  const frame = new Uint8Array(OVERHEAD + data.length);
  frame.set([83, 80, 65, 49], 0); // SPA1
  frame.set(digest.slice(0, 8), 4);
  storeUint32(frame, 12, data.length);
  storeUint32(frame, 16, crc32(data));
  frame.set(data, OVERHEAD);
  let number = 1n; // Sentinel preserves leading zero bytes.
  for (const byte of frame) number = (number << 8n) | BigInt(byte);
  const base = BigInt(chars.length);
  const out = [];
  while (number > 0n) {
    const digit = Number(number % base);
    out.push(chars[digit]);
    number /= base;
  }
  return out.reverse().join("");
}

export async function alphabetDecode(text, alphabet) {
  const chars = validateAlphabet(alphabet);
  if (typeof text !== "string") throw new Error("encoded text must be a string");
  const tokens = Array.from(text);
  if (tokens.length < 1 || tokens.length > (MAX_BYTES + OVERHEAD + 1) * 8) throw new Error("invalid encoded text length");
  if (tokens[0] === chars[0]) throw new Error("noncanonical leading zero symbol");
  const lookup = new Map(chars.map((ch, i) => [ch, i]));
  let number = 0n;
  const base = BigInt(chars.length);
  for (const ch of tokens) {
    if (!lookup.has(ch)) throw new Error("encoded text contains a character outside the alphabet");
    number = number * base + BigInt(lookup.get(ch));
  }
  const buffer = [];
  while (number > 0n) {
    buffer.push(Number(number & 255n));
    number >>= 8n;
  }
  buffer.reverse();
  if (buffer.length < OVERHEAD + 1 || buffer[0] !== 1) throw new Error("invalid spell frame");
  const frame = new Uint8Array(buffer.slice(1));
  const digest = await fingerprint(alphabet);
  if (frame[0] !== 83 || frame[1] !== 80 || frame[2] !== 65 || frame[3] !== 49 ||
      digest.slice(0, 8).some((byte, i) => byte !== frame[i + 4])) {
    throw new Error("wrong alphabet profile or spell version");
  }
  const size = loadUint32(frame, 12);
  if (size > MAX_BYTES || frame.length !== OVERHEAD + size) throw new Error("spell payload length mismatch");
  const data = frame.slice(OVERHEAD);
  if (crc32(data) !== loadUint32(frame, 16)) throw new Error("spell CRC32 mismatch");
  return data;
}
