"""Shared common-chrome icons derived from Omakase Icons 1.0.0.

The following SVGs are the MIT-licensed @uv-foundry/icons-core toSvg() output
(variant=stroke, corner=rounded, size=24), from the verified 1.0.0 tarball.
Source: https://registry.npmjs.org/@uv-foundry/icons-core/-/icons-core-1.0.0.tgz
Integrity: sha512-6GezWRJUP6wxbGotbuYzW0PhXPJ66BuA++0//f9sclOI1r9E7gGyBWE1mzjBkdS1EpKL+2zQL7TP+Ti2PnYBAA==

Original license notice:
MIT License

Copyright (c) 2026 UV Foundry LLC

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""

from html import escape

# UI presentation only; the original emoji remains the control identity.
_MARKS = {
    '🔗': 'link',
    '🏠': 'home',
    '⭐': 'star',
    '🔘': 'toggle-left',
    '⚙': 'settings',
    '═': 'menu-two',
    '🗒': 'sticky-note',
    '📂': 'folder-open',
    '💾': 'save',
    '📋': 'clipboard',
    '🚪': 'log-out',
    '❓': 'help-circle',
    '💡': 'lightbulb',
    '⋮': 'more-vertical',
    '⋯': 'more',
    '💬': 'message',
    '📚': 'book-open',
    '🔔': 'bell',
    '🔊': 'volume',
    '🔍': 'search',
    '📌': 'pin',
    '📷': 'camera',
    '🖼': 'image',
    '🎨': 'palette',
    '⬇': 'download',
    '⬆': 'upload',
    '📝': 'edit',
    '🌐': 'globe',
    '≡': 'menu',
    '📍': 'map-pin',
    'ℹ': 'info-circle',
}

_SVG = {
    'volume': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3.75 9.25h3.719l4.781-4v13.5l-4.781-4H3.75Z"/><path d="M15.75 8.75c1 .8 1.5 2.05 1.5 3.25s-.5 2.45-1.5 3.25"/><path d="M18.25 6.25c1.6 1.5 2.5 3.65 2.5 5.75s-.9 4.25-2.5 5.75"/></svg>',
    'link': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9.75 7.75h-2.5c-2.21 0-4 2.29-4 4.5s1.79 4 4 4h2.5"/><path d="M14.25 7.75h2.5c2.21 0 4 2.29 4 4.5s-1.79 4-4 4h-2.5"/><path d="M8.25 12.25h7.5"/></svg>',
    'home': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3.75 10 12 3.75 20.25 10v10.75H3.75Z"/><path d="M9.25 20.75v-4c0-1.1 1.1-2 2.2-2h1.1c1.1 0 2.2.9 2.2 2v4"/></svg>',
    'star': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m12 2.45 2.939 6.205 6.809.878-4.993 4.712 1.27 6.747L12 17.7l-6.025 3.292 1.27-6.747-4.993-4.712 6.809-.878Z"/></svg>',
    'toggle-left': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 6.25h7a5.75 5.75 0 1 1 0 11.5h-7a5.75 5.75 0 1 1 0-11.5z"/><path d="M6.25 12a2.25 2.25 0 1 1 4.5 0 2.25 2.25 0 0 1-4.5 0z"/></svg>',
    'settings': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m10.114 5.067.474-2.317h2.824l.474 2.317 1.913.736 1.939-1.337 1.796 1.796-1.337 1.939.736 1.913 2.317.474v2.824l-2.317.474-.736 1.913 1.337 1.939-1.796 1.796-1.939-1.337-1.913.736-.474 2.317h-2.824l-.474-2.317-1.913-.736-1.939 1.337-1.796-1.796 1.337-1.939-.736-1.913-2.317-.474v-2.824l2.317-.474.736-1.913-1.337-1.939 1.796-1.796 1.939 1.337Z"/><path d="M8.75 12c0-1.657 1.593-3.25 3.25-3.25s3.25 1.593 3.25 3.25-1.593 3.25-3.25 3.25S8.75 13.657 8.75 12z"/></svg>',
    'sticky-note': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5.25 3.25h13.5c1.1 0 2 .9 2 2v9l-6.5 6.5h-9c-1.1 0-2-.9-2-2V5.25c0-1.1.9-2 2-2z"/><path d="M20.75 14.25h-4.5c-1.1 0-2 .9-2 2v4.5"/></svg>',
    'folder-open': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 19.25V6.75c0-1.1.9-2 2-2h4.5l2 2.5h5c1.1 0 2 .9 2 2v2.5"/><path d="M6.75 11.75h13.5c.75 0 1.2.65.9 1.3l-2.55 5.4c-.25.5-.8.8-1.4.8H2.75l2.65-6.6c.2-.55.75-.9 1.35-.9z"/></svg>',
    'save': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5.145 3.25H16l4.75 4.769V18.83c0 1.105-.79 1.92-1.895 1.92H5.145c-1.105 0-1.895-.815-1.895-1.92V5.145c0-1.105.79-1.895 1.895-1.895z"/><path d="M7.75 3.25v4.5h6.5v-4.5"/><path d="M7.75 20.75v-6h8.5v6"/></svg>',
    'clipboard': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M7.25 4.25h9.5a2.5 2.5 0 0 1 2.5 2.5v12a2.5 2.5 0 0 1-2.5 2.5h-9.5a2.5 2.5 0 0 1-2.5-2.5v-12a2.5 2.5 0 0 1 2.5-2.5z"/><path d="M9.639 2.75H14.5c.69 0 1.25.56 1.25 1.25v1c0 .69-.56 1.25-1.25 1.25H9.639c-.69 0-1.389-.56-1.389-1.25V4c0-.69.699-1.25 1.389-1.25z"/><path d="M8.25 10.75h7.5"/><path d="M8.25 14.75h5"/></svg>',
    'log-out': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9.25 20.25h-3.5c-1.1 0-2-.9-2-2V5.875c0-1.1.9-2.125 2-2.125h3.5"/><path d="M9.75 12.25h10.5"/><path d="m16.05 8 4.2 4.25-4.2 4"/></svg>',
    'help-circle': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 11.929c0-4.971 4.529-9.179 9.5-9.179s9 4.208 9 9.179-4.029 9.321-9 9.321-9.5-4.35-9.5-9.321z"/><path d="M9.25 9.339c0-1.4 1.6-2.589 3-2.589s2.5 1.189 2.5 2.589c0 2-2.5 2.402-2.5 4.402"/><path d="M12.25 17.108v.05"/></svg>',
    'lightbulb': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.75c-3.6 0-6.75 2.85-6.75 6.5 0 2.25 1.267 3.95 2.667 5.25.75.6 1.333 1.25 1.333 2.25h5.5c0-1 .583-1.65 1.333-2.25 1.4-1.3 2.667-3 2.667-5.25 0-3.65-3.15-6.5-6.75-6.5z"/><path d="M9.75 21.25h4.5"/></svg>',
    'more': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/><path d="M11 12a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/><path d="M18 12a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/></svg>',
    'more-vertical': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M11 5a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/><path d="M11 12a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/><path d="M11 19a1 1 0 1 1 2 0 1 1 0 0 1-2 0z" fill="currentColor"/></svg>',
    'message': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.25 3.75h11.5a2.5 2.5 0 0 1 2.5 2.5v9a2.5 2.5 0 0 1-2.5 2.5H10.5l-4.25 3v-3a2.5 2.5 0 0 1-2.5-2.5v-9a2.5 2.5 0 0 1 2.5-2.5z"/><path d="M7.75 8.75h8.5"/><path d="M7.75 12.75h5.5"/></svg>',
    'book-open': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.25 6.25c-1.5-1.35-4.25-2-9.5-2v13.5c5.25 0 8 .65 9.5 2 1.5-1.35 3.75-2 9-2V4.25c-5.25 0-7.5.65-9 2z"/><path d="M12.25 6.25v13.5"/></svg>',
    'bell': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M5.75 9.981c0-3.31 2.94-6.231 6.25-6.231s6.25 2.921 6.25 6.231v3.894l2 3.375H3.75l2-3.375Z"/><path d="M9.656 19.583c.55.9 1.444 1.167 2.344 1.167s1.794-.267 2.344-1.167"/></svg>',
    'search': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3.75 11a7.25 7.25 0 1 1 14.5 0 7.25 7.25 0 0 1-14.5 0z"/><path d="m16.25 16.25 4.25 4.25"/></svg>',
    'pin': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8.337 3.25h7.5l-.957 6.5c2 1 2.87 2.75 2.87 4.5H6.25c0-1.75 1.13-3.5 3.13-4.5Z"/><path d="M12.25 14.25v7"/></svg>',
    'camera': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 8.932c0-1.105.895-2.182 2-2.182h2.5l1.536-2.5h6.428l1.536 2.5h2.5c1.105 0 2 1.077 2 2.182v9.164c0 1.105-.895 2.154-2 2.154H4.75c-1.105 0-2-1.049-2-2.154Z"/><path d="M8.25 13.25c0-1.933 1.817-3.5 3.75-3.5s3.75 1.567 3.75 3.5-1.817 3.5-3.75 3.5-3.75-1.567-3.75-3.5z"/></svg>',
    'image': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.45 3.75h11.223c1.657 0 3.077 1.543 3.077 3.2v10.214c0 1.657-1.42 3.086-3.077 3.086H6.45c-1.657 0-3.2-1.429-3.2-3.086V6.95c0-1.657 1.543-3.2 3.2-3.2z"/><path d="M7.25 9.5a1.75 1.75 0 1 1 3.499-.001A1.75 1.75 0 0 1 7.25 9.5z"/><path d="M3.25 17.164 9 12.021l4.058 4.115 2.564-2.572 5.128 4.629"/></svg>',
    'palette': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.133 3.25C7.233 3.25 3.25 7.1 3.25 12s3.983 8.75 8.883 8.75c1.4 0 2.117-.95 2.117-2.15 0-.7-.265-1.2-.565-1.7s-.435-1-.435-1.5c0-1.2.85-2.15 2.05-2.15h1.95c1.95 0 3.5-1.55 3.5-3.5 0-3.65-3.717-6.5-8.617-6.5z"/><path d="M7.565 12.25v.05"/><path d="M9.595 7.75v.05"/><path d="M14.25 7v.05"/></svg>',
    'download': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.25 3.25v11.5"/><path d="m7.469 10.045 4.781 4.705 4.5-4.705"/><path d="M3.75 15.25v2.5c0 1.4 1.256 2.5 2.656 2.5H17.75c1.4 0 2.5-1.1 2.5-2.5v-2.5"/></svg>',
    'upload': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12.25 14.75V3.25"/><path d="M7.469 7.955 12.25 3.25l4.5 4.705"/><path d="M3.75 15.25v2.5c0 1.4 1.256 2.5 2.656 2.5H17.75c1.4 0 2.5-1.1 2.5-2.5v-2.5"/></svg>',
    'edit': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m4 20 .6-3.6 11-11c.8-.8 2-.8 2.8 0l.2.2c.8.8.8 2 0 2.8l-11 11Z"/><path d="m13.5 7.5 3 3"/></svg>',
    'globe': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 12.25c0-4.971 4.279-9.5 9.25-9.5s9.25 4.529 9.25 9.5-4.279 9-9.25 9-9.25-4.029-9.25-9z"/><path d="M2.75 12.25h18.5"/><path d="M12 2.75c-2.5 2.5-3.75 6.1-3.75 9.5s1.25 6.5 3.75 9c2.5-2.5 3.75-5.6 3.75-9s-1.25-7-3.75-9.5z"/></svg>',
    'menu': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3.75 5.75h16.5"/><path d="M3.75 12.25h16.5"/><path d="M3.75 18.25h16.5"/></svg>',
    'menu-two': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3.75 5.75h16.5"/><path d="M3.75 18.25h16.5"/></svg>',
    'map-pin': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M12 21.25S4.75 14.9 4.75 9.5c0-3.9 3.35-6.75 7.25-6.75s7.25 2.85 7.25 6.75c0 5.4-7.25 11.75-7.25 11.75z"/><path d="M9.25 9.5c0-1.381 1.369-2.75 2.75-2.75s2.75 1.369 2.75 2.75-1.369 2.75-2.75 2.75-2.75-1.369-2.75-2.75z"/></svg>',
    'info-circle': '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.75 11.798c0-4.971 4.529-9.048 9.5-9.048s9 4.077 9 9.048-4.029 9.452-9 9.452-9.5-4.481-9.5-9.452z"/><path d="M12.25 10.75v5.5"/><path d="M12.25 7.5v.05"/></svg>',
}

def icon_html(glyph: str) -> str:
    """Return a fixed provider SVG for an eligible control, never user SVG.

    A hidden copy retains the control’s old textContent and identity; the
    accessible name belongs to the existing button/link/summary. Unknown marks
    retain their original emoji, including world and toy-specific pictures.
    """
    identity = glyph.replace("\ufe0f", "").replace("\ufe0e", "")
    name = _MARKS.get(identity)
    if name is None:
        return glyph
    svg = _SVG[name].replace("<svg ", f'<svg class="ui-chrome-icon" data-ui-chrome-icon="{name}" ', 1)
    return svg + f'<span hidden aria-hidden="true">{escape(glyph)}</span>'


def license_html() -> str:
    """Include the provider notice with an emitted document, without a network asset."""
    return "<!-- Omakase Icons 1.0.0; derived SVGs.\n" + __doc__.split("Source:", 1)[1].strip() + "\n-->"
