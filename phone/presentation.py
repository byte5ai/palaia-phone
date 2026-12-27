"""German copy and actions for the operator's screen, independent of Tk."""
from dataclasses import dataclass

from phone.local_sip import voice_ready


@dataclass(frozen=True)
class Page:
    step: int
    title: str
    text: str
    primary: tuple[str, str] = ("", "")
    secondary: tuple[str, str] = ("", "")
    error: bool = False


CHAT = ("Zum Chat", "chat")
RETRY = ("Erneut starten", "call")
STOP = ("Anruf stoppen", "stop")
CHECK = ("Audiotest starten", "check")
OPEN = ("ChatGPT öffnen", "firefox")
PAGES = {
    "first": Page(0, "Zuerst die Audiowege prüfen",
                  "Wir senden zwei Testtöne und prüfen die lokale Telefonverbindung. "
                  "Dafür brauchst du keine Anmeldung.", CHECK),
    "checking": Page(0, "Audiotest läuft",
                     "Wir prüfen beide Richtungen und bauen zwei lokale Verbindungen auf."),
    "sip": Page(0, "Audiowege geprüft",
                "Die Testtöne kamen getrennt an. Wir prüfen jetzt zwei lokale Telefonverbindungen."),
    "muted_device": Page(0, "Audiogerät stummgeschaltet",
                         "Hebe die Stummschaltung auf. Falls das Gerät stumm bleibt, "
                         "starte das Add-on neu und wiederhole den Audiotest.", CHECK, error=True),
    "failed": Page(0, "Audiotest fehlgeschlagen",
                   "Schließe alle Browserfenster und prüfe, ob die Audiogeräte aktiv sind. "
                   "Versuche den Test dann erneut.", CHECK, error=True),
    "sip_failed": Page(0, "Telefonverbindung fehlgeschlagen",
                       "Die Audiowege funktionieren. Wiederhole die Prüfung der lokalen Verbindung.",
                       CHECK, error=True),
    "login": Page(1, "Beide Audiowege funktionieren",
                  "Öffne ChatGPT im eingebauten Browser. Melde dich dort selbst an und wähle "
                  "deinen bestehenden Dot.", OPEN, ("Erneut prüfen", "check")),
    "browser_failed": Page(1, "Der Browser wurde beendet",
                           "Öffne ChatGPT erneut mit Firefox. Falls das fehlschlägt, starte "
                           "das Add-on neu.", OPEN, ("Erneut prüfen", "check"), True),
    "voice": Page(2, "Starte Voice mit deinem Dot",
                  "Erlaube den Mikrofonzugriff für ChatGPT. Mit der Schaltfläche „Telefon“ "
                  "kommst du aus dem Browser hierher zurück.", CHAT),
    "mute": Page(2, "Audio stumm oder pausiert",
                 "Prüfe Mikrofon und Wiedergabe in ChatGPT und setze Voice fort. "
                 "Wir prüfen die Verbindung automatisch.", CHAT, error=True),
    "extra": Page(2, "Weitere Audiostreams erkannt",
                  "Schließe andere Tabs und lass nur einen Sprachchat geöffnet.", CHAT, error=True),
    "devices": Page(2, "Audiogeräte nicht verfügbar",
                    "Warte einen Moment. Bleibt die Verbindung unterbrochen, starte das Add-on neu.",
                    CHAT, error=True),
    "ready": Page(3, "Bereit für den Testanruf",
                  "Wir senden einen kurzen Ton und messen zehn Sekunden lang das Antwortsignal. "
                  "Bitte deinen Dot im Chat um eine kurze Antwort.", ("Testanruf starten", "call"), CHAT),
    "starting": Page(3, "Testanruf wird aufgebaut",
                     "Wir verbinden das lokale Telefon mit der aktiven Voice-Sitzung.", STOP, CHAT),
    "live": Page(3, "Lokaler Testanruf läuft",
                 "Wir senden einen kurzen Ton und prüfen, ob ein Signal vom Dot zurückkommt.",
                 STOP, CHAT),
    "stopping": Page(3, "Anruf wird beendet", "Wir trennen die lokale Telefonverbindung."),
    "stopped": Page(3, "Test abgebrochen",
                    "Du hast den Anruf beendet. Die Messung wurde verworfen.", RETRY, CHAT),
    "done": Page(3, "Signal empfangen",
                 "Der Testton ging an den Sprachchat. Vom Browser kam ein Signal zurück. "
                 "Ob dein Dot den Ton gehört oder verstanden hat, lässt sich so nicht prüfen.",
                 ("Noch einmal testen", "call"), CHAT),
    "silent": Page(3, "Kein Antwortsignal",
                   "Die Verbindung war stabil, aber es war still. Bitte deinen Dot per Text "
                   "um eine Antwort während des nächsten Tests.", RETRY, CHAT, True),
    "brief": Page(3, "Antwortsignal zu kurz",
                  "Weniger als 100 Millisekunden Signal reichen für den Test nicht aus. "
                  "Bitte deinen Dot, während des Tests zu sprechen.", RETRY, CHAT, True),
    "drop": Page(3, "Rückkanal unterbrochen",
                 "Wir haben den Test beendet. Prüfe, ob Voice noch verbunden ist.",
                 ("Verbindung prüfen", "retry"), CHAT, True),
    "loss": Page(3, "Zu wenige Audiopakete",
                 "Das Ergebnis ist unvollständig. Prüfe die Verbindung und starte den Test erneut.",
                 RETRY, CHAT, True),
    "connection": Page(3, "Testanruf fehlgeschlagen",
                       "Die lokale Verbindung ist fehlgeschlagen. Prüfe Voice und versuche es erneut.",
                       RETRY, CHAT, True),
}


def browser_page(state):
    if not state["paths_ready"]:
        return "devices"
    if state["ambiguous"]:
        return "extra"
    if state["inactive_streams"] or state["muted_device"]:
        return "mute"
    return "ready" if voice_ready(state) else "voice"


def routes(scene, state, sent, signal):
    if scene in ("login", "browser_failed", "sip", "sip_failed"):
        return "Geprüft", "Geprüft"
    if scene == "ready":
        return "Aktiv", "Aktiv"
    if scene == "stopped":
        return "Beendet", "Beendet"
    if scene in ("voice", "mute", "extra"):
        def label(device):
            if state.get(device + "_inactive"):
                return "Inaktiv"
            if state.get("muted_device") or state.get("ambiguous"):
                return "Prüfen"
            return "Aktiv" if state.get(device) == 1 else "Wartet"
        return label("browser_microphone"), label("browser_playback")
    if scene in ("drop", "loss", "silent", "brief", "done", "live", "stopping"):
        answer = {"drop": "Ausfall", "loss": "Lücken", "silent": "Stille",
                  "brief": "Zu kurz", "done": "Empfangen"}
        return ("Gesendet" if sent else "Wartet",
                answer.get(scene, "Signal" if signal else "Wartet"))
    return "Wartet", "Wartet"
