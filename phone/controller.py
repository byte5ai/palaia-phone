"""One operator-controlled audio session per container, independent of any view."""
import asyncio
import math
import os
import queue
import signal
import subprocess as sp
import threading
import time

from phone import audio, check, local_sip


def browser_page(state):
    if not state["paths_ready"]:
        return "devices"
    if state["ambiguous"]:
        return "extra"
    if state["inactive_streams"] or state["muted_device"]:
        return "mute"
    return "ready" if local_sip.voice_ready(state) else "voice"


COMMANDS = {
    "firefox": ["firefox-esr", "--no-remote", "--profile", "/tmp/phone-firefox"],
    "chromium": ["chromium", "--no-first-run", "--user-data-dir=/tmp/phone-chromium"],
}
QUIT_SECONDS = 8


def end_browser(process, seconds=QUIT_SECONDS):
    """Let a browser quit and save its profile, then end whatever it left."""
    process.terminate()
    try:
        process.wait(seconds)
    except sp.TimeoutExpired:
        pass
    # The browser leads its own process group. Init reaps its orphans.
    for _ in range(40):
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            return
        process.poll()
        time.sleep(0.05)


class Controller:
    """Only the event loop changes state. Audio workers post sanitized events."""

    def __init__(self):
        self.browser = None
        self.scene = "first"
        self.revision = 0
        self.state = {"paths_ready": False}
        self.events = queue.SimpleQueue()
        self.polling = self.running = self.restarting = False
        self.next_poll = 0
        self.stop = threading.Event()
        self.reset_meter()

    def reset_meter(self):
        self.levels = [[0] * local_sip.METER_POINTS for _ in range(2)]
        self.started = None
        self.sent = False
        self.active = self.packets = 0

    def change(self, scene):
        if self.scene != scene:
            self.scene = scene
            self.revision += 1

    def actions(self):
        if self.running:
            return ["stop"] if self.scene in ("starting", "live") else []
        if self.restarting:
            return []
        if self.browser is None:
            if self.scene in ("login", "browser_failed"):
                return ["firefox", "check", "chromium"]
            return ["check"]
        if self.scene == "drop":
            return ["retry", "firefox"]
        return ["call", "firefox"] if browser_page(self.state) == "ready" else ["firefox"]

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
            # Browser, device and subprocess details stay out of responses and logs.
            outcome = "connection" if live else "failed"
        self.report(outcome=outcome)

    def action(self, key, revision):
        if type(revision) is not int or revision != self.revision or key not in self.actions():
            return False
        if key == "stop":
            self.stop.set()
            self.change("stopping")
        elif key in ("firefox", "chromium"):
            if self.browser is None:
                self.open_browser(key)
            else:
                # The profile stays, and with it the sign-in.
                self.restarting = True
                self.reset_meter()
                self.state = {"paths_ready": False}
                self.scene = "voice"
                self.revision += 1  # Answers the command even without a new scene.
                threading.Thread(target=self.close_browser, args=(self.browser, key),
                                 daemon=True).start()
        elif key == "retry":
            self.reset_meter()
            self.change("voice")
            self.state = {"paths_ready": False}
            self.next_poll = 0
        else:
            live = key == "call"
            if live and self.browser.poll() is not None:
                return False
            self.stop.clear()
            self.reset_meter()
            self.running = True
            self.change("starting" if live else "checking")
            threading.Thread(target=self.run_check, args=(live,), daemon=True).start()
        return True

    def open_browser(self, key):
        try:
            self.browser = sp.Popen([*COMMANDS[key], "https://chatgpt.com/"],
                                    env=audio.endpoint(True), start_new_session=True,
                                    stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
        except OSError:
            self.browser = None
            self.change("browser_failed")
        else:
            self.state = {"paths_ready": False}
            self.change("voice")
            self.next_poll = 0

    def close_browser(self, browser, then):
        try:
            end_browser(browser)
        finally:
            self.report(closed=browser, then=then)

    def handle(self, event):
        if "state" in event:
            if "source" in event:
                self.polling = False
                if event["source"] is not self.browser or self.running or self.restarting:
                    return
            self.state = event["state"]
            if not self.running:
                page = browser_page(self.state)
                # Retain the last result until the route changes or the operator retries.
                if page != "ready" or self.scene in ("devices", "voice", "extra", "mute"):
                    if self.scene != page:
                        self.reset_meter()
                    self.change(page)
        elif "closed" in event:
            self.restarting = False
            self.open_browser(event["then"])
        elif "outcome" in event:
            self.running = False
            outcome = event["outcome"]
            if self.stop.is_set() or outcome == "stopped":
                self.reset_meter()
                self.change("stopped")
            elif outcome == "failed" and self.scene == "sip":
                self.change("sip_failed")
            elif outcome == "voice":
                page = browser_page(self.state)
                self.change("connection" if page == "ready" else page)
            else:
                self.change(outcome)
        elif "stage" in event:
            if not self.stop.is_set():
                self.change(event["stage"])
                self.started = event.get("started")
        elif "peak" in event:
            self.sent |= bool(event["sent"])
            self.packets, self.active = event["packets"], event["active"]
            self.levels[0][event["point"]] = event["sent"]
            self.levels[1][event["point"]] = event["peak"]

    def snapshot(self, browser):
        self.report(state=audio.status(), source=browser)

    def tick(self):
        while not self.events.empty():
            self.handle(self.events.get_nowait())
        if self.browser is None or self.restarting:
            return
        if self.browser.poll() is not None:
            if self.running:
                self.stop.set()
            else:
                self.change("browser_failed" if self.browser.returncode else "login")
                self.browser = None
                self.reset_meter()
        elif not self.polling and not self.running and time.monotonic() >= self.next_poll:
            self.next_poll = time.monotonic() + 0.5
            self.polling = True
            threading.Thread(target=self.snapshot, args=(self.browser,), daemon=True).start()

    async def run(self):
        try:
            while True:
                self.tick()
                await asyncio.sleep(0.1)
        finally:
            self.stop.set()
            if self.browser is not None and self.browser.poll() is None:
                end_browser(self.browser, seconds=2)

    def view(self):
        elapsed = time.monotonic() - self.started if self.started is not None else 0
        duration = local_sip.TEST_FRAMES * local_sip.FRAME_SECONDS
        return dict(v=1, revision=self.revision, scene=self.scene, actions=self.actions(),
                    browser=self.browser is not None, levels=self.levels, packets=self.packets,
                    active=self.active, remainingMs=max(0, math.ceil((duration - elapsed) * 1000)),
                    routes=self.routes(), cause=self.cause())

    def cause(self):
        """Why the scene is `extra`. Dashboards that do not know the field ignore it."""
        if self.scene != "extra":
            return None
        return "device" if self.state.get("wrong_device") else "tab"

    def routes(self):
        if self.scene in ("login", "browser_failed", "sip", "sip_failed"):
            return ["checked", "checked"]
        if self.scene in ("out", "in"):
            return ["tone", "waiting"] if self.scene == "in" else ["waiting", "tone"]
        if self.scene == "ready":
            return ["active", "active"]
        if self.scene == "stopped":
            return ["ended", "ended"]
        if self.scene in ("voice", "mute", "extra"):
            def label(device):
                if self.state.get(device + "_inactive"):
                    return "inactive"
                if self.state.get("muted_device") or self.state.get("ambiguous"):
                    return "check"
                return "active" if self.state.get(device) else "waiting"
            return [label("browser_microphone"), label("browser_playback")]
        if self.started is not None:
            result = {"drop": "drop", "loss": "loss", "brief": "brief",
                      "silent": "silent", "done": "received"}
            signal = self.active >= local_sip.MIN_ACTIVE_FRAMES
            return ["sent" if self.sent else "waiting",
                    result.get(self.scene, "signal" if signal else "waiting")]
        return ["waiting", "waiting"]
