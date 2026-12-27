"""Operator-only checks. The offline recorder never runs alongside a browser."""
import fcntl
import sys
import traceback
from pathlib import Path

from phone import audio, local_sip


def idle():
    state = audio.status()
    return state.pop("paths_ready") and not any(state.values())


def check(*, live=False, diagnostics=False, report=None, cancel=None):
    """Run the same checks from the dashboard and CLI, with optional progress events."""
    with (audio.RUNTIME / "test.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if live:
            if problem := local_sip.voice_problem(audio.status()):
                raise local_sip.ProbeError("voice", problem)
            return local_sip.check(live=True, report=report, cancel=cancel)
        for name in Path("/proc").glob("[0-9]*/comm"):
            try:
                if name.read_text().strip() in {"chromium", "chrome", "firefox", "firefox-esr"}:
                    raise RuntimeError("close the browser first")
            except FileNotFoundError:
                continue
        if audio.status().get("muted_device"):
            raise local_sip.ProbeError("mute", "Unmute the audio devices and retry the checks.")
        if not idle():
            raise RuntimeError("expected an idle graph, got " + str(audio.status()))
        offline = audio.offline(report=report)
        audio.wait_for(idle)
        if report:
            report(stage="sip")
        result = local_sip.check(diagnostics=diagnostics)
        audio.wait_for(idle)
        return f"Offline: {offline}\nSIP: {result}"


if __name__ == "__main__":
    try:
        print(check(live="--live" in sys.argv, diagnostics="--ci" in sys.argv))
    except Exception as error:
        if "--ci" in sys.argv:
            traceback.print_exc()
        print(f"Check failed ({type(error).__name__}): {error}" if isinstance(error, RuntimeError)
              else f"Check failed ({type(error).__name__})")
        sys.exit(1)
