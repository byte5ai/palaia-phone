"""A private PipeWire graph, scoped to one container lifetime."""
import array
import json
import math
import os
import subprocess as sp
import sys
import time
from contextlib import contextmanager
from pathlib import Path

OUT, IN = "bob_to_phone", "phone_to_bob"
MIC = "phone_microphone"
BROWSERS = {"chromium", "chrome", "firefox", "firefox-esr"}
RATE = 48000
RUNTIME = Path("/tmp/phone-runtime")


def pactl(*args):
    # Never discover a host audio daemon or accept a remote PULSE_SERVER.
    if os.getenv("XDG_RUNTIME_DIR") != str(RUNTIME) or not (RUNTIME / "pulse/native").is_socket():
        raise RuntimeError("private audio server unavailable")
    return sp.check_output(["pactl", "--server", f"unix:{RUNTIME}/pulse/native", *args],
                           stderr=sp.DEVNULL, text=True, timeout=3).strip()


def items(kind):
    return json.loads(pactl("--format=json", "list", kind))


def wait_for(check, seconds=8):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if check():
                return
        except (RuntimeError, sp.CalledProcessError):
            pass
        time.sleep(0.1)
    raise RuntimeError("audio endpoint did not become ready")


def graph():
    sinks = {s["name"]: s for s in items("sinks")}
    sources = {s["name"]: s for s in items("sources")}
    return sinks, sources


def ready():
    sinks, sources = graph()
    return all(bus in sinks and bus + ".monitor" in sources for bus in (OUT, IN)) and MIC in sources


@contextmanager
def bridge():
    """Only unload modules created by this invocation, in reverse order."""
    wait_for(lambda: "PipeWire" in pactl("info"))
    sinks, sources = graph()
    if OUT in sinks or IN in sinks or MIC in sources:
        raise RuntimeError("audio name already in use")
    owned = []
    try:
        for bus in (OUT, IN):
            owned.append(pactl("load-module", "module-null-sink", f"sink_name={bus}",
                               "rate=48000", "channels=1", "channel_map=mono"))
        wait_for(lambda: IN + ".monitor" in graph()[1])
        owned.append(pactl("load-module", "module-remap-source", f"source_name={MIC}",
                           f"master={IN}.monitor", "channels=1", "channel_map=mono"))
        wait_for(ready)
        # Firefox records from the server's default device, whatever PULSE_SOURCE
        # says. Without this it is the monitor of its own playback.
        pactl("set-default-sink", OUT)
        pactl("set-default-source", MIC)
        wait_for(lambda: (pactl("get-default-sink"), pactl("get-default-source")) == (OUT, MIC))
        yield
    finally:
        for module in reversed(owned):
            try:
                pactl("unload-module", module)
            except (OSError, RuntimeError, sp.SubprocessError):
                print("Audio cleanup failed. Stop the private session.", file=sys.stderr)


def snapshot():
    sinks, sources = graph()
    if not all(b in sinks and b + ".monitor" in sources for b in (OUT, IN)) or MIC not in sources:
        return {"paths_ready": False}
    counts = dict(browser_playback=0, browser_microphone=0, sip_playback=0, sip_microphone=0)
    devices = [sinks[OUT], sinks[IN], sources[MIC],
               sources[IN + ".monitor"], sources[OUT + ".monitor"]]
    muted = any(device.get("mute") is not False for device in devices)
    unexpected = inactive = idle_playback = 0
    misrouted = {"sink": 0, "source": 0}
    browsers = set()
    paused = {}
    for kind, field, browser, sip in (
        ("sink-inputs", "sink", sinks[OUT], sinks[IN]),
        ("source-outputs", "source", sources[MIC], sources[OUT + ".monitor"]),
    ):
        for stream in items(kind):
            props = stream.get("properties", {})
            binary = props.get("application.process.binary", "")
            device = stream[field]
            suffix = "_playback" if field == "sink" else "_microphone"
            if binary in BROWSERS and device == browser["index"]:
                browsers.add(binary)
                counts["browser" + suffix] += 1
            elif binary == "baresip" and device == sip["index"]:
                counts["sip" + suffix] += 1
            elif field == "source" and device == sources[IN + ".monitor"]["index"] and not binary:
                # The remap module's own capture stream.
                continue
            else:
                unexpected += 1
                if binary in BROWSERS:
                    browsers.add(binary)
                    misrouted[field] += 1
                continue
            # Keep inactive streams in the counts so duplicates still block the test.
            if stream.get("mute") is not False or stream.get("corked") is not False:
                inactive += 1
                idle_playback += field == "sink" and device == browser["index"]
                if device == browser["index"]:
                    paused["browser" + suffix + "_inactive"] = True
    # One page may play through several streams, such as the voice and a signal
    # tone. A paused one does not matter while another one plays.
    if counts["browser_playback"] > idle_playback:
        counts["browser_playback"] -= idle_playback
        inactive -= idle_playback
        paused.pop("browser_playback_inactive", None)
    # One page on a device other than the phone's. A second recording means a
    # second page, whatever its device.
    wrong_device = (0 < unexpected == sum(misrouted.values()) and len(browsers) == 1
                    and counts["browser_microphone"] + misrouted["source"] <= 1)
    single = [count for name, count in counts.items() if name != "browser_playback"]
    return {"paths_ready": True, **counts, **paused, "unexpected_streams": unexpected,
            "wrong_device": wrong_device,
            "muted_device": muted, "inactive_streams": inactive,
            "ambiguous": bool(unexpected or len(browsers) > 1 or max(single) > 1)}


def status():
    try:
        return snapshot()
    except (OSError, RuntimeError, sp.SubprocessError, ValueError, KeyError, TypeError):
        return {"paths_ready": False}


def endpoint(browser):
    return dict(os.environ, PULSE_SINK=OUT if browser else IN,
                PULSE_SOURCE=MIC if browser else OUT + ".monitor")


def tone(hz, seconds):
    return array.array("h", (int(7000 * math.sin(2 * math.pi * hz * i / RATE))
                             for i in range(round(RATE * seconds)))).tobytes()


def level(data, hz):
    """Strongest 50 ms window at the reference frequency, as peak PCM units."""
    samples = array.array("h", data[:len(data) // 2 * 2])
    n = RATE // 20
    weights = [complex(math.cos(2 * math.pi * hz * i / RATE),
                       math.sin(2 * math.pi * hz * i / RATE)) for i in range(n)]
    return round(max((abs(sum(a * b for a, b in zip(samples[j:j+n], weights))) * 2 / n
                      for j in range(0, len(samples) - n + 1, n)), default=0))


def pacat(capture, device):
    return ["pacat", "--record" if capture else "--playback", "--raw",
            "--device=" + device, "--format=s16ne", "--channels=1", "--rate=48000",
            "--latency-msec=40"]


@contextmanager
def recording(device):
    # Drain continuously. The test only runs with the browser closed.
    import threading
    data = bytearray()
    with sp.Popen(pacat(True, device), stdout=sp.PIPE, stderr=sp.DEVNULL) as reader:
        def drain():
            while chunk := reader.stdout.read1(8192):
                data.extend(chunk)
        worker = threading.Thread(target=drain)
        worker.start()
        try:
            yield data
        finally:
            reader.terminate()
            try:
                reader.wait(2)
            except sp.TimeoutExpired:
                reader.kill()
            worker.join(2)


def play(device, hz):
    sp.run(pacat(False, device), input=tone(hz, 0.6), check=True, timeout=4, stderr=sp.DEVNULL)


def offline(report=None):
    with recording(OUT + ".monitor") as to_phone, recording(MIC) as to_browser:
        time.sleep(0.5)
        if report:
            report(stage="out")
        play(OUT, 600)
        if report:
            report(stage="in")
        play(IN, 1000)
        time.sleep(0.3)
    peaks = [level(to_phone, 600), level(to_browser, 1000)]
    leaks = [level(to_phone, 1000), level(to_browser, 600)]
    if min(peaks) < 1000 or max(leaks) > 250:
        raise RuntimeError(f"audio isolation failed: peaks {peaks}, leakage {leaks}")
    return f"PCM peaks {peaks}, leakage {leaks}"


if __name__ == "__main__":
    print(json.dumps(status()))
