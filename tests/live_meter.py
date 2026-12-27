"""Route real pacat streams through the browser checks and local SIP peer."""
import subprocess as sp
import threading
from unittest.mock import patch

from phone import audio, local_sip


def fixture_items(kind):
    # Only substitute the application name. PipeWire supplies both stream
    # directions, their actual routes, mute flags and pause state.
    streams = original_items(kind)
    if kind in ("sink-inputs", "source-outputs"):
        for stream in streams:
            props = stream.get("properties", {})
            if props.get("application.process.binary") == "pacat":
                props["application.process.binary"] = "firefox-esr"
    return streams


original_items = audio.items
with sp.Popen(audio.pacat(False, audio.OUT), stdin=sp.PIPE) as generator, \
        sp.Popen(audio.pacat(True, audio.MIC), stdout=sp.DEVNULL) as mic:
    def send():
        try:
            generator.communicate(audio.tone(600, 22), timeout=28)
        except sp.TimeoutExpired:
            generator.kill()

    worker = threading.Thread(target=send)
    worker.start()
    try:
        with patch.object(audio, "items", side_effect=fixture_items):
            audio.wait_for(lambda: local_sip.voice_ready(audio.status()))
            source = next(s for s in original_items("source-outputs")
                          if s["properties"].get("application.process.binary") == "pacat")
            audio.pactl("set-source-output-mute", str(source["index"]), "1")
            audio.wait_for(lambda: audio.status().get("inactive_streams") == 1)
            if local_sip.voice_ready(audio.status()):
                raise RuntimeError("muted capture was marked ready")
            audio.pactl("set-source-output-mute", str(source["index"]), "0")
            audio.wait_for(lambda: local_sip.voice_ready(audio.status()))
            result = local_sip.check(live=True)
        print(result)
        if "Signal in 0 " in result or "Local call ended" not in result:
            raise RuntimeError("no synthetic signal in RTP")
    finally:
        mic.terminate()
        generator.terminate()
        worker.join()
