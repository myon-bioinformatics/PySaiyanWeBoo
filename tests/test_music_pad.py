"""Virtual MIDI pad UI: Assignment surface + SSIS resolve contract."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
SSIS = Path("/agent/repos/SciSeqInfSuites")
if SSIS.is_dir():
    sys.path.insert(0, str(SSIS))

from pswlib.music_pad import (  # noqa: E402
    default_pad_assignments,
    music_pad_html,
    render_music_pad_page,
    timeline_density,
)


class MusicPadTests(unittest.TestCase):
    def setUp(self):
        self.assignments = default_pad_assignments()
        self.resolve = mock.Mock(side_effect=lambda assigns, events: [
            {
                "note": next(a["note"] for a in assigns if a["button"] == ev["ref"]),
                "midi": next(a["midi"] for a in assigns if a["button"] == ev["ref"]),
                "start_us": ev["start_us"],
                "duration_us": ev["duration_us"],
                "ref": ev["ref"],
            }
            for ev in events
        ])

    def test_default_bank_is_sixteen_virtual_pads(self):
        rows = default_pad_assignments()
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows[0]["button"], 0)
        self.assertEqual(rows[0]["midi"], 60)
        self.assertEqual(rows[0]["note"], "C4")
        self.assertEqual(rows[15]["midi"], 75)

    def test_html_embeds_pad_grid_and_timeline_without_new_asset_files(self):
        html = music_pad_html(self.assignments, resolve_plan=self.resolve)
        self.assertIn('data-pad="0"', html)
        self.assertIn("ui-music-pad-timeline", html)
        self.assertIn("Virtual pads only", html)
        self.assertIn("data-pad-export", html)
        self.assertEqual(self.resolve.call_count, 1)
        self.assertNotIn("music-pad.js", html)

    def test_title_escaped_and_bad_inputs_rejected(self):
        html = music_pad_html(
            self.assignments,
            resolve_plan=self.resolve,
            title='<script>x</script>',
        )
        self.assertIn("&lt;script&gt;x&lt;/script&gt;", html)
        with self.assertRaises(ValueError):
            music_pad_html(self.assignments, resolve_plan="nope")  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            default_pad_assignments(count=17)
        with self.assertRaises(ValueError):
            music_pad_html(
                [{"button": 0, "midi": 60}, {"button": 0, "midi": 61}],
                resolve_plan=self.resolve,
            )

    def test_timeline_density_bins(self):
        events = [
            {"start_us": 0, "duration_us": 100},
            {"start_us": 50, "duration_us": 100},
        ]
        dens = timeline_density(events, bins=4)
        self.assertEqual(len(dens), 4)
        self.assertGreaterEqual(sum(dens), 2)

    def test_render_document_and_optional_ssis_resolve(self):
        page = render_music_pad_page(resolve_plan=self.resolve, theme="github-like")
        self.assertIn("<!doctype html>", page.lower())
        self.assertIn("ui-music-pad", page)

        if not (SSIS / "ssislib/music_network.py").is_file():
            self.skipTest("SciSeqInfSuites checkout unavailable")
        from ssislib.music_network import midi_note_name, resolve_assignment_plan

        rows = default_pad_assignments(midi_note_name=midi_note_name)
        events = [
            {"ref": 0, "start_us": 0, "duration_us": 250_000, "velocity": 0.8},
            {"ref": 2, "start_us": 250_000, "duration_us": 250_000, "velocity": 0.7},
        ]
        plan = resolve_assignment_plan(rows, events)
        self.assertEqual([p["note"] for p in plan], ["C4", "D4"])
        html = music_pad_html(rows, resolve_plan=resolve_assignment_plan,
                              midi_note_name=midi_note_name)
        self.assertIn("C4", html)


if __name__ == "__main__":
    unittest.main()
