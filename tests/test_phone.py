import json
import unittest
from unittest.mock import patch

from phone import audio, check, local_sip
from pathlib import Path


def devices():
    def device(index):
        return {"index": index, "mute": False}
    return ({audio.OUT: device(1), audio.IN: device(2)},
            {audio.OUT + ".monitor": device(3), audio.IN + ".monitor": device(4), audio.MIC: device(5)})


class PhoneTests(unittest.TestCase):
    def test_catalog_matches_the_tested_manifest(self):
        manifest = json.loads(Path("manifest.json").read_text())
        entry = json.loads(Path("catalog-entry.json").read_text())
        # Hubs up to 3.1.0-rc8 refuse the whole catalog for an unknown field inside "container",
        # so the catalog entry carries the memory limit next to it.
        self.assertNotIn("memory_mb", entry["container"])
        inner = {**entry, "container": {**entry["container"], "memory_mb": entry["memory_mb"]}}
        self.assertEqual({key: inner[key] for key in manifest}, manifest)
        self.assertEqual(entry["source"]["value"].split(":")[-1], Path("VERSION").read_text().strip())
        self.assertEqual(entry["container"], {"port": 8000, "web_port": 6080, "path": "/mcp"})
        self.assertEqual(entry["memory_mb"], 2048)

    def test_live_requires_exactly_one_browser_pair(self):
        state = dict(paths_ready=True, ambiguous=False, browser_playback=1, browser_microphone=1,
                     inactive_streams=0, muted_device=False)
        self.assertTrue(local_sip.voice_ready(state))
        for change in (dict(ambiguous=True), dict(browser_playback=0), dict(browser_microphone=0),
                       dict(browser_microphone=2)):
            self.assertFalse(local_sip.voice_ready(state | change))
        self.assertFalse(local_sip.voice_ready({"paths_ready": False}))

    def test_the_call_says_the_whole_greeting_once(self):
        frames = [local_sip.greeting_frame(seq) for seq in range(local_sip.TEST_FRAMES)]
        self.assertEqual({len(frame) for frame in frames}, {len(local_sip.PAYLOAD)})
        self.assertEqual(b"".join(frames).strip(b"\xff"), local_sip.GREETING.strip(b"\xff"))

    def test_only_active_streams_from_one_browser_are_ready(self):
        sinks, sources = devices()
        with patch.object(audio, "graph", return_value=(sinks, sources)):
            def ready(playback, capture):
                with patch.object(audio, "items", side_effect=[[playback], [capture]]):
                    return local_sip.voice_ready(audio.status())

            stream = dict(properties={"application.process.binary": "firefox-esr"}, mute=False, corked=False)
            playback, capture = dict(stream, sink=1), dict(stream, source=5)
            self.assertTrue(ready(playback, capture))
            for flags in (dict(mute=True), dict(corked=True), dict(mute=None), dict(corked=None)):
                self.assertFalse(ready(playback | flags, capture))
                self.assertFalse(ready(playback, capture | flags))
            self.assertFalse(ready(playback, dict(capture, properties={"application.process.binary": "chrome"})))
            sources[audio.MIC]["mute"] = True
            self.assertFalse(ready(playback, capture))

    def test_one_page_may_play_through_several_streams(self):
        stream = dict(properties={"application.process.binary": "firefox-esr"}, mute=False, corked=False)
        playback, capture = dict(stream, sink=1), dict(stream, source=5)
        paused = dict(playback, corked=True)
        with patch.object(audio, "graph", return_value=devices()):
            for streams, ready in [([playback, playback], True), ([paused, playback], True),
                                   ([playback, paused], True), ([paused, paused], False)]:
                with patch.object(audio, "items", side_effect=[streams, [capture]]):
                    self.assertEqual(local_sip.voice_ready(audio.status()), ready, streams)

    def test_a_wrong_device_is_not_a_second_tab(self):
        stream = dict(properties={"application.process.binary": "firefox-esr"}, mute=False, corked=False)
        play, mic = dict(stream, sink=1), dict(stream, source=5)
        own_sound, other_app = dict(stream, source=3), dict(play, sink=2, properties={})
        with patch.object(audio, "graph", return_value=devices()):
            for playback, capture, wrong in [([play], [own_sound], True), ([dict(play, sink=2)], [mic], True),
                                             ([play], [mic, own_sound], False), ([play], [mic, mic], False),
                                             ([play, other_app], [own_sound], False), ([play], [mic], False)]:
                with patch.object(audio, "items", side_effect=[playback, capture]):
                    state = audio.status()
                self.assertEqual(state["wrong_device"], wrong, (playback, capture))
                self.assertEqual(state["ambiguous"], (playback, capture) != ([play], [mic]))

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
        sinks, sources = devices()
        playback = {"mute": False, "corked": False, "properties": {"application.process.binary": "chromium",
                                   "media.name": "PRIVATE"}, "sink": 1}
        capture = {"mute": False, "corked": False, "properties": {"application.process.binary": "chromium"}, "source": 5}
        with patch.object(audio, "graph", return_value=(sinks, sources)), \
                patch.object(audio, "items", side_effect=[[playback], [capture],
                                                          [playback], [capture, capture],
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
