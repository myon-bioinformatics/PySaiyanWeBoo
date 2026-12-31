"""📷 Camera backdrop: the device camera behind a host's own stage, for AR-style overlays.

The host puts its content (a canvas, a Plotly mesh, emoji actors) inside the
stage this part draws; the camera video sits behind it (``object-fit: cover``,
never recorded, stored or sent — the stream stays in the page and every track
stops when the backdrop is switched off or the page hides). This is the shared
form of the backdrop the Portfolio worlds hand-roll for their 📷 real-space
floor, so a 3D studio can lay its mesh over the room the same way.

WebXR is only probed, never entered: ``navigator.xr.isSessionSupported``
for ``immersive-ar`` is reported on the root as ``data-xr`` (``supported`` /
``unsupported`` / ``unknown``) and in the status line, so a host can say
whether a true AR session would be possible on this device (Android Chrome
and Quest today; iPhone Safari has no WebXR, where this camera backdrop is
the fallback that still works). No session, hit test or anchor lives here.
"""
from __future__ import annotations

import re
from html import escape
from typing import Mapping

from pswlib.shared import classic_script, script_json

__all__ = ["camera_backdrop_html"]

_WORDS = {
    "label": "📷 Camera backdrop",
    "on": "📷 Show the camera behind this stage",
    "off": "🧹 Hide the camera",
    "live": "📷 The camera is behind this stage. Nothing is recorded or sent.",
    "unavailable": "📷 ⚠️ The camera is not available here.",
    "xr_supported": "WebXR immersive-ar: supported on this device.",
    "xr_unsupported": "WebXR immersive-ar: not supported on this device; the camera backdrop still works.",
    "xr_unknown": "WebXR immersive-ar: could not be checked on this device.",
}
_FACING = ("environment", "user")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]*\Z")

_CSS = """
.ui-camera-backdrop-stage{position:relative;overflow:hidden}
.ui-camera-backdrop-stage>video{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;
  pointer-events:none;user-select:none;-webkit-user-select:none}
.ui-camera-backdrop-stage>video[hidden]{display:none}
.ui-camera-backdrop-row{display:flex;flex-wrap:wrap;gap:.5rem;align-items:center;margin-top:.5rem}
.ui-camera-backdrop-row button{min-height:44px}
.ui-camera-backdrop-status{margin:0}
"""

_SCRIPT = """
(() => {
  const root = document.getElementById(%(id)s);
  if (!root || root.dataset.cameraBackdropBound) return;
  root.dataset.cameraBackdropBound = "1";
  const words = %(words)s, facing = %(facing)s;
  const video = root.querySelector("video"), button = root.querySelector("button"),
        status = root.querySelector("[data-camera-status]");
  let stream = null, pending = false;
  const say = key => { status.textContent = words[key]; };
  const stop = () => {
    for (const track of stream?.getTracks() ?? []) track.stop();
    stream = null; video.srcObject = null; video.hidden = true;
    root.removeAttribute("data-camera-live");
    button.setAttribute("aria-pressed", "false"); button.textContent = words.on;
  };
  button.addEventListener("click", async () => {
    if (stream) { stop(); say(root.dataset.xr === "supported" ? "xr_supported"
      : root.dataset.xr === "unsupported" ? "xr_unsupported" : "xr_unknown"); return; }
    if (pending) return;
    if (!navigator.mediaDevices?.getUserMedia) { say("unavailable"); return; }
    pending = true;
    try {
      const got = await navigator.mediaDevices.getUserMedia(
        {audio: false, video: {facingMode: {ideal: facing}}});
      if (!root.isConnected) { for (const track of got.getTracks()) track.stop(); return; }
      stream = got; video.srcObject = stream; video.hidden = false;
      await video.play().catch(() => {});
      root.dataset.cameraLive = "";
      button.setAttribute("aria-pressed", "true"); button.textContent = words.off;
      say("live");
    } catch { stop(); say("unavailable"); }
    finally { pending = false; }
  });
  addEventListener("pagehide", stop);
  // 🥽 Probe only: asking whether immersive-ar exists starts no session and prompts for nothing.
  const probe = navigator.xr?.isSessionSupported?.("immersive-ar");
  if (!probe) { root.dataset.xr = "unsupported"; say("xr_unsupported"); }
  else probe.then(ok => { root.dataset.xr = ok ? "supported" : "unsupported";
                          if (!stream) say(ok ? "xr_supported" : "xr_unsupported"); },
                  () => { root.dataset.xr = "unknown"; if (!stream) say("xr_unknown"); });
})();
"""


def camera_backdrop_html(*, element_id: str = "camera-backdrop", facing: str = "environment",
                         words: Mapping[str, str] | None = None, stage_html: str = "") -> str:
    """📷 A stage with the device camera behind the host's ``stage_html`` (trusted markup, drawn over the video).

    ``facing`` is ``"environment"`` (the rear camera, for looking at a room) or ``"user"``.
    ``words`` overrides any of the status/button texts; unknown keys are refused so a typo
    cannot silently keep the default. The toggle is a real button with ``aria-pressed``;
    the status line is a polite live region that first reports the WebXR probe.
    """
    if not isinstance(element_id, str) or not _ID.fullmatch(element_id):
        raise ValueError("camera backdrop element_id is a plain HTML id")
    if facing not in _FACING:
        raise ValueError("camera backdrop facing is 'environment' or 'user'")
    merged = dict(_WORDS)
    if words is not None:
        if not isinstance(words, Mapping) or not set(words) <= set(_WORDS) \
                or not all(isinstance(value, str) and value.strip() for value in words.values()):
            raise ValueError("camera backdrop words override known non-empty texts")
        merged.update(words)
    if not isinstance(stage_html, str):
        raise ValueError("camera backdrop stage_html is trusted markup text")
    key = escape(element_id, quote=True)
    script = _SCRIPT % {"id": script_json(element_id), "words": script_json(merged),
                        "facing": script_json(facing)}
    return (
        f'<section class="ui-camera-backdrop" id="{key}" aria-label="{escape(merged["label"], quote=True)}">'
        f"<style>{_CSS}</style>"
        f'<div class="ui-camera-backdrop-stage" data-camera-stage>'
        f'<video muted autoplay playsinline hidden aria-hidden="true"></video>{stage_html}</div>'
        f'<div class="ui-camera-backdrop-row">'
        f'<button type="button" class="ui-button" aria-pressed="false">{escape(merged["on"])}</button>'
        f'<p class="ui-camera-backdrop-status" role="status" aria-live="polite" data-camera-status>'
        f'{escape(merged["xr_unknown"])}</p></div></section>'
        + classic_script(script)
    )
