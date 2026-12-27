"""Local controls for a single, visible voice session."""
import subprocess as sp
import sys
import tkinter as tk
from tkinter import ttk

from phone.audio import RUNTIME, endpoint, status
from phone.local_sip import voice_problem


def main():
    window = tk.Tk()
    window.title("Phone · Audio lab")
    window.geometry("735x390+280+180")
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Phone   /   Beta", font=("Sans", 18, "bold")).pack(anchor="w")
    guide = ttk.Label(panel, wraplength=670)
    guide.pack(anchor="w", pady=10)
    controls = ttk.Frame(panel)
    controls.pack(anchor="w", pady=5)
    routes = ttk.Label(panel, font=("Sans", 11))
    routes.pack(anchor="w", pady=12)
    result = ttk.Label(panel, wraplength=620)
    result.pack(anchor="w")
    ttk.Label(panel, text="Local test only     •     No public calls     •     No audio saved",
              foreground="#455b70").pack(anchor="w", side="bottom")

    child = None
    testing = passed = False
    live = None
    stop = RUNTIME / "stop"

    def launch(action):
        nonlocal child, testing, passed
        if child is not None or (action != "test" and not passed):
            return
        testing = action == "test"
        if testing:
            passed = False
            cmd = [sys.executable, "-m", "phone.check"]
        else:
            cmd = ([action, "--no-first-run", "--user-data-dir=/tmp/phone-chromium"]
                   if action == "chromium" else [action, "--no-remote", "--profile", "/tmp/phone-firefox"])
            cmd.append("https://chatgpt.com/")
        result.configure(text="")
        child = sp.Popen(cmd, env=endpoint(True), stdin=sp.DEVNULL, stderr=sp.DEVNULL,
                         stdout=sp.PIPE if testing else sp.DEVNULL)
        refresh()

    def connect():
        nonlocal live
        if live is not None or child is None or testing or not passed or child.poll() is not None:
            return
        if problem := voice_problem(status()):
            guide.configure(text=problem)
            start.configure(state="disabled")
            return
        stop.unlink(missing_ok=True)
        live = sp.Popen([sys.executable, "-m", "phone.check", "--live"],
                        stdout=sp.PIPE, stderr=sp.DEVNULL, stdin=sp.DEVNULL)
        result.configure(text="")
        refresh()

    def hang_up():
        if live is not None:
            stop.touch()
            end.configure(state="disabled")

    checks = ttk.Button(controls, text="Run audio + SIP checks", command=lambda: launch("test"))
    firefox = ttk.Button(controls, text="Open Firefox ESR", command=lambda: launch("firefox-esr"))
    chromium = ttk.Button(controls, text="Try Chromium", command=lambda: launch("chromium"))
    back = ttk.Button(controls, text="Back to browser", command=window.lower)
    for button in (checks, firefox, chromium, back):
        button.pack(side="left", padx=(0, 8))
    calls = ttk.Frame(panel)
    calls.pack(anchor="w", pady=6)
    start = ttk.Button(calls, text="10-second local call", command=connect)
    end = ttk.Button(calls, text="Stop call", command=hang_up)
    start.pack(side="left", padx=(0, 8))
    end.pack(side="left")

    def refresh():
        nonlocal child, live, passed
        if live is not None and live.poll() is not None:
            result.configure(text=live.stdout.read().decode().strip() or "Local test stopped")
            live = None
        if child is not None and child.poll() is not None and live is None:
            if testing:
                passed = child.returncode == 0
                output = child.stdout.read().decode().strip()
                result.configure(text="Both audio paths and two local SIP calls passed." if passed
                                 else output or "Local check failed")
            elif child.returncode:
                result.configure(text="Browser stopped. Verify sandbox support. No browser flags changed.")
            else:
                result.configure(text="Browser closed.")
            child = None

        state = status()
        text = "Audio paths unavailable"
        if state["paths_ready"]:
            text = (f"Browser playback  {state['browser_playback']}    •    "
                    f"Microphone  {state['browser_microphone']}    •    "
                    f"Other streams  {state['unexpected_streams']}")
        routes.configure(text=text)
        browser = child is not None and not testing
        problem = voice_problem(state)
        if live is not None:
            hint = "Stopping the local call…" if stop.exists() else "Local call in progress. Ask the dot to speak."
        elif browser:
            hint = problem or "Both browser streams are active. Start the 10-second local call."
        elif child is not None:
            hint = "Checking both audio paths, then two local SIP calls. Wait for the result…"
        elif not passed:
            hint = "First run the audio and SIP checks. This unlocks the browser for the Voice test."
        else:
            hint = "Open Firefox, sign in and start Voice with your dot. Alt+Tab returns here."
        guide.configure(text=hint)
        for control, enabled in (
            (checks, child is None), (firefox, child is None and passed),
            (chromium, child is None and passed), (back, browser),
            (start, browser and passed and live is None and not problem),
            (end, live is not None and not stop.exists()),
        ):
            control.configure(state="normal" if enabled else "disabled")

    def update():
        refresh()
        window.after(1000, update)

    window.protocol("WM_DELETE_WINDOW", window.iconify)
    update()
    window.mainloop()


if __name__ == "__main__":
    main()
