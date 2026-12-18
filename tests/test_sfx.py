"""sfx.js primitives: extraction boundaries and the Python composer."""
import pytest

import pysaiyanweboo as u
from support import node26, node_value


def test_sfx_module_is_primitives_only():
    js = u._JS["sfx.js"]
    for name in ("export class Sfx", "export function prepareGlass",
                 "export function breakGlass", "dispose()", "napCheck()",
                 "overBudget(", "_impulse(", "_route(", "_clink("):
        assert name in js
    # game-specific sounds, motif tables and upstream couplings stay out
    for absent in ("SwarmSfx", "readingMusic", "MOTIFS", "humStop",
                   "castDrone", "recordPlayer", "shepard"):
        assert absent not in js
    assert "Copyright (c) 2026 balaena01" in js
    assert "ace2f05c45c03162a3ccb73d67b9f8a412a8be68" in js


def test_python_sfx_values_use_shared_module():
    from pswlib import sfx

    markup = sfx.effect_html("glass", id="sfx-one", module_base="./pswb",
                             title="<glass>", volume=0.5)
    assert 'id="sfx-one" data-sfx-effect="glass"' in markup
    assert 'import {Sfx, prepareGlass, breakGlass} from "./pswb/js/sfx.js";' in markup
    assert "sfx.init()" in markup and "sfx.dispose()" in markup
    assert "autoplay" not in markup

    for effect in ("motif", "", None):
        with pytest.raises(ValueError):
            sfx.effect_html(effect, id="sfx-x", module_base="./pswb")
    for volume in (-0.1, 1.1, True, float("nan")):
        with pytest.raises(ValueError):
            sfx.effect_html(id="sfx-x", module_base="./pswb", volume=volume)


def test_sfx_lifecycle_gesture_dispose_reinit():
    """BTK-style lifecycle check in Node with a fake AudioContext:
    gesture init is idempotent, dispose releases, re-init starts clean."""
    node26() or pytest.skip("Node 26+ required")
    result = node_value(
        """
        let made = 0;
        const param = () => ({value: 0, setValueAtTime() {}, setTargetAtTime() {},
                              exponentialRampToValueAtTime() {}});
        const node = () => ({connect(n) { return n || node(); }, gain: param(),
                             frequency: param(), Q: param(), pan: param(),
                             type: "", buffer: null, playbackRate: param(),
                             start() {}, stop() {}});
        globalThis.window = globalThis;
        globalThis.AudioContext = class {
          constructor() { made++; this.state = "suspended"; this.currentTime = 0;
                          this.sampleRate = 48000; this.destination = node(); }
          async resume() { this.state = "running"; }
          async suspend() { this.state = "suspended"; }
          async close() { this.state = "closed"; }
          createGain() { return node(); }
          createOscillator() { return node(); }
          createBufferSource() { return node(); }
          createBiquadFilter() { return node(); }
          createStereoPanner() { return node(); }
          createConvolver() { return node(); }
          createWaveShaper() { return node(); }
          createDynamicsCompressor() { return Object.assign(node(),
            {threshold: param(), knee: param(), ratio: param(),
             attack: param(), release: param()}); }
          createBuffer(ch, len) { return {getChannelData: () => new Float32Array(len)}; }
        };
        const m = await import("./js/sfx.js");
        """,
        """await (async () => {
          const sfx = new m.Sfx();
          const before = sfx.soundState().state;
          sfx.init(); sfx.init();  // duplicate gesture init: one context
          const afterInit = [made, sfx.soundState().state];
          sfx.tone({f: 880, dur: 0.1, vol: 0.1});
          await sfx.dispose();
          const afterDispose = sfx.soundState().state;
          sfx.init();  // re-init after release
          const afterReinit = [made, sfx.soundState().state];
          await sfx.dispose();
          return {before, afterInit, afterDispose, afterReinit};
        })()""",
        None)
    assert result == {"before": "none", "afterInit": [1, "running"],
                      "afterDispose": "none", "afterReinit": [2, "running"]}
