/** 🎨 Element appearance {color, font, size, bold?, italic?} (pswlib/element_appearance.py's twin): one set per track or layer, its own
 fields over the parent's (🌐 the song's or the plan's) over the defaults. Only what someone sets is kept, so a TOON
 original stays as short as what was changed. */
const UI_FONT = "Meiryo, メイリオ, sans-serif";
const HEX = /^#[0-9a-fA-F]{6}$/;
const FONT = /^[\p{L}\p{N}_ ,.\-]+$/u;

export function defaultAppearance(index, colors, trackId, sizes = {}) {
  const color = (trackId && colors[trackId]) || colors[index % colors.length] || "#2563eb";
  return { color: color.toLowerCase(), font: "Meiryo", size: sizes[trackId] ?? 14 };
}

/** The fields a record sets, the valid ones only ({} for none). */
export function explicitAppearance(raw) {
  const out = {};
  if (!raw || typeof raw !== "object") return out;
  if (typeof raw.color === "string" && HEX.test(raw.color)) out.color = raw.color.toLowerCase();
  if (typeof raw.font === "string" && FONT.test(raw.font.trim())) out.font = raw.font.trim();
  const size = Number(raw.size);
  if (raw.size !== "" && raw.size != null && Number.isInteger(size) && size >= 8 && size <= 96) out.size = size;
  for (const key of ["bold", "italic"]) if (typeof raw[key] === "boolean") out[key] = raw[key];   // 𝐁 𝐼 only when set
  return out;
}

export function resolveAppearance(own, parent, base) {
  return { ...base, ...explicitAppearance(parent), ...explicitAppearance(own) };
}

/** A record for an original: undefined when it sets nothing, so the key is left out. */
export function keptAppearance(raw) {
  const out = explicitAppearance(raw);
  return Object.keys(out).length ? out : undefined;
}

/** CSS / canvas font: 𝐁 bold true → 700, false → 400, unset → the caller's usual weight; 𝐼 italic true → italic. */
export function appearanceFontCss(appearance, { weight = "600" } = {}) {
  const face = appearance.bold === true ? "700" : appearance.bold === false ? "400" : weight;
  return `${appearance.italic === true ? "italic " : ""}${face} ${appearance.size}px ${appearance.font},${UI_FONT}`;
}

export function applyTrackChrome(box, appearance, cssVar = "--studio-track-color") {
  if (!box || !appearance) return;
  box.style.setProperty(cssVar, appearance.color);
}

/** 🔤 Text over a painted #rrggbb: black or white, whichever contrasts more (WCAG; one of them always reaches 4.58:1), so a
 clip stays readable whatever the theme around it. */
export function readableTextColor(background) {
  const [r, g, b] = [1, 3, 5].map(i => { const c = parseInt(background.slice(i, i + 2), 16) / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  const y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  return (1.05 / (y + 0.05)) >= ((y + 0.05) / 0.05) ? "#ffffff" : "#000000";
}

export function paintTimelineAppearances(host, rows) {
  if (!host || !rows?.length) return;
  for (const row of rows) {
    const color = row.appearance?.color;
    if (!color) continue;
    const lane = host.querySelector(`.ui-media-track[data-track="${CSS.escape(row.id)}"]`);
    if (!lane) continue;
    const text = HEX.test(color) ? readableTextColor(color) : "";
    lane.querySelectorAll(".ui-media-clip").forEach(clip => { clip.style.background = color; if (text) clip.style.color = text; });
  }
}

/** 🎨 One row: pick 🌐 all (the parent) or a track, then its colour, font, size, <b>B</b> bold and <i>I</i> italic. 🌐 shows the defaults it sets.
 A track shows only the fields it overrides: an inherited font or size stays blank, with the inherited value as its placeholder, and an inherited
 bold or italic stays indeterminate. A field changed is the only one kept; ↺ lets that slot inherit again. readOwn / writeOwn hold a track's own
 record, readParent / writeParent the parent's. */
export function bindStudioTrackAppearance({ words, host, listTracks, readOwn, writeOwn, readParent, writeParent, baseOf, onChange }) {
  const row = document.createElement("div");
  row.className = "ui-studio-track-appearance";
  row.dataset.studioTrackAppearance = "";
  const slot = document.createElement("select");
  slot.className = "ui-input";
  slot.setAttribute("aria-label", words.studio_track_choose);
  const color = document.createElement("input");
  color.type = "color";
  color.setAttribute("aria-label", words.studio_appearance_color);
  const font = document.createElement("input");
  font.type = "text";
  font.className = "ui-input";
  font.setAttribute("aria-label", words.studio_appearance_font);
  font.spellcheck = false;
  const size = document.createElement("input");
  size.type = "number";
  size.className = "ui-input";
  size.min = "8";
  size.max = "96";
  size.step = "1";
  size.setAttribute("aria-label", words.studio_appearance_size);
  const switches = Object.fromEntries(["bold", "italic"].map(key => {
    const box = document.createElement("input");
    box.type = "checkbox";
    box.setAttribute("aria-label", words[`studio_appearance_${key}`]);
    return [key, box];
  }));
  const reset = document.createElement("button");
  reset.type = "button";
  reset.className = "ui-button";
  reset.textContent = words.studio_appearance_reset;
  const labeled = (text, control) => {
    const label = document.createElement("label");
    label.append(text, control);
    return label;
  };
  // B / I in the UI font's own weight and slant (plain <b>, <i>): mathematical letters show as tofu where no font has them
  const mark = (tag, letter) => Object.assign(document.createElement(tag), { textContent: letter + " " });
  row.append(
    labeled(words.studio_track_choose + " ", slot),
    labeled("🎨 ", color),
    labeled(words.studio_appearance_font + " ", font),
    labeled(words.studio_appearance_size + " ", size),
    labeled(mark("b", "B"), switches.bold),
    labeled(mark("i", "I"), switches.italic),
    reset,
  );
  host.append(row);

  const ALL = "";
  const own = id => explicitAppearance(id === ALL ? readParent() : readOwn(id));
  const shown = id => id === ALL ? resolveAppearance(readParent(), null, baseOf(ALL))
    : resolveAppearance(readOwn(id), readParent(), baseOf(id));
  const keep = (id, record) => {
    if (id === ALL) writeParent(record);
    else writeOwn(id, record);
    onChange(id);
  };

  const refreshOptions = () => {
    const chosen = slot.value;
    const tracks = listTracks();
    slot.replaceChildren(new Option(words.studio_appearance_all, ALL), ...tracks.map(track => new Option(track.label, track.id)));
    slot.value = chosen === ALL || tracks.some(track => track.id === chosen) ? chosen : ALL;
    syncFields();
  };

  const syncFields = () => {
    const id = slot.value, appearance = shown(id), kept = own(id), track = id !== ALL;
    const inherited = words.studio_appearance_inherit || "";
    color.value = appearance.color;
    if (track && kept.color == null) color.dataset.inherited = "";
    else delete color.dataset.inherited;
    color.title = track && kept.color == null ? inherited : "";
    if (track && kept.font == null) { font.value = ""; font.placeholder = appearance.font; }
    else { font.value = appearance.font; font.placeholder = ""; }
    if (track && kept.size == null) { size.value = ""; size.placeholder = String(appearance.size); }
    else { size.value = String(appearance.size); size.placeholder = ""; }
    for (const [key, box] of Object.entries(switches)) {
      const follows = track && kept[key] == null;
      box.indeterminate = follows;
      box.checked = appearance[key] === true;
      box.title = follows ? inherited : "";
    }
  };

  // A field typed is kept only when it is valid; an emptied font or size inherits again.
  // Rewrite the row on change, not on every input: "1" is not yet a size, and "Noto " is not yet "Noto Sans".
  const set = (field, value) => {
    const record = { ...own(slot.value), [field]: value };
    keep(slot.value, explicitAppearance(record));
  };

  slot.onchange = syncFields;
  color.oninput = () => { set("color", color.value); syncFields(); };
  font.oninput = () => set("font", font.value);
  font.onchange = syncFields;
  size.oninput = () => set("size", size.value === "" ? "" : Number(size.value));
  size.onchange = syncFields;
  for (const [key, box] of Object.entries(switches)) box.onchange = () => { set(key, box.checked); syncFields(); };
  reset.onclick = () => { keep(slot.value, {}); syncFields(); };

  refreshOptions();
  return { refreshOptions, syncFields };
}
