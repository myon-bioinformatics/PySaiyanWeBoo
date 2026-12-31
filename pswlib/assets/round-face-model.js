
const FACE_EDITOR_KEYS = ['expression', 'eyes', 'mouth', 'cheeks', 'shape', 'style', 'size', 'label'];
function roundFaceShapes(face, tables) {
    const look = tables.expressions[face.expression || 'smile'];
    const eyeLook = face.eyes || look[0], mouthLook = face.mouth || look[1];
    if (face.style === 'kaomoji') {
      const glyphs = tables.kaomoji, [left, right] = glyphs.eyes[eyeLook], mouth = glyphs.mouths[mouthLook];
      const safe = text => text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
      const glyph = (text, part) => Object.hasOwn(face.colors, part)
        ? `<tspan fill="${face.colors[part]}">${safe(text)}</tspan>` : safe(text);
      const ground = Object.hasOwn(face.colors, 'head')
        ? `<rect x="16" y="96" width="228" height="68" rx="34" fill="${face.colors.head}"/>` : '';
      const suffix = tokens => Object.entries(tokens).filter(([item]) => face.wear.includes(item)).map(([, value]) => value).join('');
      const text = '(' + glyph(left, 'eyes') + glyph(mouth, 'mouth') + glyph(right, 'eyes')
        + safe(suffix(glyphs.inside) + ')' + suffix(glyphs.after) + face.wear.map(item => glyphs.wear[item] || '').join(''));
      return ground + `<text class="ui-face-kaomoji" x="130" y="130" dominant-baseline="middle" text-anchor="middle" font-size="42" textLength="220" lengthAdjust="spacingAndGlyphs" fill="currentColor">${text}</text>`;
    }
    const color = {...tables.parts, ...face.colors};
    for (const item of face.wear) color[item] = color[item] || tables.wear[item].default;
    const eye = (name, x) => name === 'open'
      ? `<circle cx="${x}" cy="112" r="16" fill="${color.eyes}" stroke="#1f2937" stroke-width="3"/><circle cx="${x}" cy="112" r="7" fill="#111827"/>`
      : tables.looks.eyes[name].replace(/\{x([+-]\d+)?\}/g, (_, offset) => x + Number(offset || 0)).replaceAll('{e}', color.eyes);
    const eyes = eyeLook === 'open' ? eye('open', 98) + eye('open', 162)
      : eyeLook === 'wink' ? eye('open', 98) + eye('happy', 162) : eye(eyeLook, 98) + eye(eyeLook, 162);
    const mouth = mouthLook === 'smile'
      ? `<path d="M 98 164 Q 130 184 162 164" fill="none" stroke="${color.mouth}" stroke-width="4" stroke-linecap="round"/>`
      : mouthLook === 'none' ? '' : tables.looks.mouth[mouthLook].replaceAll('{m}', color.mouth);
    const cheeks = face.cheeks === 'none' ? ''
      : [84, 176].map(x => `<circle cx="${x}" cy="148" r="12" fill="${color.cheeks}" opacity="0.25"/>`).join('');
    const drawn = face.shape === 'round' ? 'circle' : 'path';
    const outline = drawn === 'circle' ? 'cx="130" cy="130" r="88"' : `d="${tables.heads[face.shape]}" stroke-linejoin="round"`;
    const head = face.style === 'solid' ? tables.solid.replace(/\{(drawn|outline|head)\}/g, (_, key) => ({drawn, outline, head: color.head})[key])
      : `<${drawn} ${outline} fill="${color.head}" stroke="#1f2937" stroke-width="4"/>`;
    const worn = face.wear.map(item => {
      const place = tables.wear[item].right ? ` transform="${tables.wear[item].right}"` : '';
      return `<g${place}>${tables.wear[item].shapes.replaceAll('{c}', color[item])}</g>`;
    }).join('');
    return head + cheeks + eyes + mouth + worn;
  }
function validateRoundFace(data, tables) {
    const keys = FACE_EDITOR_KEYS;
    const options = {expression: ["", ...Object.keys(tables.expressions)], eyes: ["", ...Object.keys(tables.looks.eyes)],
                     mouth: ["", ...Object.keys(tables.looks.mouth)], cheeks: ["", ...Object.keys(tables.looks.cheeks)],
                     shape: Object.keys(tables.heads), style: ["flat", "solid", "kaomoji"]};
    if (!data || typeof data !== "object" || Array.isArray(data) || Object.keys(data).length !== 1 || !Array.isArray(data.blocks) || data.blocks.length !== 1)
      throw Error('one face block required');
    const block = data.blocks[0];
    if (!block || typeof block !== "object" || Array.isArray(block) || !Object.hasOwn(block, "type") || block.type !== 'face' || Object.keys(block).some(key => !['type', ...keys, 'wear', 'colors'].includes(key)))
      throw Error('unsupported face field');
    const face = {expression: '', eyes: '', mouth: '', cheeks: '', shape: 'round', style: 'flat',
                  wear: [], colors: {}, size: '', label: '', ...block};
    for (const key of keys) {
      if (key === 'size') {
        if ('size' in block && (!Number.isInteger(face.size) || face.size < 32 || face.size > 256))
          throw Error('size');
      } else if (typeof face[key] !== 'string' || (key === 'label'
          ? face.label.length > 100 || /[\r\n]/.test(face.label) || face.label !== face.label.trim()
          : !options[key].includes(face[key]))) throw Error(key);
    }
    if (!Array.isArray(face.wear) || face.wear.some(name => typeof name !== 'string' || !Object.hasOwn(tables.wear, name))
        || new Set(face.wear).size !== face.wear.length) throw Error('wear');
    if (!face.colors || typeof face.colors !== 'object' || Array.isArray(face.colors)
        || Object.entries(face.colors).some(([part, value]) => !Object.hasOwn(tables.parts, part)
            || typeof value !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(value))) throw Error('colors');
    if (face.style === 'kaomoji' && (face.shape !== 'round' ||
        Object.keys(face.colors).some(part => !['head','eyes','mouth'].includes(part))))
      throw Error('kaomoji: round shape and head/eyes/mouth colors only');
    return face;
  }
