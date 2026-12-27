"""Chat: bubbles in a log, a box that sends on Enter, chips and emoji reactions, split out of pysaiyanweboo.py (Phase 4 of #711).

``chat_html`` draws the chat chat.js binds (with ``python`` for a Pyodide answer and ``keep`` for a conversation kept in this browser), ``chat_react`` is the
reaction rule chat.js's ``chatReact`` repeats, ``chat_link`` the link that opens a chat page and sends a message, and ``chat_message`` /
``chat_markdown`` check and write a kept conversation. ``_chat_python`` checks ``chat_html``'s ``python``. ``pysaiyanweboo`` does not re-export these names:
callers import them from ``pswlib.chat``. The shared helper ``_attr_json`` stays in pysaiyanweboo; ``chat.css`` and ``chat.js`` stay in pysaiyanweboo's
stylesheets and browser modules, so ``component_parts("chat")`` and a chrome with a chat still get them from ``pysaiyanweboo``.
"""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import datetime
from html import escape
from typing import Any
from urllib.parse import quote

from pysaiyanweboo import _attr_json


# --- 💬 Chat: bubbles in a log, a box that sends on Enter, chips that send their text, and emoji reactions on every bubble ----------------------
# The answer is the page's own (a bot, a relay, a model): ``pswbChat.bindChat(document, {respond})``. Reactions stay in the page (a reload clears
# them, nothing is sent); each change is a ``ui-chat-react`` event, so a relay can share it and call ``chatReact`` back with another ``who``.
# ``chat_react`` is the reference; chat.js's ``chatReact`` must agree.
def chat_react(state: dict[str, list[str]] | None, emoji: str, who: str = "me", on: bool | None = None) -> dict[str, list[str]]:
    """😀 One reaction on one chat message: ``state`` maps an emoji to who reacted with it (one person may use several emojis).
    ``on=None`` toggles ``who`` on ``emoji``; ``True`` / ``False`` set it. Returns a new state in first-use order, with no emoji left empty."""
    if type(emoji) is not str or not emoji.strip() or len(emoji) > 16:
        raise ValueError("a reaction is one emoji (1 to 16 characters)")
    if type(who) is not str or not who or len(who) > 64:
        raise ValueError("who is 1 to 64 characters")
    state = state or {}
    if not isinstance(state, dict) or not all(isinstance(k, str) and isinstance(v, list) for k, v in state.items()):
        raise ValueError("state maps an emoji to a list of people")
    next_state: dict[str, list[str]] = {}
    for key, people in [*state.items(), *([] if emoji in state else [(emoji, [])])]:
        people = list(dict.fromkeys(people))
        if key == emoji:
            want = (who not in people) if on is None else bool(on)
            people = people if (who in people) == want else ([*people, who] if want else [p for p in people if p != who])
        if people:
            next_state[key] = people
    return next_state


def chat_link(href: str, text: str) -> str:
    """🔗 The link that opens a chat page and sends ``text`` once it is ready: ``href`` without its fragment, then ``#`` and the
    text as JavaScript's encodeURIComponent writes it. chat.js's ``chatLink`` must agree."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise ValueError("a shared message is 1 to 2000 characters")
    return href.split("#", 1)[0] + "#" + quote(text, safe="-_.!~*'()")


CHAT_SPEAKERS = ("you", "bot")


def chat_message(raw: Any) -> dict[str, str]:
    """💾 One message as chat_html(keep=True) keeps it: ``{"who", "text", "at"}``, ``who`` is ``you`` or ``bot``, ``text`` is the
    bubble's text, ``at`` the moment it was said, exactly as JavaScript's ``toISOString`` writes it (UTC, to the millisecond, year 1900 or
    later). chat.js's ``chatMessage`` must agree; a stored or imported message that fails is refused (ValueError)."""
    if not isinstance(raw, dict):
        raise ValueError("a chat message is an object")
    who, text, at = raw.get("who"), raw.get("text"), raw.get("at")
    if who not in CHAT_SPEAKERS:
        raise ValueError("a chat message's who is you or bot")
    if not isinstance(text, str):
        raise ValueError("a chat message's text is a string")
    try:
        when = datetime.strptime(at, "%Y-%m-%dT%H:%M:%S.%fZ") if isinstance(at, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}\.[0-9]{3}Z", at) else None
    except ValueError:
        when = None
    if when is None or when.year < 1900:
        raise ValueError("a chat message's at is an ISO time as toISOString writes it (YYYY-MM-DDTHH:MM:SS.sssZ)")
    return {"who": who, "text": text, "at": at}


def chat_markdown(messages: Sequence[Any], *, title: str = "chat") -> str:
    """💾 A conversation as Markdown (chat.js's ↓ Markdown, ``chatMarkdown`` its twin): ``# 💬 title``, then for each message a
    ``### who · at`` heading (the exact time kept) and its text as it was said, inside a backtick fence longer than any run of backticks
    in it (at least three), so a heading-like line or an unclosed fence in a message stays that message's text and never becomes structure.
    🧭 #690: this chat's own format (``who · at``), the spec of chat.js; markdown's ``chat_messages_to_markdown`` is the role/content one."""
    if not isinstance(title, str) or not title.strip() or "\n" in title:
        raise ValueError("a chat transcript's title is one line of text")
    if not isinstance(messages, (list, tuple)):
        raise ValueError("messages are a list")
    said = [chat_message(m) for m in messages]
    fence = lambda text: "`" * max([3, *(len(run) + 1 for run in re.findall(r"`+", text))])
    return "\n\n".join(["# 💬 " + title] + [f"### {m['who']} · {m['at']}\n\n{fence(m['text'])}\n{m['text']}\n{fence(m['text'])}" for m in said]) + "\n"


def _chat_python(spec: dict[str, Any]) -> dict:
    """🐍 ``chat_html``'s ``python``, checked: what chat.js reads from ``data-chat-python``."""
    if not isinstance(spec, dict) or set(spec) - {"runtime", "sources", "module", "setup", "reply", "warm"}:
        raise ValueError("python has runtime, sources, module, and optionally setup, reply and warm")
    room = {key: spec.get(key) for key in ("runtime", "sources", "module")}
    listed = room["sources"] if isinstance(room["sources"], (list, tuple)) else [room["sources"]]   # 📦 one bundle, or shared ones then its own
    if (not all(isinstance(room[key], str) and room[key] for key in ("runtime", "module")) or not room["runtime"].endswith("/")
            or not listed or not all(isinstance(source, str) and source.strip() for source in listed)):
        raise ValueError("python needs runtime (a folder, ending in /), sources (a URL, or several in order) and module")
    if not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", room["module"]):
        raise ValueError("python's module is a dotted Python name")
    name = r"[A-Za-z_]\w*"
    setup = spec.get("setup")
    if setup is not None:
        if not isinstance(setup, (list, tuple)) or not setup or not isinstance(setup[0], str) or not re.fullmatch(name, setup[0]):
            raise ValueError("python's setup is [function name, *args]")
        for arg in setup[1:]:
            if isinstance(arg, dict) and (set(arg) != {"url"} or not isinstance(arg["url"], str) or not arg["url"]):
                raise ValueError('a setup argument that is an object is {"url": address}')
        json.dumps(list(setup))                                    # JSON values only
        room["setup"] = list(setup)
    reply = spec.get("reply", "reply")
    if reply is not None and not (isinstance(reply, str) and re.fullmatch(name, reply)):
        raise ValueError("python's reply is a function name, or None (the page answers)")
    room["reply"] = reply
    warm = spec.get("warm", "hover")
    if warm not in ("open", "hover", "idle", "now"):
        raise ValueError("python's warm is open, hover, idle or now")
    room["warm"] = warm
    return room


def chat_html(*, chat_id: str = "chat", placeholder: str = "", chips: Sequence[str | tuple[str, str]] = (),
              reactions: Sequence[str] = ("👍", "❤️", "😂", "🎉", "🤔", "👀"), ready: bool = True, status: str = "",
              share: bool = False, python: dict[str, Any] | None = None, keep: bool = False) -> str:
    """💬 A chat as semantic HTML for chat.js: a log (``role=log``), chips that send their text (``"text"`` or ``("label", "text")``),
    a box that sends on Enter (Shift+Enter: a new line; never while an IME composes) and a status line. ``reactions`` are the emojis
    😀＋ offers on each bubble. ``ready=False`` keeps 📤 off (⏳) until the page calls ``ready()`` (a bot still loading). ``share``:
    🔗 on your bubbles copies a link to the message (``chat_link``), and a page opened with ``#message`` sends it once the bot is
    ready. Everything is escaped.

    ``python``: 🐍 a Python module answers, run by Pyodide in the shared room (async-task.js's ``pythonRoom``, as ``pylab_html``'s)::

        {"runtime": "…/pyodide/", "sources": "chat.json", "module": "bot", "setup": ["configure", {"url": "index.json"}, 3],
         "reply": "reply", "warm": "hover"}

    ``runtime`` is the folder of pyodide.mjs, ``sources`` the URL of a JSON ``{file: text}`` (relative to the page), or several such
    URLs written in order (bundles several rooms share, then this room's own: a later file replaces an earlier one). ``setup`` is called once
    after the import (``{"url": …}`` arrives as an absolute URL); a str it returns is shown after the version. ``reply`` (default
    ``"reply"``; None: the page sets ``respond`` itself) answers each message, with ``chat.context()`` as keyword arguments when the page
    sets one. A page calls any other function with ``chat.python(name, args, kwargs)``. ``warm``: how early the room starts —
    ``"open"``, ``"hover"`` (default), ``"idle"`` or ``"now"`` (chat.js says what each waits for). 📤 waits until Python is in.

    ``keep``: 💾 the conversation is kept in this browser as the journal keeps its entries (keeper ``ui-chat:CHAT_ID``, ``{"version": 1,
    "messages": [...]}``, best effort: storage that is off, full or private keeps nothing and says so), each message ``{"who", "text",
    "at"}`` (``chat_message``), and comes back on a reload; a stored conversation that cannot be read is said and left for the next save.
    ↓ JSON and ↓ Markdown (``chat_markdown``) download it, 🗑️ (pressed twice) forgets it. Messages come back as text."""
    if type(keep) is not bool:
        raise ValueError("keep is True or False")
    if not re.fullmatch(r"[A-Za-z][\w-]{0,63}", chat_id):
        raise ValueError("chat_id is a letter, then up to 63 letters, digits, _ or -")
    picks = [chat_react({}, e) and e for e in reactions]      # each one a valid reaction
    if not picks or len(picks) != len(set(picks)):
        raise ValueError("reactions are one or more distinct emojis")
    pairs = [(c, c) if isinstance(c, str) else tuple(c) for c in chips]
    if not all(len(pair) == 2 and all(isinstance(x, str) and x for x in pair) for pair in pairs):
        raise ValueError("a chip is a text, or a (label, text) pair")
    chip_html = "".join(f'<button class="ui-button" type="button" data-chat-say="{escape(text, quote=True)}">{escape(label)}</button>' for label, text in pairs)
    data = _attr_json(picks, compact=False)
    room = _chat_python(python) if python is not None else None
    ready = ready and room is None                              # 🐍 📤 waits for Python
    off = "" if ready else " disabled"
    py = f' data-chat-python="{_attr_json(room)}"' if room else ""
    io = ('<p class="ui-chat-chips" data-chat-io hidden><button class="ui-button" type="button" data-chat-export="json">↓ JSON</button>'
          '<button class="ui-button" type="button" data-chat-export="md">↓ Markdown</button>'
          '<button class="ui-button" type="button" data-chat-forget>🗑️</button></p>') if keep else ""
    return (f'<section class="ui-chat" id="{chat_id}" data-ui-chat data-chat-reactions="{data}"{" data-chat-share" if share else ""}{" data-chat-keep" if keep else ""}{py}>'
            f'<div class="ui-chat-log" id="{chat_id}-log" role="log" aria-live="polite" data-chat-log></div>'
            f'<p class="ui-chat-chips" data-chat-chips>{chip_html}</p>'
            f'<form class="ui-chat-form" data-chat-form><textarea class="ui-input" id="{chat_id}-input" rows="2" aria-label="💬 message"'
            f' placeholder="{escape(placeholder, quote=True)}" data-chat-input></textarea>'
            f'<button class="ui-button" type="submit" aria-label="send" data-chat-send{off}>{"📤" if ready else "⏳"}</button></form>'
            f'{io}<p class="ui-muted" role="status" data-chat-status>{escape(status)}</p></section>')
