"""Drive the actual Tk buttons without signing in or opening a socket."""
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from phone import desktop

state = dict(paths_ready=True, ambiguous=False, muted_device=False, inactive_streams=0,
             browser_playback=0, browser_microphone=0, unexpected_streams=0)
child = SimpleNamespace(returncode=None)
child.poll = lambda: child.returncode
attempts = []
calls = []


def offline(report):
    attempts.append(True)
    if len(attempts) == 1:
        raise RuntimeError("unavailable")
    report(stage="out")
    report(stage="in")
    return "OK"


def probe(*, live=False, report=None, cancel=None, **kwargs):
    if not live:
        return "OK"
    calls.append(True)
    report(stage="live", started=time.monotonic())
    report(point=4, sent=96, peak=73, packets=23, active=14)
    if len(calls) == 1:
        for _ in range(500):
            if cancel.is_set():
                return "Stopped"
            time.sleep(0.01)
        raise TimeoutError
    if len(calls) == 2:
        raise desktop.local_sip.ProbeError("drop", "interrupted")
    return "OK"


def wait(scene):
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        root.update()
        if app.scene == scene:
            return
        time.sleep(0.01)
    raise AssertionError((scene, app.scene))


def press(action):
    root.update()
    visible = [b for b in [*app.panel.buttons.values(), app.return_button]
               if b.winfo_ismapped() and b.action == action]
    assert len(visible) == 1, (action, app.scene)
    visible[0].invoke()
    root.update()


with tempfile.TemporaryDirectory() as runtime, \
        patch.object(desktop.audio, "RUNTIME", Path(runtime)), \
        patch.object(desktop.audio, "status", side_effect=lambda: state.copy()), \
        patch.object(desktop.audio, "offline", side_effect=offline), \
        patch.object(desktop.local_sip, "check", side_effect=probe), \
        patch.object(desktop.sp, "Popen", return_value=child) as launch:
    root = desktop.tk.Tk()
    try:
        app = desktop.Desktop(root)
        app.tick()
        wait("first")
        app.action("firefox")
        launch.assert_not_called()
        state.update(muted_device=True)
        press("check")
        wait("muted_device")
        assert not attempts
        state.update(muted_device=False)
        press("theme")
        press("details")
        assert app.panel.dark and app.panel.expanded
        press("check")
        wait("failed")
        assert not app.passed and not app.panel.buttons["chromium"].winfo_ismapped()
        press("check")
        wait("login")
        assert app.panel.buttons["chromium"].winfo_ismapped()
        press("firefox")
        assert launch.call_args.args[0][0] == "firefox-esr"
        assert not root.winfo_ismapped()
        press("return")
        wait("voice")
        state.update(browser_playback=1, browser_microphone=1)
        wait("ready")
        state.update(inactive_streams=1)  # Muted between refresh and click.
        press("call")
        wait("mute")
        assert not calls
        state.update(inactive_streams=0)
        wait("ready")
        press("call")
        wait("live")
        assert app.sent and app.active == 14 and app.levels[1][4] > 0
        press("chat")
        press("return")
        press("stop")
        wait("stopped")
        assert app.active == 0
        press("call")
        wait("drop")
        assert not app.stop.is_set()
        press("retry")
        wait("ready")
        press("call")
        wait("done")
        assert len(calls) == 3
        child.returncode = 0
        wait("login")
        print("Desktop flow passed")
    finally:
        root.destroy()
