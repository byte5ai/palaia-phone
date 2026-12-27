"""On-demand fallback for dashboards shipped before the native Phone view."""
import math
import tkinter as tk

from phone import local_sip
from phone.panel import Button, Panel
from phone.presentation import routes


class Desktop:
    """Compatibility view for hubs with only a VNC client."""

    def __init__(self, window, phone, *, dark=False, expanded=False):
        self.phone = phone
        self.window = window
        window.title("Telefon · Beta")
        window.geometry(f"{window.winfo_screenwidth()}x{window.winfo_screenheight()}+0+0")
        window.attributes("-fullscreen", True)
        window.protocol("WM_DELETE_WINDOW", self.show_phone)
        self.panel = Panel(window, self.action)
        self.panel.dark = dark
        self.panel.expanded = expanded
        # Keep a way back inside the remote desktop, including on touch devices.
        self.overlay = tk.Toplevel(window)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-topmost", True)
        self.overlay.geometry("184x44+12-12")
        self.return_button = Button(self.overlay, lambda _: self.show_phone())
        self.in_chat = False
        window.update_idletasks()
        self.render()

    def show_phone(self):
        self.in_chat = False
        self.overlay.withdraw()
        self.window.deiconify()
        self.window.lift()
        self.window.focus_force()

    def show_chat(self):
        if self.phone.browser is None:
            return
        self.in_chat = True
        self.window.withdraw()
        self.overlay.deiconify()
        self.overlay.lift()

    def action(self, key):
        if key == "details":
            self.panel.expanded = not self.panel.expanded
        elif key == "theme":
            self.panel.dark = not self.panel.dark
        elif key == "chat":
            self.show_chat()
        elif self.phone.action(key, self.revision) and key in ("firefox", "chromium"):
            self.show_chat()
        self.render()

    def render(self):
        phone = self.phone
        scene = phone.scene
        self.revision = phone.revision
        remaining = phone.view()["remainingMs"] / 1000
        if self.in_chat and (phone.browser is None or
                             scene in ("done", "stopped", "silent", "brief", "loss", "drop", "connection")
                             and scene != self.previous):
            self.show_phone()
        self.previous = scene
        if self.in_chat:
            label = "Telefon"
            if scene == "ready":
                label += " · Bereit"
            elif scene == "live":
                label += f" · 0:{math.ceil(remaining):02d}"
            if getattr(self.return_button, "label", None) != label:
                self.return_button.show(self.panel.p, 0, 0, 184, label, "return", primary=True)
            return
        current = routes(scene, phone.state, phone.sent, phone.active >= local_sip.MIN_ACTIVE_FRAMES)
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
        if phone.started is not None:
            stats.append(("Empfangen", f"{phone.packets} Pakete · {phone.active} mit Signal"))
        levels = [[value / 127 for value in row] for row in phone.levels]
        self.panel.render(scene, current, levels, remaining, stats)
