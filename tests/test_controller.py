"""One session shared by the dashboard and the audio worker."""
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from phone import controller, local_sip

run_check = controller.check.check

READY = dict(paths_ready=True, ambiguous=False, muted_device=False, inactive_streams=0,
             browser_playback=1, browser_microphone=1, unexpected_streams=0)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.phone = controller.Controller()
        self.status = self.enterContext(patch.object(controller.audio, "status", return_value=READY.copy()))
        self.launch = self.enterContext(patch.object(controller.sp, "Popen"))
        self.launch.return_value.poll.return_value = None
        self.check = self.enterContext(patch.object(controller.check, "check", return_value="OK"))

    def wait(self, scene):
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            self.phone.tick()
            if self.phone.scene == scene:
                return
            time.sleep(0.01)
        self.fail((scene, self.phone.scene))

    def press(self, action):
        self.assertTrue(self.phone.action(action, self.phone.revision))

    def ready(self):
        self.press("check")
        self.wait("login")
        self.press("firefox")
        self.wait("ready")

    def test_closed_command_set_and_preflight(self):
        for action in ("firefox", "chromium", "call", "retry", "stop", "open", "https://example.org"):
            self.assertFalse(self.phone.action(action, 0))
        self.launch.assert_not_called()
        self.check.assert_not_called()
        self.check.side_effect = local_sip.ProbeError("mute", "internal details")
        self.press("check")
        self.wait("muted_device")
        self.assertEqual(self.phone.actions(), ["check"])
        self.assertNotIn("internal details", json.dumps(self.phone.view()))

    def test_muting_between_display_and_click_blocks_sip(self):
        self.ready()
        self.status.return_value = READY | {"inactive_streams": 1}
        self.check.side_effect = run_check
        with tempfile.TemporaryDirectory() as runtime, \
                patch.object(controller.audio, "RUNTIME", Path(runtime)), \
                patch.object(local_sip, "check") as sip:
            self.press("call")
            self.wait("mute")
            sip.assert_not_called()
        self.assertNotIn("call", self.phone.actions())

    def test_retry_after_preflight_failure_and_dropped_call(self):
        self.check.side_effect = [RuntimeError(), "OK", local_sip.ProbeError("drop", "gap"), "OK"]
        self.press("check")
        self.wait("failed")
        self.assertEqual(self.phone.actions(), ["check"])
        self.ready()
        self.press("call")
        self.wait("drop")
        self.assertEqual(self.phone.actions(), ["retry"])
        self.press("retry")
        self.wait("ready")
        self.press("call")
        self.wait("done")
        self.launch.assert_called_once()

    def test_stale_and_duplicate_commands_cannot_start_a_second_test(self):
        self.ready()
        self.launch.assert_called_once()
        revision = self.phone.revision
        self.press("call")
        self.assertFalse(self.phone.action("call", self.phone.revision))
        self.wait("done")
        self.assertFalse(self.phone.action("call", revision))
        self.assertEqual(self.check.call_count, 2)

    def test_disconnect_does_not_cancel_or_restart_the_measurement(self):
        self.ready()

        def run(*, live, report, cancel):
            report(stage="live", started=time.monotonic())
            report(point=5, peak=54, sent=96, packets=30, active=12)
            cancel.wait(2)
            return "Stopped"

        self.check.side_effect = run
        self.press("call")
        self.wait("live")
        a = self.phone.view()
        b = self.phone.view()
        self.assertEqual(a["revision"], b["revision"])
        self.assertEqual(a["routes"], ["sent", "signal"])
        self.assertEqual(b["levels"][1][5], 54)
        self.assertEqual(b["actions"], ["stop"])
        self.assertEqual(a["packets"], 30)
        self.assertEqual(self.check.call_count, 2)
        self.press("stop")
        self.wait("stopped")
        self.assertEqual(self.phone.view()["active"], 0)

    def test_only_validated_audio_is_ready_and_private_fields_do_not_escape(self):
        self.ready()
        for change, scene in [(dict(ambiguous=True), "extra"), (dict(paths_ready=False), "devices"),
                              (dict(inactive_streams=1, browser_microphone_inactive=True), "mute"),
                              (dict(browser_playback=0), "voice")]:
            self.phone.handle(dict(state=READY | change | {"media.name": "PRIVATE"}))
            self.assertEqual(self.phone.scene, scene)
            self.assertFalse(self.phone.action("call", self.phone.revision))
            self.assertNotIn("PRIVATE", json.dumps(self.phone.view()))

    def test_closed_browser_drops_stale_poll_results(self):
        self.ready()
        proc = self.phone.browser
        proc.poll.return_value = proc.returncode = 0
        self.wait("login")
        self.phone.handle(dict(source=proc, state=READY))
        self.assertEqual(self.phone.scene, "login")
        self.assertFalse(self.phone.view()["browser"])
        self.assertNotIn("call", self.phone.actions())
