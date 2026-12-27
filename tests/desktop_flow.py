"""Exercise the actual Tk buttons on the container display, without signing in."""
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

from phone import desktop

state = dict(paths_ready=True, ambiguous=False, muted_device=False, inactive_streams=0,
             browser_playback=0, browser_microphone=0, unexpected_streams=0)
processes = []
ticks = []


def spawn(cmd, **kwargs):
    child = SimpleNamespace(returncode=None, stdout=BytesIO(), command=cmd)
    child.poll = lambda: child.returncode
    processes.append(child)
    return child


def widgets(parent):
    for child in parent.winfo_children():
        yield child
        yield from widgets(child)


def exercise(root):
    try:
        root.update()
        buttons = {w.cget("text"): w for w in widgets(root) if isinstance(w, desktop.ttk.Button)}
        check = buttons["Run audio + SIP checks"]
        browser = buttons["Open Firefox ESR"]
        start = buttons["10-second local call"]
        stop = buttons["Stop call"]
        back = buttons["Back to browser"]

        def enabled(control):
            return control.instate(["!disabled"]) and control.winfo_ismapped()

        def tick():
            ticks.pop(0)()
            root.update()

        assert enabled(check) and not enabled(browser) and not enabled(start)
        check.invoke()
        processes[-1].returncode = 1
        tick()
        assert enabled(check) and not enabled(browser)
        check.invoke()
        processes[-1].returncode = 0
        tick()
        assert enabled(browser)
        browser.invoke()
        assert enabled(back) and not enabled(start)
        state.update(browser_playback=1, browser_microphone=1)
        tick()
        assert enabled(start)
        state.update(inactive_streams=1)
        start.invoke()  # Muted between the last refresh and the click.
        assert len(processes) == 3 and not enabled(start)
        state.update(inactive_streams=0)
        tick()
        start.invoke()
        assert "--live" in processes[-1].command and enabled(stop) and not enabled(start)
        processes[-1].returncode = 1
        processes[-1].stdout = BytesIO(b"Check failed: Return audio interrupted")
        tick()
        assert enabled(start) and not enabled(stop)
        assert any("interrupted" in w.cget("text") for w in widgets(root)
                   if isinstance(w, desktop.ttk.Label))
        print("Desktop flow passed")
    finally:
        root.destroy()


with patch.object(desktop.tk.Tk, "mainloop", exercise), \
        patch.object(desktop.tk.Tk, "after", lambda self, ms, action: ticks.append(action)), \
        patch.object(desktop, "status", return_value=state), \
        patch.object(desktop.sp, "Popen", side_effect=spawn):
    desktop.main()
