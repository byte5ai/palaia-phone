"""Non-blocking control of one browser and one operator-initiated test."""
import math
import queue
import subprocess as sp
import threading
import time
import tkinter as tk

from phone import audio, check, local_sip
from phone.panel import Button, Panel
from phone.presentation import browser_page, routes


class Desktop:
    def __init__(self, window):
        self.window = window
        window.title("Telefon · Beta")
        window.geometry(f"{window.winfo_screenwidth()}x{window.winfo_screenheight()}+0+0")
        window.attributes("-fullscreen", True)
        window.protocol("WM_DELETE_WINDOW", self.show_phone)
        self.panel = Panel(window, self.action)
        # Keep a way back inside the remote desktop, including on touch devices.
        self.overlay = tk.Toplevel(window)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)
        self.overlay.geometry("184x44+12-12")
        self.return_button = Button(self.overlay, lambda _: self.show_phone())
        self.in_chat = False
        self.browser = None
        self.passed = False
        self.scene = "first"
        self.state = {"paths_ready": False}
        self.events = queue.SimpleQueue()
        self.polling = self.running = False
        self.next_poll = 0
        self.reset_meter()
        window.update_idletasks()
        self.stop = threading.Event()

    def reset_meter(self):
        self.levels = [[0] * local_sip.METER_POINTS for _ in range(2)]
        self.started = None
        self.sent = False
        self.active = self.packets = 0

    def show_phone(self):
        self.in_chat = False
        self.overlay.withdraw()
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def show_chat(self):
        if self.browser is None:
            return
        self.in_chat = True
        self.window.withdraw()
        self.overlay.deiconify()
        self.overlay.lift()

    def report(self, **fields):
        self.events.put(fields)

    def run_check(self, live):
        try:
            result = check.check(live=live, report=self.report, cancel=self.stop)
            outcome = "stopped" if result == "Stopped" else "done" if live else "login"
        except local_sip.ProbeError as exc:
            outcome = exc.reason if live else ("muted_device" if exc.reason == "mute" else "failed")
            if outcome == "voice":
                self.report(state=audio.status())
        except Exception:
            # Browser, device and subprocess details stay out of the screen and logs.
            outcome = "connection" if live else "failed"
        self.report(outcome=outcome)

    def start(self, live):
        self.stop.clear()
        self.reset_meter()
        self.running = True
        if not live:
            self.passed = False
        self.scene = "starting" if live else "checking"
        threading.Thread(target=self.run_check, args=(live,), daemon=True).start()

    def action(self, key):
        if key == "details":
            self.panel.expanded = not self.panel.expanded
        elif key == "theme":
            self.panel.dark = not self.panel.dark
        elif key == "chat":
            self.show_chat()
        elif key == "stop" and self.running:
            self.stop.set()
            self.scene = "stopping"
        elif not self.running:
            if key == "check" and self.browser is None:
                self.start(False)
            elif key in ("firefox", "chromium") and self.passed and self.browser is None:
                cmd = (["firefox-esr", "--no-remote", "--profile", "/tmp/phone-firefox"]
                       if key == "firefox" else
                       ["chromium", "--no-first-run", "--user-data-dir=/tmp/phone-chromium"])
                try:
                    self.browser = sp.Popen([*cmd, "https://chatgpt.com/"], env=audio.endpoint(True),
                                            stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
                except OSError:
                    self.scene = "browser_failed"
                else:
                    self.scene = "voice"
                    self.state = {"paths_ready": False}
                    self.show_chat()
            elif key in ("call", "retry") and self.passed and self.browser is not None:
                if self.browser.poll() is None:
                    # The locked check revalidates the graph before starting SIP.
                    if key == "call" and browser_page(self.state) == "ready":
                        self.start(True)
                    elif key == "retry":
                        self.scene = "voice"
                        self.next_poll = 0
        self.render()

    def handle(self, event):
        if "state" in event:
            self.polling = False
            if self.browser is None:
                return
            self.state = event["state"]
            if not self.running:
                page = browser_page(self.state)
                # Retain the last result until the route changes or the operator retries.
                if page != "ready" or self.scene in ("devices", "voice", "extra", "mute"):
                    if self.scene != page:
                        self.reset_meter()
                    self.scene = page
        elif "outcome" in event:
            self.running = False
            outcome = event["outcome"]
            if self.scene == "stopping" or outcome == "stopped":
                self.reset_meter()
                self.scene = "stopped"
            elif outcome == "failed" and self.scene == "sip":
                self.scene = "sip_failed"
            elif outcome == "voice":
                self.scene = browser_page(self.state)
                if self.scene == "ready":
                    self.scene = "connection"
            else:
                self.scene = outcome
            if outcome == "login":
                self.passed = True
            if self.in_chat:
                self.show_phone()
        elif "stage" in event:
            if self.scene != "stopping":
                self.scene = event["stage"]
                self.started = event.get("started")
        elif "peak" in event:
            self.sent |= bool(event["sent"])
            self.packets, self.active = event["packets"], event["active"]
            self.levels[0][event["point"]] = event["sent"] / 127
            self.levels[1][event["point"]] = event["peak"] / 127

    def snapshot(self):
        self.report(state=audio.status())

    def tick(self):
        while not self.events.empty():
            self.handle(self.events.get_nowait())
        if self.browser is not None:
            if self.browser.poll() is not None:
                if self.running:
                    self.stop.set()
                else:
                    self.scene = "browser_failed" if self.browser.returncode else "login"
                    self.browser = None
                    self.reset_meter()
                    self.show_phone()
            elif not self.polling and not self.running and time.monotonic() >= self.next_poll:
                self.next_poll = time.monotonic() + 0.5
                self.polling = True
                threading.Thread(target=self.snapshot, daemon=True).start()
        self.render()
        self.window.after(100, self.tick)

    def render(self):
        scene = self.scene
        elapsed = time.monotonic() - self.started if self.started is not None else 0
        remaining = max(0, local_sip.TEST_FRAMES*local_sip.FRAME_SECONDS - elapsed)
        if self.in_chat:
            label = "Telefon"
            if scene == "ready":
                label += " · Bereit"
            elif scene == "live":
                label += f" · 0:{math.ceil(remaining):02d}"
            if getattr(self.return_button, "label", None) != label:
                self.return_button.show(self.panel.p, 0, 0, 184, label, "return", primary=True)
            return
        current = routes(scene, self.state, self.sent, self.active >= local_sip.MIN_ACTIVE_FRAMES)
        if scene in ("out", "in"):
            current = ("Testton", "Wartet") if scene == "in" else ("Wartet", "Testton")
            scene = "checking"
        stats = [
            ("Audio", "48 kHz · Mono"),
            ("Telefonie", "Lokaler SIP-Test · G.711"),
            ("Testdauer", "10 Sekunden"),
            ("Mindestempfang", f"{local_sip.MIN_PACKETS} von {local_sip.TEST_FRAMES} Paketen"),
            ("Abbruch", "1 Sekunde ohne Rückkanal"),
        ]
        if self.started is not None:
            stats.append(("Empfangen", f"{self.packets} Pakete · {self.active} mit Signal"))
        self.panel.render(scene, current, self.levels, remaining, stats)


def main():
    root = tk.Tk()
    app = Desktop(root)
    app.tick()
    root.mainloop()


if __name__ == "__main__":
    main()
