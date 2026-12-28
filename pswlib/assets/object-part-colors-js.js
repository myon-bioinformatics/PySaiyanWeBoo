function bindObjectPartColors(scope, parts, {root = document, paint, saved = {}, onChange} = {}) {
  const $ = suffix => root.querySelector(`[id="${scope}-${suffix}"]`);
  const partSel = $('part'), partColor = $('part-color');
  const partById = id => parts.find(p => p.id === id);
  const changed = Object.create(null);
  const draw = paint || ((spec, hex) => {
    for (const id of spec.targets) document.getElementById(id)?.setAttribute(spec.paint, hex || spec.default);
  });
  const put = (spec, hex) => {
    const value = typeof hex === 'string' && /^#[0-9a-f]{6}$/i.test(hex) ? hex.toLowerCase() : null;
    if (value && value !== spec.default) changed[spec.id] = value; else delete changed[spec.id];
    draw(spec, changed[spec.id] || null);
  };
  const sync = () => {
    const spec = partById(partSel.value);
    if (spec) partColor.value = changed[spec.id] || spec.default;
  };
  const tell = () => { sync(); onChange?.({...changed}); };
  const set = (id, hex) => { const spec = partById(id); if (spec) { put(spec, hex); tell(); } };
  const load = colors => { for (const spec of parts) put(spec, colors != null && Object.hasOwn(colors, spec.id) ? colors[spec.id] : null); sync(); };
  load(saved);
  partSel.addEventListener('change', sync);
  partColor.addEventListener('input', () => set(partSel.value, partColor.value));
  $('reset-part').addEventListener('click', () => set(partSel.value, null));
  $('reset-parts').addEventListener('click', () => { for (const spec of parts) put(spec, null); tell(); });
  sync();
  return {sync, set, load, changed: () => ({...changed})};
}
