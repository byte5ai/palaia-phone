"""One operator-controlled audio session per container, independent of any view."""
import asyncio
import math
import queue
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


class Controller:
    """Only the event loop changes state. Audio workers post sanitized events."""

    def __init__(self):
        self.browser = None
        self.scene = "first"
        self.revision = 0
        self.state = {"paths_ready": False}
        self.events = queue.SimpleQueue()
        self.polling = self.running = False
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
        if self.browser is None:
            if self.scene in ("login", "browser_failed"):
                return ["firefox", "check", "chromium"]
            return ["check"]
        if self.scene == "drop":
            return ["retry"]
        return ["call"] if browser_page(self.state) == "ready" else []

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
            cmd = (["firefox-esr", "--no-remote", "--profile", "/tmp/phone-firefox"]
                   if key == "firefox" else
                   ["chromium", "--no-first-run", "--user-data-dir=/tmp/phone-chromium"])
            try:
                self.browser = sp.Popen([*cmd, "https://chatgpt.com/"], env=audio.endpoint(True),
                                        stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL)
            except OSError:
                self.change("browser_failed")
            else:
                self.state = {"paths_ready": False}
                self.change("voice")
                self.next_poll = 0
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

    def handle(self, event):
        if "state" in event:
            if "source" in event:
                self.polling = False
                if event["source"] is not self.browser or self.running:
                    return
            self.state = event["state"]
            if not self.running:
                page = browser_page(self.state)
                # Retain the last result until the route changes or the operator retries.
                if page != "ready" or self.scene in ("devices", "voice", "extra", "mute"):
                    if self.scene != page:
                        self.reset_meter()
                    self.change(page)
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
        if self.browser is None:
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
                self.browser.terminate()

    def view(self):
        elapsed = time.monotonic() - self.started if self.started is not None else 0
        duration = local_sip.TEST_FRAMES * local_sip.FRAME_SECONDS
        return dict(v=1, revision=self.revision, scene=self.scene, actions=self.actions(),
                    browser=self.browser is not None, levels=self.levels, packets=self.packets,
                    active=self.active, remainingMs=max(0, math.ceil((duration - elapsed) * 1000)),
                    routes=self.routes())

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
                return "active" if self.state.get(device) == 1 else "waiting"
            return [label("browser_microphone"), label("browser_playback")]
        if self.started is not None:
            result = {"drop": "drop", "loss": "loss", "brief": "brief",
                      "silent": "silent", "done": "received"}
            signal = self.active >= local_sip.MIN_ACTIVE_FRAMES
            return ["sent" if self.sent else "waiting",
                    result.get(self.scene, "signal" if signal else "waiting")]
        return ["waiting", "waiting"]
