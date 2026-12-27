import json
import unittest
from unittest.mock import patch

from phone import audio, check, local_sip
from pathlib import Path


class PhoneTests(unittest.TestCase):
    def test_catalog_matches_the_tested_manifest(self):
        manifest = json.loads(Path("manifest.json").read_text())
        entry = json.loads(Path("catalog-entry.json").read_text())
        self.assertEqual({key: entry[key] for key in manifest}, manifest)
        self.assertEqual(entry["source"]["value"].split(":")[-1], Path("VERSION").read_text().strip())
        self.assertEqual(entry["container"], {"port": 8000, "web_port": 6080, "path": "/mcp"})

    def test_live_requires_exactly_one_browser_pair(self):
        state = dict(paths_ready=True, ambiguous=False, browser_playback=1, browser_microphone=1)
        self.assertTrue(local_sip.voice_ready(state))
        for change in (dict(ambiguous=True), dict(browser_playback=2), dict(browser_microphone=0)):
            self.assertFalse(local_sip.voice_ready(state | change))
        self.assertFalse(local_sip.voice_ready({"paths_ready": False}))

    def test_isolation_detects_crossed_or_leaking_signals(self):
        with patch.object(audio, "recording") as recorder, patch.object(audio, "play"), \
                patch.object(audio.time, "sleep"):
            from contextlib import nullcontext
            a, b = audio.tone(600, 0.1), audio.tone(1000, 0.1)
            for x, y in [(b, a), (a + b, b), (a, b + a), (b"", b)]:
                recorder.side_effect = [nullcontext(x), nullcontext(y)]
                with self.assertRaises(RuntimeError):
                    audio.offline()
            recorder.side_effect = [nullcontext(a), nullcontext(b)]
            self.assertIn("leakage [0, 0]", audio.offline())

    def test_partial_setup_rolls_back_only_owned_modules(self):
        with patch.object(audio, "graph", return_value=({}, {})), patch.object(audio, "wait_for"), \
                patch.object(audio, "pactl", side_effect=["44", "91", RuntimeError(), "", ""]) as ctl:
            with self.assertRaises(RuntimeError), audio.bridge():
                self.fail("unexpected setup success")
            self.assertEqual([x.args for x in ctl.call_args_list[-2:]],
                             [("unload-module", "91"), ("unload-module", "44")])

    def test_refuse_collision(self):
        with patch.object(audio, "graph", return_value=({audio.IN: 1}, {})), \
                patch.object(audio, "wait_for"), patch.object(audio, "pactl") as ctl:
            with self.assertRaises(RuntimeError), audio.bridge():
                self.fail("existing sink adopted")
            ctl.assert_not_called()

    def test_reporting_does_not_disclose_stream_details(self):
        sinks = {audio.OUT: 1, audio.IN: 2}
        sources = {audio.OUT + ".monitor": 3, audio.IN + ".monitor": 4, audio.MIC: 5}
        playback = {"properties": {"application.process.binary": "chromium",
                                   "media.name": "PRIVATE"}, "sink": 1}
        capture = {"properties": {"application.process.binary": "chromium"}, "source": 5}
        with patch.object(audio, "graph", return_value=(sinks, sources)), \
                patch.object(audio, "items", side_effect=[[playback], [capture],
                                                          [playback, playback], [capture],
                                                          [dict(playback, sink=2)], []]):
            state = audio.status()
            self.assertEqual((state["browser_playback"], state["browser_microphone"]), (1, 1))
            self.assertNotIn("PRIVATE", json.dumps(state))
            self.assertFalse(state["ambiguous"])
            self.assertTrue(audio.status()["ambiguous"])
            self.assertEqual(audio.status()["unexpected_streams"], 1)

    def test_no_probing_with_live_or_missing_audio(self):
        for state in ({"paths_ready": True, "browser_playback": 1}, {"paths_ready": False}):
            with patch.object(audio, "status", return_value=state):
                self.assertFalse(check.idle())


if __name__ == "__main__":
    unittest.main()
