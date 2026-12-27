"""Local controls for a single, visible voice session."""
import subprocess as sp
import sys
import tkinter as tk
from tkinter import ttk

from phone.audio import RUNTIME, endpoint, status
from phone.local_sip import voice_ready


def main():
    window = tk.Tk()
    window.title("Phone · Audio lab")
    window.geometry("735x390+280+180")
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=22)
    panel.pack(fill="both", expand=True)
    ttk.Label(panel, text="Phone   /   Beta", font=("Sans", 18, "bold")).pack(anchor="w")
    ttk.Label(panel, text="Open one voice chat. Close the browser before running the local checks.").pack(
        anchor="w", pady=10)
    controls = ttk.Frame(panel)
    controls.pack(anchor="w", pady=5)
    routes = ttk.Label(panel, font=("Sans", 11))
    routes.pack(anchor="w", pady=12)
    result = ttk.Label(panel, wraplength=620)
    result.pack(anchor="w")
    ttk.Label(panel, text="Local test only     •     No public calls     •     No audio saved",
              foreground="#455b70").pack(anchor="w", side="bottom")

    child = None
    testing = False
    passed = False
    live = None
    stop = RUNTIME / "stop"
    buttons = []

    def launch(action):
        nonlocal child, testing
        if child is not None:
            return
        env = endpoint(True)
        testing = action == "test"
        if testing:
            cmd = [sys.executable, "-m", "phone.check"]
            result.configure(text="Testing both directions, then two local SIP sessions…")
        else:
            cmd = ([action, "--no-first-run", "--user-data-dir=/tmp/phone-chromium"]
                   if action == "chromium" else [action, "--no-remote", "--profile", "/tmp/phone-firefox"])
            cmd.append("https://chatgpt.com/")
            result.configure(text="Use the normal sign-in and microphone prompt. Alt+Tab returns here.")
        child = sp.Popen(cmd, env=env, stdin=sp.DEVNULL, stderr=sp.DEVNULL,
                         stdout=sp.PIPE if testing else sp.DEVNULL)
        for button in buttons:
            button.configure(state="disabled")

    for label, action in [("Open Firefox ESR", "firefox-esr"), ("Try Chromium", "chromium"),
                          ("Run audio + SIP checks", "test")]:
        button = ttk.Button(controls, text=label, command=lambda a=action: launch(a))
        button.pack(side="left", padx=(0, 8))
        buttons.append(button)

    def connect():
        nonlocal live
        if live is not None:
            stop.touch()
            return
        if not passed or not voice_ready(status()):
            return
        stop.unlink(missing_ok=True)
        live = sp.Popen([sys.executable, "-m", "phone.check", "--live"],
                        stdout=sp.PIPE, stderr=sp.DEVNULL, stdin=sp.DEVNULL)
        result.configure(text="Local SIP call · sending a brief cue and measuring the return signal…")

    signal = ttk.Button(panel, text="10-second local call", command=connect, state="disabled")
    signal.pack(anchor="w", pady=6)

    def update():
        nonlocal child, live, passed
        state = status()
        text = "Audio paths unavailable"
        if state["paths_ready"]:
            text = (f"Browser playback  {state['browser_playback']}    •    "
                    f"Microphone  {state['browser_microphone']}    •    "
                    f"Other streams  {state['unexpected_streams']}")
            if state["ambiguous"] and not testing:
                text += "\nCheck audio devices and close other tabs."
        routes.configure(text=text)
        if live is not None and live.poll() is not None:
            result.configure(text=live.stdout.read().decode() or "Local test stopped")
            live = None
        enabled = passed and child is not None and not testing and voice_ready(state)
        signal.configure(text="Stop call" if live else "10-second local call",
                         state="normal" if live or enabled else "disabled")
        if child is not None and child.poll() is not None and live is None:
            if testing:
                passed = child.returncode == 0
                result.configure(text=child.stdout.read().decode() or "Local check failed")
            elif child.returncode:
                result.configure(text="Browser stopped. Verify sandbox support. No browser flags changed.")
            else:
                result.configure(text="Browser closed.")
            child = None
            for button in buttons:
                button.configure(state="normal")
        window.after(1000, update)

    window.protocol("WM_DELETE_WINDOW", window.iconify)
    update()
    window.mainloop()


if __name__ == "__main__":
    main()
