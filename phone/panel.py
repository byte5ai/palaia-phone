"""Draw the Phone panel on palaia's isolated desktop."""
import math
import tkinter as tk

from phone.local_sip import FRAME_SECONDS, TEST_FRAMES
from phone.presentation import PAGES

# Paired light/dark values from the palaia dashboard.
COLORS = {
    "bg": ("#f4f6fa", "#060a12"), "surface": ("#ffffff", "#0d1320"),
    "line": ("#e2e6ee", "#222a3a"), "fg": ("#1d232c", "#eef2f8"),
    "secondary": ("#4b5563", "#bec9dc"), "action": ("#0369a1", "#88eaff"),
    "hover": ("#04618f", "#cbf8ff"), "on": ("#ffffff", "#060a12"),
    "tint": ("#e6f0f6", "#10283c"), "ok": ("#157a3a", "#4ade80"),
    "okbg": ("#e8f2eb", "#0f2c26"), "red": ("#b91c1c", "#f87171"),
    "a": ("#1467b0", "#74c6ff"), "b": ("#7050ba", "#c3aaff"),
    "glow": ("#e4e6fb", "#171b39"),
}


def box(c, x, y, w, h, color, r=8):
    c.create_polygon(x+r, y, x+w-r, y, x+w, y, x+w, y+r, x+w, y+h-r, x+w, y+h,
                     x+w-r, y+h, x+r, y+h, x, y+h, x, y+h-r, x, y+r, x, y,
                     smooth=True, fill=color)


def text(c, x, y, value, color, size=15, bold=False, anchor="w", **kwargs):
    return c.create_text(x, y, text=value, anchor=anchor, fill=color,
                         font=("Sans", -size, "bold" if bold else "normal"), **kwargs)


def icon(c, x, y, key, color):
    def line(*points):
        c.create_line(*(v + (x if i % 2 == 0 else y) for i, v in enumerate(points)),
                      fill=color, width=2, capstyle="round", joinstyle="round")
    if key == "phone":
        line(-9,-7, -5,-9, -2,-4, -5,-1, 1,5, 4,2, 9,5, 7,9, 2,9, -4,5, -9,-2, -9,-7)
    elif key == "mic":
        box(c, x-4, y-10, 8, 14, color, 4)
        line(-7,0, -6,4, -3,7, 3,7, 6,4, 7,0)
        line(0,7, 0,10)
    elif key == "sound":
        line(-10,-3, -6,-3, -1,-8, -1,8, -6,3, -10,3, -10,-3)
        for radius in (5, 9):
            c.create_arc(x-radius, y-radius, x+radius, y+radius, start=-48, extent=96,
                         style="arc", outline=color, width=2)
    elif key == "lock":
        c.create_arc(x-4,y-8,x+4,y+2, start=0, extent=180, style="arc", outline=color, width=2)
        c.create_rectangle(x-6,y-3,x+6,y+6,outline=color,width=2)
    elif key == "stop":
        box(c, x-6, y-6, 12, 12, color, 2)
    elif key == "check":
        line(-5,0, -1,4, 6,-4)
    elif key == "next":
        line(-7,0, 7,0, 1,-6)
        line(7,0, 1,6)


class Button(tk.Canvas):
    """Keyboard and pointer action with the same focus treatment on both themes."""
    def __init__(self, parent, command):
        super().__init__(parent, takefocus=1, highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Double-ButtonRelease-1>", lambda _: "break")
        for key in ("<Return>", "<space>"):
            self.bind(key, lambda _: self.invoke())
        for event in ("<FocusIn>", "<FocusOut>", "<Enter>", "<Leave>"):
            self.bind(event, self.paint)

    def invoke(self):
        if self.winfo_ismapped():
            self.command(self.action)

    def release(self, event):
        if 0 <= event.x < self.width and 0 <= event.y < self.height:
            self.invoke()

    def show(self, palette, x, y, width, label, action, *, primary=False, header=False):
        self.palette, self.label, self.action = palette, label, action
        self.primary, self.header = primary, header
        self.width, self.height = width, 44
        self.configure(width=width, height=self.height, bg=palette["bg" if header else "surface"])
        self.place(x=x, y=y)
        self.paint()

    def paint(self, event=None):
        p = self.palette
        self.delete("all")
        hover = self.winfo_containing(*self.winfo_pointerxy()) == self
        bg, fg = (p["hover" if hover else "action"], p["on"]) if self.primary else (
            p["tint"] if hover else self.cget("bg"), p["action"])
        if self.action == "stop":
            bg, fg = ("#991818" if hover else "#b91c1c"), "#ffffff"
        box(self, 0, 0, self.width, self.height, bg)
        if self.focus_get() == self:
            self.create_rectangle(3, 3, self.width-4, self.height-4, outline=fg, dash=(3, 2))
        if self.primary:
            icon(self, 22, 22, {"call": "phone", "stop": "stop", "check": "sound"}.get(
                self.action, "next"), fg)
        text(self, self.width/2 + (11 if self.primary else 0), 22, self.label, fg,
             14, True, "center")


class Panel(tk.Canvas):
    """The VNC desktop has a fixed 1280 × 800 surface, scaled by the hub."""
    def __init__(self, root, command):
        super().__init__(root, bd=0, highlightthickness=0)
        self.pack(fill="both", expand=True)
        self.dark = False
        self.expanded = False
        self.last = self.readings = None
        self.buttons = {key: Button(self, command)
                        for key in ("theme", "secondary", "primary", "details", "chromium")}
        self.bind("<Configure>", lambda _: setattr(self, "last", None))

    def render(self, scene, routes, levels, remaining, stats):
        # Redraw the static layout only on a navigation or palette change.
        layout = (scene, self.expanded, self.dark)
        if layout != self.last:
            self.last = layout
            self.layout(scene)
            self.readings = None
        readings = (routes, remaining, stats)
        if readings == self.readings:
            return
        self.readings = readings
        self.delete("reading")
        p, x, y = self.p, self.x, self.y
        for i, (direction, values) in enumerate(zip(routes, levels)):
            cy = y+252+i*78
            color = p["a" if i == 0 else "b"]
            for j, level in enumerate(values):
                height = 1 + 20*min(1, level)
                cx = x+248 + j*4
                self.create_line(cx, cy-height, cx, cy+height, width=3, capstyle="round",
                                 fill=color, tags="reading")
            ok = direction in ("Aktiv", "Geprüft", "Gesendet", "Signal", "Empfangen")
            bad = direction in ("Inaktiv", "Prüfen", "Zu kurz", "Stille", "Ausfall", "Lücken")
            text(self, x+776, cy, ("✓  " if ok else "") + direction,
                 p["ok" if ok else "red" if bad else "secondary"], 14, True, "e", tags="reading")
        if scene == "live":
            text(self, x+776, y+145, f"0:{math.ceil(remaining):02d}", p["action"], 24,
                 True, "e", tags="reading")
            end = 1 - remaining/(TEST_FRAMES * FRAME_SECONDS)
            self.create_line(x+32, y+207, x+32+744*end, y+207, fill=p["action"],
                             width=4, capstyle="round", tags="reading")
        if self.expanded:
            for i, (name, value) in enumerate(stats):
                text(self, x+32, y+522+24*i, name, p["secondary"], 14, tags="reading")
                text(self, x+776, y+522+24*i, value, p["fg"], 14, True, "e", tags="reading")

    def layout(self, scene):
        self.delete("all")
        p = self.p = {key: pair[self.dark] for key, pair in COLORS.items()}
        self.configure(bg=p["bg"])
        self.x = x = (self.winfo_width()-808)//2
        self.y = y = max(8, (self.winfo_height()-(744 if self.expanded else 618))//2)
        for b in self.buttons.values():
            b.place_forget()
        for i in range(32):
            blend = i/32
            color = "#" + "".join(f"{round(int(p['bg'][k:k+2],16)*(1-blend)+int(p['glow'][k:k+2],16)*blend):02x}"
                                   for k in (1, 3, 5))
            self.create_oval(x-600+34*i, y-550+26*i, x+1900-34*i, y+1450-26*i,
                             fill=color, outline="")
        box(self, x, y, 44, 44, "#0369a1", 10)
        icon(self, x+22, y+22, "phone", "white")
        text(self, x+56, y+22, "Telefon", p["fg"], 25, True)
        box(self, x+177, y+9, 56, 26, p["tint"], 13)
        text(self, x+205, y+22, "Beta", p["action"], 13, True, "center")
        icon(self, x+512, y+23, "lock", p["secondary"])
        text(self, x+530, y+22, "Nur lokale Testanrufe", p["secondary"], 14)
        self.buttons["theme"].show(p, x+723, y, 85, "Hell" if self.dark else "Dunkel",
                                   "theme", header=True)
        page = PAGES[scene]
        for i, (name, offset) in enumerate(zip(("Audio", "Anmeldung", "Voice", "Testanruf"),
                                              (0, 216, 488, 685))):
            done = page.step > i or scene == "done"
            active = page.step == i and not done
            left = x+offset
            bg = p["okbg" if done else "action" if active else "surface"]
            box(self, left, y+69, 28, 28, bg, 14)
            if done:
                icon(self, left+14, y+83, "check", p["ok"])
            else:
                text(self, left+14, y+83, str(i+1), p["on" if active else "secondary"], 14, True, "center")
            text(self, left+37, y+83, name, p["action" if active else "secondary"], 14, True)
        for a,b in ((99,201), (366,473), (582,670)):
            self.create_line(x+a, y+83, x+b, y+83, fill=p["line"], width=2)
        bottom = y+(659 if self.expanded else 541)
        # Header, two fixed audio rows, actions and a collapsible diagnostics area.
        box(self, x, y+112, 808, bottom-y-112, p["surface"], 12)
        text(self, x+32, y+145, page.title, p["red" if page.error else "fg"], 24, True)
        text(self, x+32, y+169, page.text, p["secondary"], 15, anchor="nw", width=744)
        for cy in (216, 294, 372, 451):
            self.create_line(x+32, y+cy, x+776, y+cy, fill=p["line"])
        for i, (name, detail) in enumerate((("Telefon → Dot", "Testton"), ("Dot → Telefon", "Antwortsignal"))):
            cy = y+252+i*78
            icon(self, x+45, cy, "mic" if i == 0 else "sound", p["b" if i else "a"])
            text(self, x+70, cy-10, name, p["fg"], 16, True)
            text(self, x+70, cy+12, detail, p["secondary"], 13)
        if scene in ("checking", "sip"):
            text(self, x+776, y+412, "Prüfung läuft …", p["secondary"], 15, True, "e")
        if page.secondary[0]:
            self.buttons["secondary"].show(p, x+22, y+390, 165, *page.secondary)
        if page.primary[0]:
            self.buttons["primary"].show(p, x+540, y+390, 236, *page.primary, primary=True)
        self.buttons["details"].show(p, x+22, y+460, 189,
                                     ("▾" if self.expanded else "▸")+"  Technische Details", "details")
        if self.expanded and scene in ("login", "browser_failed"):
            self.buttons["chromium"].show(p, x+547, y+460, 230, "Chromium ausprobieren", "chromium")
        icon(self, x+12, bottom+26, "lock", p["secondary"])
        text(self, x+31, bottom+17, "Das Add-on speichert keine Gesprächsinhalte. Der Testton erreicht die aktive "
             "Voice-Sitzung bei ChatGPT. Über das Dashboard hörst du kein Gespräch.", p["secondary"],
             13, anchor="nw", width=766)
