"""📷 The camera backdrop: host stage over a local-only camera, WebXR probed, never entered."""
import re
import unittest

from pswlib.camera_backdrop import camera_backdrop_html
from support import node26, node_js


def script_of(page):
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    assert len(scripts) == 1
    return scripts[0]


class CameraBackdropTests(unittest.TestCase):
    def test_stage_video_and_toggle_are_drawn(self):
        page = camera_backdrop_html(stage_html='<div id="model-view"></div>',
                                    words={"on": "📷 <カメラ>"})
        self.assertIn('id="camera-backdrop"', page)
        self.assertIn("<video muted autoplay playsinline hidden", page)
        self.assertLess(page.index("<video"), page.index('id="model-view"'))   # video behind the host stage
        self.assertIn('aria-pressed="false">📷 &lt;カメラ&gt;</button>', page)
        self.assertIn('role="status" aria-live="polite"', page)
        self.assertIn("object-fit:cover", page)

    def test_script_stays_local_and_only_probes_webxr(self):
        script = script_of(camera_backdrop_html(facing="user"))
        self.assertIn('getUserMedia(\n        {audio: false, video: {facingMode: {ideal: facing}}}', script)
        self.assertIn('"user"', script)
        self.assertIn("track.stop()", script)
        self.assertIn('addEventListener("pagehide", stop)', script)
        self.assertIn('isSessionSupported?.("immersive-ar")', script)
        for forbidden in ("requestSession", "fetch(", "MediaRecorder", "localStorage"):
            self.assertNotIn(forbidden, script)

    @unittest.skipUnless(node26(), "Node 26 for the script syntax check")
    def test_script_is_valid_javascript(self):
        # The IIFE touches document at once, so syntax-check it without running it.
        script = script_of(camera_backdrop_html())
        node_js(f"new Function({script!r}); console.log('ok')")

    def test_refuses_broken_specs(self):
        for kwargs in ({"element_id": "x<style>"}, {"element_id": ""}, {"facing": "sideways"},
                       {"words": {"nope": "x"}}, {"words": {"on": "  "}}, {"stage_html": 3}):
            with self.assertRaises(ValueError, msg=repr(kwargs)):
                camera_backdrop_html(**kwargs)


if __name__ == "__main__":
    unittest.main()
