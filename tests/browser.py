"""Check an actual window under the supervisor constraints, without login."""
import json
import subprocess as sp
import sys
import tempfile
from pathlib import Path
import time

from phone import audio, local_sip
from phone.audio import endpoint

# What ChatGPT's voice chat does, without a login: record the microphone, send
# it over WebRTC, play what comes back and a signal tone beside it.
VOICE_PAGE = """<!doctype html><title>voice</title><script type="module">
const mic = await navigator.mediaDevices.getUserMedia({audio: true});
const here = new RTCPeerConnection(), there = new RTCPeerConnection();
here.onicecandidate = e => there.addIceCandidate(e.candidate);
there.onicecandidate = e => here.addIceCandidate(e.candidate);
there.ontrack = e => { const voice = new Audio(); voice.srcObject = e.streams[0]; voice.play();
  window.voice = voice; };
mic.getTracks().forEach(track => here.addTrack(track, mic));
await here.setLocalDescription(await here.createOffer());
await there.setRemoteDescription(here.localDescription);
await there.setLocalDescription(await there.createAnswer());
await here.setRemoteDescription(there.localDescription);
const context = new AudioContext(), tone = context.createOscillator();
tone.connect(context.destination); tone.start(); window.tone = tone;
</script>"""


def voice_chat(reached):
    """Open one tab with a voice chat and wait until its audio state is the expected one."""
    with tempfile.TemporaryDirectory() as folder:
        Path(folder, "page").mkdir()
        Path(folder, "page", "index.html").write_text(VOICE_PAGE)
        profile = Path(folder, "profile")
        profile.mkdir()
        profile.joinpath("user.js").write_text(
            'user_pref("media.navigator.permission.disabled", true);'
            'user_pref("media.autoplay.default", 0);')
        # getUserMedia needs a secure context, which localhost is.
        with sp.Popen([sys.executable, "-m", "http.server", "9099", "--bind", "127.0.0.1",
                       "--directory", folder + "/page"], stdout=sp.DEVNULL, stderr=sp.DEVNULL) as web, \
                sp.Popen(["firefox-esr", "--no-remote", "--profile", str(profile),
                          "http://localhost:9099/"], env=endpoint(True),
                         stdout=sp.DEVNULL, stderr=sp.DEVNULL) as process:
            try:
                audio.wait_for(lambda: reached(audio.status()), seconds=40)
                time.sleep(2)
                state = audio.status()
                return reached(state), state
            except RuntimeError:
                return False, audio.status()
            finally:
                for child in (process, web):
                    child.terminate()
                    try:
                        child.wait(5)
                    except sp.TimeoutExpired:
                        child.kill()


def window(browser, module=None):
    with tempfile.TemporaryDirectory() as profile:
        args = (["--user-data-dir=" + profile, "--no-first-run"] if browser == "chromium"
                else ["--no-remote", "--profile", profile])
        url = "about:blank"
        if module:
            page = Path(profile, "test.html")
            page.write_text('<!doctype html><meta charset="UTF-8"><body><script type="module">' +
                            module + '</script>')
            url = page.as_uri()
        with sp.Popen([browser, *args, url], env=endpoint(True),
                      stdout=sp.DEVNULL, stderr=sp.DEVNULL) as process:
            try:
                for _ in range(60):
                    if process.poll() is not None:
                        return False
                    tree = sp.check_output(["xwininfo", "-root", "-tree"], text=True)
                    if module:
                        if "Phone UI passed" in tree:
                            return True
                        if "Phone UI failed" in tree:
                            return False
                    elif browser.split("-")[0] in tree.lower():
                        time.sleep(1)
                        return process.poll() is None
                    time.sleep(0.25)
                return False
            finally:
                process.terminate()
                try:
                    process.wait(5)
                except sp.TimeoutExpired:
                    process.kill()


if __name__ == "__main__":
    # Fails if the image user cannot reach the policy, which Firefox would not report.
    json.loads(Path("/etc/firefox/policies/policies.json").read_text())
    results = {name: window(name) for name in ("chromium", "firefox-esr")}
    print("Visible browser windows:", results)
    if not any(results.values()):
        raise SystemExit("No browser window under supervisor restrictions")
    ready, state = voice_chat(local_sip.voice_ready)
    print("Voice chat in one tab:", state)
    if not ready:
        raise SystemExit("A voice chat in one Firefox tab is not ready for the test")
    # The same tab records its own playback when that is the default device.
    audio.pactl("set-default-source", audio.OUT + ".monitor")
    try:
        named, state = voice_chat(lambda state: state.get("wrong_device"))
    finally:
        audio.pactl("set-default-source", audio.MIC)
    print("Voice chat on the wrong device:", state)
    if not named:
        raise SystemExit("One tab on the wrong device was not recognized as such")
    script = sys.stdin.read()
    if not script or not window("firefox-esr", script):
        raise SystemExit("Native Phone controls failed the offline Firefox flow")
    print("Native Phone controls passed in Firefox")
