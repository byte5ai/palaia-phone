"""Test the live meter against real SIP with synthetic audio in place of Voice."""
import subprocess as sp
from unittest.mock import patch

from phone import audio, local_sip


def fixture_state():
    state = audio.status()
    # The only non-SIP stream in this isolated test must be the test generator.
    if state.get("unexpected_streams") != 1:
        raise RuntimeError(f"unexpected audio graph: {state}")
    state.update(browser_playback=1, browser_microphone=1, ambiguous=False)
    return state


with sp.Popen(audio.pacat(False, audio.OUT), stdin=sp.PIPE) as generator:
    import threading
    def send():
        try:
            generator.communicate(audio.tone(600, 16), timeout=24)
        except sp.TimeoutExpired:
            generator.kill()

    worker = threading.Thread(target=send)
    worker.start()
    try:
        audio.wait_for(lambda: audio.status().get("unexpected_streams") == 1)
        with patch.object(local_sip, "status", side_effect=fixture_state):
            result = local_sip.check(live=True)
        print(result)
        if "Signal in 0 " in result or "Local call ended" not in result:
            raise RuntimeError("no synthetic signal in RTP")
    finally:
        generator.terminate()
        worker.join()
