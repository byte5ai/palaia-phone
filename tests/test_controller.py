"""One session shared by the dashboard and the audio worker."""
import json
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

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
        self.killpg = self.enterContext(patch.object(controller.os, "killpg", side_effect=ProcessLookupError))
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

    def test_the_dashboard_learns_why_the_audio_is_ambiguous(self):
        self.ready()
        self.assertIsNone(self.phone.view()["cause"])
        for wrong, cause in ((True, "device"), (False, "tab")):
            self.phone.handle({"state": READY | dict(ambiguous=True, wrong_device=wrong)})
            self.assertEqual((self.phone.view()["scene"], self.phone.view()["cause"]), ("extra", cause))

    def test_retry_after_preflight_failure_and_dropped_call(self):
        self.check.side_effect = [RuntimeError(), "OK", local_sip.ProbeError("drop", "gap"), "OK"]
        self.press("check")
        self.wait("failed")
        self.assertEqual(self.phone.actions(), ["check"])
        self.ready()
        self.press("call")
        self.wait("drop")
        self.assertEqual(self.phone.actions(), ["retry", "firefox"])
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

    def test_browser_restart_answers_at_once_and_ignores_the_old_browser(self):
        self.ready()
        old = self.phone.browser
        gone = threading.Event()
        old.wait.side_effect = lambda _: gone.wait(2)
        new = MagicMock(**{"poll.return_value": None})
        self.launch.return_value = new
        self.status.return_value = READY | {"browser_playback": 0}
        self.wait("voice")
        revision = self.phone.revision
        self.press("firefox")
        view = self.phone.view()
        self.assertGreater(view["revision"], revision)
        self.assertEqual((view["scene"], view["browser"], view["actions"]), ("voice", True, []))
        # The old browser leaving is no failure, and its last audio no news.
        old.poll.return_value = old.returncode = 1
        self.phone.handle(dict(source=old, state=READY))
        self.phone.tick()
        self.assertEqual((self.phone.scene, self.launch.call_count), ("voice", 1))
        self.status.return_value = READY
        gone.set()
        self.wait("ready")
        self.assertIs(self.phone.browser, new)
        self.assertEqual(self.launch.call_count, 2)
        self.assertEqual(*(call.args for call in self.launch.call_args_list))
        self.assertEqual(self.phone.actions(), ["call", "firefox"])

    def test_browser_cannot_be_restarted_during_a_call(self):
        self.ready()
        self.check.side_effect = lambda *, live, report, cancel: cancel.wait(2) and "Stopped"
        self.press("call")
        self.assertFalse(self.phone.action("firefox", self.phone.revision))
        self.press("stop")
        self.wait("stopped")
        self.assertIn("firefox", self.phone.actions())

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


class EndBrowserTests(unittest.TestCase):
    def test_ends_a_browser_that_ignores_quitting_and_its_children(self):
        script = "trap '' TERM; sleep 60 & echo $!; wait; wait"
        with subprocess.Popen(["sh", "-c", script], start_new_session=True,
                              stdout=subprocess.PIPE, text=True) as process:
            child = int(process.stdout.readline())
            controller.end_browser(process, seconds=0.2)
            self.assertIsNotNone(process.poll())
            stat = Path(f"/proc/{child}/stat")
            self.assertTrue(not stat.exists() or stat.read_text().split()[2] == "Z")
