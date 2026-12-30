"""A bounded SIP/RTP fixture. The only possible peer is our own local Baresip."""
import re
import socket
import struct
import subprocess as sp
import tempfile
import threading
import time
from pathlib import Path

from phone.audio import MIC, OUT, endpoint, level, play, recording, status

LOOPBACK = "127.0.0.1"
CONFIG = """sip_listen 127.0.0.1:5068
net_interface 127.0.0.1
audio_player alsa,pulse
audio_source alsa,pulse
audio_alert alsa,pulse
audio_buffer 20-160
module_path /usr/lib/baresip/modules
module g711.so
module alsa.so
module_tmp account.so
module_app menu.so
"""
# 1 kHz G.711 mu-law, 20 ms per packet at 8 kHz.
PAYLOAD = bytes.fromhex("ff a9 9f a9 ff 29 1f 29") * 20
# "Hello, this is a test call. Can you hear me?" as 8 kHz mu-law. A voice chat
# ignores tones, so only speech gives it something to answer. Synthesized with
# Piper and its LJ Speech voice, whose recordings are in the public domain.
GREETING = Path(__file__).with_name("greeting.ulaw").read_bytes()
GREETING_START = 20  # Frames of silence first, so that the call is up.


def header(text, name):
    match = re.search(rf"^{name}: *([^\r\n]+)", text, re.I | re.M)
    if not match:
        raise RuntimeError("missing SIP " + name)
    return match[1]


def registration(sock):
    message, peer = sock.recvfrom(8192)
    request = message.decode("ascii")
    if peer[0] != LOOPBACK or not request.startswith("REGISTER "):
        raise RuntimeError("expected registration")
    fields = [f"{name}: {header(request, name)}" for name in ("Via", "From", "Call-ID", "CSeq")]
    fields += ["To: " + header(request, "To") + ";tag=registration",
               "Contact: " + header(request, "Contact") + ";expires=120", "Expires: 120"]
    sock.sendto(("\r\n".join(["SIP/2.0 200 OK", *fields, "Content-Length: 0", "", ""])).encode(), peer)
    return peer


def exchange(sock, peer, method, destination, body="", tag=""):
    seq = 2 if method == "BYE" else 1
    port = sock.getsockname()[1]
    msg = [f"{method} {destination} SIP/2.0",
           f"Via: SIP/2.0/UDP {LOOPBACK}:{port};branch=z9hG4bKphone{method}",
           "Max-Forwards: 1", f"From: <sip:test@{LOOPBACK}:{port}>;tag=test",
           f"To: <sip:phone@{LOOPBACK}>{tag}", "Call-ID: local-probe",
           f"CSeq: {seq} {method}", f"Contact: <sip:test@{LOOPBACK}:{port}>"]
    if body:
        msg.append("Content-Type: application/sdp")
    wire = "\r\n".join([*msg, f"Content-Length: {len(body)}", "", body])
    sock.sendto(wire.encode(), peer)
    if method == "ACK":
        return
    for _ in range(10):
        packet, sender = sock.recvfrom(8192)
        reply = packet.decode("ascii")
        if sender != peer or reply.startswith("SIP/2.0 1"):
            continue
        if not reply.startswith("SIP/2.0 200") or header(reply, "CSeq") != f"{seq} {method}":
            raise RuntimeError("SIP " + method + " failed")
        return reply
    raise RuntimeError("SIP response missing")


def media(sock, port):
    # Simulate the browser playing 600 Hz and the caller sending 1 kHz.
    sent = []
    def playback():
        play(OUT, 600)
        sent.append(True)

    received = bytearray()
    with recording(MIC) as output:
        worker = threading.Thread(target=playback)
        worker.start()
        sock.setblocking(False)
        start = time.monotonic()
        for seq in range(90):
            packet = struct.pack("!BBHII", 128, 0, seq, seq * 160, 1234) + PAYLOAD
            sock.sendto(packet, (LOOPBACK, port))
            time.sleep(max(0, start + (seq + 1) * 0.02 - time.monotonic()))
            for _ in range(10):
                try:
                    data, addr = sock.recvfrom(2048)
                except BlockingIOError:
                    break
                if addr[0] == LOOPBACK and len(data) >= 12 and data[1] & 127 == 0:
                    received.extend(data[12:])
        worker.join(5)
    # Decode G.711 and repeat each sample six times for the 48 kHz detector.
    pcm = bytearray()
    for byte in received:
        code = byte ^ 255
        value = ((132 + (code & 15) * 8) << ((code >> 4) & 7)) - 132
        pcm.extend(struct.pack("=h", -value if code & 128 else value) * 6)
    peaks = [level(pcm, 600), level(output, 1000)]
    if not sent or min(peaks) < 500 or level(pcm, 1000) > 250 or level(output, 600) > 250:
        raise RuntimeError(f"SIP media failed: peaks {peaks}, {len(received)} bytes")
    return peaks


class ProbeError(RuntimeError):
    """Expose a stable reason to the UI without displaying diagnostic data."""

    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def voice_problem(state):
    if not state["paths_ready"]:
        return "Audio devices unavailable. Restart the add-on."
    if state.get("wrong_device"):
        return "The browser uses another audio device. Restart it."
    if state["ambiguous"]:
        return "Close other tabs and use one voice chat."
    if state["muted_device"] or state["inactive_streams"]:
        return "Unmute the audio devices and resume Voice."
    if state["browser_microphone"] != 1 or state["browser_playback"] < 1:
        return "Start Voice in the browser and allow microphone access."
    return None


def voice_ready(state):
    return voice_problem(state) is None


# The local test phone sends 20 ms G.711 frames. Measure continuity as
# well as coverage so that a startup packet or a burst cannot pass.
FRAME_SECONDS = 0.02
TEST_FRAMES = 500
MIN_PACKETS = TEST_FRAMES * 9 // 10
MAX_GAP_SECONDS = 1.0
FRAMES_PER_POINT = 5
METER_POINTS = TEST_FRAMES // FRAMES_PER_POINT
MIN_ACTIVE_FRAMES = 5  # 100 ms of signal across the call, excluding isolated clicks.


def pcmu_peak(payload):
    # G.711 mu-law magnitude is inverted.
    return 127 - min(sample & 127 for sample in payload)


def greeting_frame(seq):
    start = (seq - GREETING_START) * len(PAYLOAD)
    return GREETING[max(start, 0):max(start + len(PAYLOAD), 0)].ljust(len(PAYLOAD), b"\xff")


def live_media(sock, port, report=None, cancel=None):
    """Say a greeting, then stay silent for the answer. Count active RTP frames without retaining speech."""
    active = 0
    received = set()
    sock.setblocking(False)
    start = time.monotonic()
    next_check = last_packet = start
    if report:
        report(stage="live", started=start)
    peak = sent = 0
    for seq in range(TEST_FRAMES):
        if cancel is not None and cancel.is_set():
            return "Stopped"
        if time.monotonic() >= next_check:
            next_check += 0.5
            state = status()
            if problem := voice_problem(state):
                raise ProbeError("voice", problem)
            if seq > 50 and not (state["sip_microphone"] == state["sip_playback"] == 1):
                raise ProbeError("drop", "SIP streams missing")
        payload = greeting_frame(seq)
        sent = max(sent, pcmu_peak(payload))
        sock.sendto(struct.pack("!BBHII", 128, 0, seq, seq * 160, 1234) + payload,
                    (LOOPBACK, port))
        time.sleep(max(0, start + (seq + 1) * FRAME_SECONDS - time.monotonic()))
        now = time.monotonic()
        if now - last_packet >= MAX_GAP_SECONDS:
            raise ProbeError("drop", "Return audio interrupted for one second. Restart the local call.")
        for _ in range(10):
            try:
                data, peer = sock.recvfrom(2048)
            except BlockingIOError:
                break
            # Only the negotiated local PCMU peer can contribute to the result.
            if (peer != (LOOPBACK, port) or len(data) != 12 + len(PAYLOAD)
                    or data[0] != 128 or data[1] & 127 != 0):
                continue
            number = data[2:4]
            if number in received:
                continue
            received.add(number)
            last_packet = now
            magnitude = pcmu_peak(data[12:])
            active += magnitude > 47
            peak = max(peak, magnitude)
        if report and (seq + 1) % FRAMES_PER_POINT == 0:
            # Only coarse peaks and counts leave the meter, never sample bytes.
            report(point=seq // FRAMES_PER_POINT, sent=sent, peak=peak,
                   packets=len(received), active=active)
            peak = sent = 0
    packets = len(received)
    if packets < MIN_PACKETS:
        raise ProbeError("loss", f"Incomplete return audio ({packets}/{TEST_FRAMES} packets). Retry the call.")
    if not active:
        raise ProbeError("silent", "No return signal. Ask the dot to speak during the test and retry.")
    if active < MIN_ACTIVE_FRAMES:
        raise ProbeError("brief", "Return signal shorter than 100 ms. Retry while the dot speaks.")
    return f"Local call ended. Signal in {active} of {packets} packets. Speech not verified."


def call(directory, sip, rtp, diagnostics, live=False, report=None, cancel=None):
    output = None if diagnostics else sp.DEVNULL
    with sp.Popen(["baresip", "-4", "-f", directory, "-t", "18"], env=endpoint(False),
                  stdin=sp.DEVNULL, stdout=output, stderr=output) as client:
        try:
            peer = registration(sip)
            sdp = (f"v=0\r\no=test 1 1 IN IP4 {LOOPBACK}\r\ns=probe\r\nc=IN IP4 {LOOPBACK}\r\n"
                   f"t=0 0\r\nm=audio {rtp.getsockname()[1]} RTP/AVP 0\r\na=rtpmap:0 PCMU/8000\r\n")
            target = f"sip:phone@{LOOPBACK}:{peer[1]}"
            reply = exchange(sip, peer, "INVITE", target, sdp)
            tag = ";tag=" + header(reply, "To").split(";tag=")[1].split(";")[0]
            exchange(sip, peer, "ACK", target, tag=tag)
            try:
                port = int(re.search(r"m=audio (\d+)", reply)[1])
                return live_media(rtp, port, report, cancel) if live else media(rtp, port)
            finally:
                exchange(sip, peer, "BYE", target, tag=tag)
        finally:
            client.terminate()
            try:
                client.wait(2)
            except sp.TimeoutExpired:
                client.kill()


def check(diagnostics=False, live=False, report=None, cancel=None):
    results = []
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "config").write_text(CONFIG)
        for _ in range(1 if live else 2):
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sip, \
                    socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as rtp:
                sip.bind((LOOPBACK, 0))
                rtp.bind((LOOPBACK, 0))
                sip.settimeout(4)
                Path(folder, "accounts").write_text(
                    f"<sip:phone@{LOOPBACK}:{sip.getsockname()[1]};transport=udp>"
                    ";regint=120;answermode=auto;audio_codecs=PCMU/8000/1\n")
                results.append(call(folder, sip, rtp, diagnostics, live, report, cancel))
    if live:
        return results[0]
    return f"Two registrations, calls and hangups. PCM peaks {results}"
