"""
CASE FILES - a noir queer retro game launcher (for Alexa).

Drive layout (everything relative to GameLauncher.exe):

    GameLauncher.exe
    assets/PressStart2P-Regular.ttf   <- pixel font (falls back to Courier if missing)
    dosbox/dosbox.exe                 <- portable DOSBox Staging
    games/<Game Name>/...             <- one folder per game, optional game.json

game.json (all optional):
{
    "name": "Moonmist", "type": "dos", "exe": "MOONMIST.EXE", "args": "",
    "year": 1986, "genre": "Text adventure", "notes": "...", "conf": "extra.conf",
    "cd": "GAME.ISO",                    // dos: CD image (.iso/.cue) mounted as D:
    "drive": "d",                        // dos: start on D: (game runs from the CD)
    "dosbox": {"gus": {"gus": "true"}},  // dos: extra DOSBox-X settings
    "url": "https://..."     // with "type": "url" opens a link instead (e.g. browser-playable games)
}
types:
  "dos"      runs in DOSBox-X, with a per-game save state file in saves/<game>/state.sav
  "windows"  runs natively (uses the game's own save system)
  "win16"    Windows 3.x game, runs through winevdm/otvdm (otvdm/ folder)
  "cpc"      Amstrad CPC, runs in Caprice32. game.json: "disk": "game.dsk", "run": "run\"game"
  "mac"      runs in Mini vMac. game.json needs "disks": ["System.dsk", "Caper.dsk"]
             (disk images in the game folder; vMac.ROM goes in the minivmac folder)
  "url"      opens a link (optional fallback)
"""

import datetime
import json
import ntpath
import os
import random
import subprocess
import sys
import webbrowser
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

# ---------------------------------------------------------------- paths
if getattr(sys, "frozen", False):
    BASE = os.path.dirname(sys.executable)
    BUNDLE = getattr(sys, "_MEIPASS", BASE)      # files baked in with --add-data
else:
    BASE = BUNDLE = os.path.dirname(os.path.abspath(__file__))

GAMES_DIR = os.path.join(BASE, "games")
SAVES_DIR = os.path.join(BASE, "saves")
# DOSBox-X first: it supports save states. Plain DOSBox / Staging still work, without states.
DOSBOX_CANDIDATES = [os.path.join(BASE, "dosbox", n)
                     for n in ("dosbox-x.exe", "dosbox.exe", "dosbox-x", "dosbox")]
MINIVMAC_CANDIDATES = [os.path.join(BASE, "minivmac", n)
                       for n in ("Mini vMac.exe", "minivmac.exe", "minivmac")]
OTVDM_CANDIDATES = [os.path.join(BASE, "otvdm", n) for n in ("otvdmw.exe", "otvdm.exe")]
CPC_CANDIDATES = [os.path.join(BASE, "caprice32", n) for n in ("cap32.exe", "cap32")]
FONT_FILE = next((p for p in (os.path.join(BASE, "assets", "PressStart2P-Regular.ttf"),
                              os.path.join(BUNDLE, "assets", "PressStart2P-Regular.ttf"))
                  if os.path.isfile(p)), None)
SKIP_EXES = {"setup", "install", "uninst", "uninstall", "dos4gw", "cwsdpmi", "config"}

# ---------------------------------------------------------------- taglines
TAGLINES = [
    # --- Fallout ---
    "War. War never changes. But she does look great in a trench coat.",
    "Fallout 2 let you marry her in New Reno, 1998. The Supreme Court took 17 more years.",
    "Perk unlocked: Confirmed Bachelor. New Vegas knew exactly what it was doing.",
    "Perk unlocked: Cherchez La Femme. +10% damage, +100% gay.",
    "Veronica: Brotherhood scribe, power fist, just wanted a nice dress. Icon.",
    "Arcade Gannon: speaks Latin, follows the Apocalypse, extremely gay. Hire him.",
    "Daughters of Bilitis, 1955. Daughters of the Brotherhood of Steel, 2281.",
    "Your Speech skill is too low to convince her it's a phase.",
    "S.P.E.C.I.A.L.: Perception 10. Charisma 10. Heterosexuality 0.",
    "Vault-Tec reminds you: a closet is NOT an approved fallout shelter.",
    "Vault 13 sent you out for a water chip. You came back with a girlfriend.",
    "Patrolling the Mojave almost makes you wish for a nuclear winter. Or a U-Haul.",
    "Bloody Mess: a perk, and also a summary of my dating history.",
    "Nuka-Cola Quantum glows blue. So did her monitor at 3 a.m.",
    "Please stand by. Your femme fatale is loading.",
    # --- queer history ---
    "Stonewall was a riot. So was getting a Sound Blaster onto IRQ 5.",
    "Lavender Menace, 1970. Also my favorite entry in the VGA palette.",
    "Lesbian Avengers, 1992. Lesbian Adventurers: press ENTER.",
    "1989: Tracker McDyke solved the case. 2017: a museum solved the case of the lost floppy.",
    # --- queer cinema ---
    "Bound, 1996: two women, one mob, two million dollars. The best noir ever filed.",
    "The Watermelon Woman, 1996: Cheryl Dunye went digging and found film history.",
    "But I'm a Cheerleader, 1999: True Directions never stood a chance.",
    "Desert Hearts, 1985: a happy lesbian ending. Rarer than a working water chip.",
    "Mulholland Drive: still easier to follow than a DOS memory manager.",
    # --- noir / old PC ---
    "It was a dark and stormy night. The rain hissed like a 2400 baud modem.",
    "Insert Disk 2 of 7. Insert Disk 3 of 7. Insert feelings.",
    "Femme fatale? No, darling. Femme FAT32.",
    "The case files are open, Alexa. Pick your poison.",
]

# ---------------------------------------------------------------- palette
INK      = "#07060b"
NIGHT    = "#120e1c"
SMOKE    = "#2a2438"
FOG      = "#8b82a3"
PAPER    = "#ece4f5"
MAGENTA  = "#ff2e88"
TEAL     = "#2ee6d6"
LAMP     = "#f5d78e"
WINDOW_ON = ("#f5d78e", "#e8b85c", "#ff9ec8")
RAIN     = "#56607e"

W, H = 980, 640
BANNER_H = 240


# ================================================================ games
def guess_exe(folder):
    cands = []
    for root, _dirs, files in os.walk(folder):
        depth = 0 if root == folder else os.path.relpath(root, folder).count(os.sep) + 1
        if depth > 2:
            continue
        for f in files:
            stem, ext = os.path.splitext(f)
            ext = ext.lower()
            if ext in (".exe", ".com", ".bat") and stem.lower() not in SKIP_EXES:
                score = depth * 10 + {".exe": 0, ".com": 1, ".bat": 2}[ext]
                if stem.lower() in os.path.basename(folder).lower().replace(" ", ""):
                    score -= 5
                cands.append((score, os.path.relpath(os.path.join(root, f), folder)))
    return sorted(cands)[0][1] if cands else None


def load_games():
    games = []
    if not os.path.isdir(GAMES_DIR):
        return games
    for entry in sorted(os.listdir(GAMES_DIR), key=str.lower):
        folder = os.path.join(GAMES_DIR, entry)
        if not os.path.isdir(folder):
            continue
        meta = {}
        jpath = os.path.join(folder, "game.json")
        if os.path.isfile(jpath):
            try:
                with open(jpath, encoding="utf-8") as fh:
                    meta = json.load(fh)
            except Exception as e:
                meta = {"notes": f"game.json error: {e}"}
        meta.setdefault("name", entry)
        meta.setdefault("type", "dos")
        if meta["type"].lower() != "url":
            meta.setdefault("exe", guess_exe(folder))
        meta["folder"] = folder
        games.append(meta)
    return games


def find_dosbox():
    return next((p for p in DOSBOX_CANDIDATES if os.path.isfile(p)), None)


def find_minivmac():
    return next((p for p in MINIVMAC_CANDIDATES if os.path.isfile(p)), None)


def find_first(cands):
    return next((p for p in cands if os.path.isfile(p)), None)


def save_dir(game):
    d = os.path.join(SAVES_DIR, os.path.basename(game["folder"]))
    os.makedirs(d, exist_ok=True)
    return d


def state_file(game):
    return os.path.join(SAVES_DIR, os.path.basename(game["folder"]), "state.sav")


def remember_last(game):
    try:
        os.makedirs(SAVES_DIR, exist_ok=True)
        with open(os.path.join(SAVES_DIR, "last_played.json"), "w", encoding="utf-8") as fh:
            json.dump({"folder": os.path.basename(game["folder"])}, fh)
    except OSError:
        pass


def last_played():
    try:
        with open(os.path.join(SAVES_DIR, "last_played.json"), encoding="utf-8") as fh:
            return json.load(fh).get("folder")
    except (OSError, ValueError):
        return None


def launch(game):
    kind = game["type"].lower()
    if kind == "url":
        if not game.get("url"):
            raise RuntimeError('Add a "url" to game.json.')
        webbrowser.open(game["url"])
        return

    if kind == "win16":
        otvdm = find_first(OTVDM_CANDIDATES)
        if not otvdm:
            raise RuntimeError("winevdm not found.\nPut otvdmw.exe in the 'otvdm' folder.")
        exe_path = os.path.join(game["folder"], game.get("exe") or "")
        if not os.path.isfile(exe_path):
            raise RuntimeError(f"Launch file not found:\n{exe_path}")
        subprocess.Popen([otvdm, exe_path], cwd=os.path.dirname(exe_path))
        return

    if kind == "cpc":
        cap = find_first(CPC_CANDIDATES)
        if not cap:
            raise RuntimeError("Caprice32 not found.\nPut cap32.exe in the 'caprice32' folder.")
        disk = os.path.join(game["folder"], game.get("disk", ""))
        if not os.path.isfile(disk):
            raise RuntimeError(f"Disk image not found:\n{disk}")
        cmd = [cap, disk]
        if game.get("run"):
            cmd += ["-a", game["run"]]
        subprocess.Popen(cmd, cwd=os.path.dirname(cap))
        return

    if kind == "mac":
        vmac = find_minivmac()
        if not vmac:
            raise RuntimeError("Mini vMac not found.\nPut it (and vMac.ROM) in the 'minivmac' folder.")
        disks = [os.path.join(game["folder"], d) for d in game.get("disks", [])]
        missing = [d for d in disks if not os.path.isfile(d)]
        if not disks or missing:
            raise RuntimeError("Add \"disks\" to game.json.\nMissing: " + ", ".join(missing))
        subprocess.Popen([vmac] + disks, cwd=os.path.dirname(vmac))
        return

    folder, exe = game["folder"], game.get("exe")
    if not exe:
        raise RuntimeError('No .exe/.com/.bat found. Add "exe" to game.json.')
    exe_path = os.path.join(folder, exe)
    on_cd = game.get("drive", "c").lower().startswith("d")
    if on_cd:
        if not os.path.isfile(os.path.join(folder, game.get("cd", ""))):
            raise RuntimeError(f"CD image not found:\n{os.path.join(folder, game.get('cd', ''))}")
    elif not os.path.isfile(exe_path):
        raise RuntimeError(f"Launch file not found:\n{exe_path}")
    args = game.get("args", "")

    if kind == "windows":
        subprocess.Popen([exe_path] + (args.split() if args else []),
                         cwd=os.path.dirname(exe_path))
        return

    dosbox = find_dosbox()
    if not dosbox:
        raise RuntimeError("DOSBox not found.\nPut dosbox.exe in the 'dosbox' folder.")
    sub, fname = ntpath.split(exe.replace("/", "\\"))
    cmd = [dosbox]
    if "dosbox-x" in os.path.basename(dosbox).lower():
        # per-game save state file, rewritten each launch so drive letters can change
        sconf = os.path.join(save_dir(game), "savestate.conf")
        extra = {k.lower(): dict(v) for k, v in game.get("dosbox", {}).items()}
        extra.setdefault("dosbox", {}).update({"savefile": state_file(game), "saveremark": "false"})
        with open(sconf, "w", encoding="utf-8") as fh:
            for section, opts in extra.items():
                fh.write(f"[{section}]\n")
                for k, v in opts.items():
                    fh.write(f"{k}={v}\n")
        cmd += ["-conf", sconf]
    if game.get("conf"):
        cmd += ["-conf", os.path.join(folder, game["conf"])]
    cmd += ["-c", f'mount c "{folder}"']
    if game.get("cd"):
        cmd += ["-c", f'imgmount d "{os.path.join(folder, game["cd"])}" -t iso']
    cmd += ["-c", game.get("drive", "c").lower().rstrip(":") + ":"]
    if sub:
        cmd += ["-c", f"cd \\{sub}"]
    cmd += ["-c", f"{fname} {args}".strip(), "-c", "exit"]
    subprocess.Popen(cmd, cwd=os.path.dirname(dosbox))


# ================================================================ font
def load_pixel_font():
    """Register the bundled TTF privately on Windows. Returns family name or None."""
    if not FONT_FILE or os.name != "nt":
        return None
    try:
        import ctypes
        FR_PRIVATE = 0x10
        ctypes.windll.gdi32.AddFontResourceExW(FONT_FILE, FR_PRIVATE, 0)
        return "Press Start 2P"
    except Exception:
        return None


# ================================================================ pixel art
# Detective in fedora + trench coat. . = clear
SPRITE = [
    "....HHHHH.....",
    "...HHHHHHH....",
    "...HBBBBBH....",
    "HHHHHHHHHHHHH.",
    "....hssssh....",
    "...hsssssh....",
    "...hsLsssh....",
    "...hhsssshh...",
    "....hcsschh...",
    "...CCCccCCC...",
    "..CCCCccCCCC..",
    "..CCCCCCCCCC..",
    ".CCCCCCCCCCCC.",
    ".CC.CCCCCC.CC.",
    ".CC.BBBBBB.CC.",
    ".ss.CCCCCC.ss.",
    "....CCCCCCC...",
    "....CCCCCCCC..",
    "...CCCCCCCCC..",
    "...CCCCCCCCCC.",
    ".....gg..gg...",
    ".....gg..gg...",
    ".....gg..gg...",
    "....bbb..bbb..",
]
SPRITE_COLORS = {
    "H": "#1a1424", "B": MAGENTA, "h": "#2b1d2e", "s": "#d9a88a",
    "L": "#e0115f", "c": "#f2e9f7", "C": "#3b3350", "g": "#1f1a2b", "b": "#0d0a12",
}


class App(tk.Tk):
    def __init__(self, family):
        super().__init__()
        self.title("CASE FILES")
        self.configure(bg=INK)
        self.resizable(False, False)
        self.geometry(f"{W}x{H}")

        pix = family if family in tkfont.families(self) else None
        self.f = lambda size: (pix, size) if pix else ("Courier New", size + 3, "bold")

        self.games = load_games()
        self.shown = []
        self.rng = random.Random()

        self.cv = tk.Canvas(self, width=W, height=H, bg=INK, highlightthickness=0)
        self.cv.pack()

        self.draw_city()
        self.draw_lamp_and_detective()
        self.make_rain()
        self.draw_title()
        self.build_lower()

        self.tag_order = self.rng.sample(TAGLINES, len(TAGLINES))
        self.tag_i = 0
        self.type_tagline()
        self.animate()
        self.flicker()
        self.refresh()
        last = last_played()
        for i, g in enumerate(self.shown):
            if os.path.basename(g["folder"]) == last:
                self.lb.selection_set(str(i))
                self.lb.see(str(i))
                break

    # ------------------------------------------------ scene
    def draw_city(self):
        cv = self.cv
        # sky bands (dithered gradient)
        bands = ["#0b0812", "#100b1a", "#160f22", "#1c132b", "#221733"]
        bh = BANNER_H // len(bands)
        for i, c in enumerate(bands):
            cv.create_rectangle(0, i * bh, W, (i + 1) * bh + 1, fill=c, width=0)
        # moon
        cv.create_rectangle(860, 26, 900, 66, fill="#e9e2c9", width=0)
        cv.create_rectangle(852, 34, 908, 58, fill="#e9e2c9", width=0)
        cv.create_rectangle(870, 36, 880, 44, fill="#cfc6a8", width=0)
        cv.create_rectangle(884, 50, 892, 56, fill="#cfc6a8", width=0)

        r = random.Random(1969)
        self.windows = []
        # back row skyline
        x = 0
        while x < W:
            bw = r.randint(40, 90)
            top = r.randint(70, 140)
            cv.create_rectangle(x, top, x + bw, BANNER_H, fill="#18122a", width=0)
            x += bw + r.randint(0, 6)
        # front row with windows
        x = -10
        while x < W:
            bw = r.randint(60, 120)
            top = r.randint(110, 175)
            cv.create_rectangle(x, top, x + bw, BANNER_H, fill="#0e0a17", width=0)
            for wy in range(top + 10, BANNER_H - 12, 14):
                for wx in range(x + 8, x + bw - 10, 14):
                    lit = r.random() < 0.28
                    col = r.choice(WINDOW_ON) if lit else "#1d1630"
                    wid = cv.create_rectangle(wx, wy, wx + 6, wy + 8, fill=col, width=0)
                    self.windows.append(wid)
            x += bw + r.randint(2, 10)

        # neon sign on a building
        cv.create_rectangle(560, 128, 690, 158, fill=INK, outline=SMOKE, width=2)
        self.neon = cv.create_text(625, 143, text="DYKE NOIR", fill=MAGENTA, font=self.f(10))
        # street
        cv.create_rectangle(0, BANNER_H - 6, W, BANNER_H, fill="#2a2438", width=0)
        cv.create_line(0, BANNER_H, W, BANNER_H, fill=MAGENTA, width=2)

    def draw_lamp_and_detective(self):
        cv = self.cv
        lx = 770
        # light cone (stippled for that dithered look)
        cv.create_polygon(lx + 10, 92, lx - 60, BANNER_H - 6, lx + 110, BANNER_H - 6,
                          fill=LAMP, stipple="gray12", outline="")
        cv.create_rectangle(lx + 6, 88, lx + 12, BANNER_H - 6, fill="#1b1726", width=0)  # pole
        cv.create_rectangle(lx - 6, 80, lx + 24, 92, fill="#1b1726", width=0)            # head
        self.bulb = cv.create_rectangle(lx, 92, lx + 18, 96, fill=LAMP, width=0)
        cv.create_rectangle(lx - 4, BANNER_H - 12, lx + 22, BANNER_H - 6, fill="#1b1726", width=0)

        # detective sprite
        px = 5
        ox, oy = 800, BANNER_H - 6 - len(SPRITE) * px
        for ry, row in enumerate(SPRITE):
            for rx, ch in enumerate(row):
                if ch != ".":
                    cv.create_rectangle(ox + rx * px, oy + ry * px,
                                        ox + rx * px + px, oy + ry * px + px,
                                        fill=SPRITE_COLORS[ch], width=0)
        # cigarette + ember
        cv.create_rectangle(ox + 1 * px, oy + 7 * px, ox + 3 * px, oy + 7 * px + 2, fill="#f2e9f7", width=0)
        self.ember = cv.create_rectangle(ox, oy + 7 * px, ox + 3, oy + 7 * px + 3, fill="#ff6a2b", width=0)
        self.smoke = [cv.create_rectangle(0, 0, 0, 0, fill=FOG, width=0, stipple="gray50")
                      for _ in range(5)]
        self.smoke_origin = (ox, oy + 7 * px)
        self.smoke_t = 0

    def make_rain(self):
        self.drops = []
        for _ in range(140):
            x, y = self.rng.randint(0, W), self.rng.randint(0, BANNER_H)
            ln = self.rng.randint(6, 14)
            self.drops.append([self.cv.create_line(x, y, x - 2, y + ln, fill=RAIN), x, y, ln])

    def draw_title(self):
        cv = self.cv
        cv.create_rectangle(20, 22, 520, 120, fill=INK, outline=MAGENTA, width=3)
        cv.create_rectangle(26, 28, 514, 114, outline=TEAL, width=1)
        cv.create_text(44, 52, text="CASE FILES", anchor="w", fill="#5c0f35", font=self.f(26))
        cv.create_text(40, 48, text="CASE FILES", anchor="w", fill=MAGENTA, font=self.f(26))
        cv.create_text(42, 92, text="QUEER GAMES 1986-2012  //  FOR ALEXA", anchor="w",
                       fill=TEAL, font=self.f(9))
        # tagline strip
        cv.create_rectangle(0, BANNER_H + 2, W, BANNER_H + 36, fill=NIGHT, width=0)
        self.tag = cv.create_text(20, BANNER_H + 19, text="", anchor="w", fill=PAPER,
                                  font=self.f(8))
        self.cursor = cv.create_rectangle(0, 0, 0, 0, fill=MAGENTA, width=0)

    # ------------------------------------------------ lower half
    def build_lower(self):
        cv = self.cv
        top = BANNER_H + 48

        cv.create_text(20, top + 10, text="SEARCH >", anchor="w", fill=TEAL, font=self.f(9))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *_: self.refresh())
        ent = tk.Entry(self, textvariable=self.q, bg=NIGHT, fg=PAPER, insertbackground=MAGENTA,
                       relief="flat", font=self.f(9), highlightthickness=1,
                       highlightbackground=SMOKE, highlightcolor=MAGENTA)
        cv.create_window(120, top + 10, window=ent, anchor="w", width=240, height=26)
        ent.focus_set()

        # suspect list
        cv.create_rectangle(18, top + 32, 362, H - 40, outline=TEAL, width=2)
        st = ttk.Style(self)
        st.theme_use("clam")
        st.layout("Case.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Case.Treeview", background=NIGHT, fieldbackground=NIGHT,
                     foreground=PAPER, rowheight=30, borderwidth=0, font=self.f(9))
        st.map("Case.Treeview", background=[("selected", MAGENTA)],
               foreground=[("selected", INK)])
        self.lb = ttk.Treeview(self, style="Case.Treeview", show="tree", selectmode="browse")
        self.lb.column("#0", width=320)
        cv.create_window(24, top + 38, window=self.lb, anchor="nw", width=332,
                         height=H - 40 - top - 44)
        self.lb.bind("<<TreeviewSelect>>", lambda _: self.show_details())
        self.lb.bind("<Double-Button-1>", lambda _: self.play())
        self.bind("<Return>", lambda _: self.play())
        self.bind("<Up>", lambda e: self.move(-1))
        self.bind("<Down>", lambda e: self.move(1))

        # case file panel
        px0, py0, px1, py1 = 380, top + 0, W - 20, H - 40
        cv.create_rectangle(px0, py0, px1, py1, fill=NIGHT, outline=MAGENTA, width=2)
        cv.create_rectangle(px0, py0, px0 + 150, py0 + 22, fill=MAGENTA, width=0)
        cv.create_text(px0 + 10, py0 + 11, text="CASE FILE", anchor="w", fill=INK, font=self.f(8))
        self.d_title = cv.create_text(px0 + 20, py0 + 50, text="", anchor="w", fill=MAGENTA,
                                      font=self.f(14), width=px1 - px0 - 40)
        self.d_info = cv.create_text(px0 + 20, py0 + 82, text="", anchor="nw", fill=PAPER,
                                     font=self.f(8), width=px1 - px0 - 40)
        self.d_hint = cv.create_text(px0 + 20, py1 - 40, text="", anchor="w", fill=TEAL,
                                     font=self.f(7), width=px1 - px0 - 250)

        # play button
        bx0, by0, bx1, by1 = px1 - 200, py1 - 62, px1 - 20, py1 - 18
        self.btn = cv.create_rectangle(bx0, by0, bx1, by1, fill=MAGENTA, outline=PAPER, width=2)
        self.btn_t = cv.create_text((bx0 + bx1) // 2, (by0 + by1) // 2, text="> OPEN CASE",
                                    fill=INK, font=self.f(10))
        for item in (self.btn, self.btn_t):
            cv.tag_bind(item, "<Button-1>", lambda _: self.play())
            cv.tag_bind(item, "<Enter>", lambda _: (cv.itemconfig(self.btn, fill=TEAL),
                                                    cv.config(cursor="hand2")))
            cv.tag_bind(item, "<Leave>", lambda _: (cv.itemconfig(self.btn, fill=MAGENTA),
                                                    cv.config(cursor="")))

        self.status = cv.create_text(20, H - 20, text="", anchor="w", fill=FOG, font=self.f(7))

    # ------------------------------------------------ animation
    def animate(self):
        for d in self.drops:
            item, x, y, ln = d
            y += 14
            x -= 2
            if y > BANNER_H:
                y = self.rng.randint(-40, 0)
                x = self.rng.randint(0, W + 40)
            d[1], d[2] = x, y
            self.cv.coords(item, x, y, x - 2, y + ln)

        # smoke rising from the cigarette
        self.smoke_t += 1
        ox, oy = self.smoke_origin
        for i, s in enumerate(self.smoke):
            t = (self.smoke_t + i * 9) % 45
            sx = ox - 4 + int(3 * ((t // 6) % 2)) - t // 8
            sy = oy - t * 2
            size = 2 + t // 15
            self.cv.coords(s, sx, sy, sx + size, sy + size)
        self.cv.itemconfig(self.ember, fill="#ff6a2b" if self.smoke_t % 20 < 14 else "#ffb02b")
        self.after(40, self.animate)

    def flicker(self):
        # neon buzz
        on = self.rng.random() > 0.12
        self.cv.itemconfig(self.neon, fill=MAGENTA if on else "#4a1030")
        # someone in the city turns a light on or off
        if self.rng.random() < 0.5:
            w = self.rng.choice(self.windows)
            cur = self.cv.itemcget(w, "fill")
            self.cv.itemconfig(w, fill="#1d1630" if cur in WINDOW_ON else self.rng.choice(WINDOW_ON))
        self.after(self.rng.choice((80, 120, 400, 900)), self.flicker)

    def type_tagline(self, n=0):
        text = self.tag_order[self.tag_i % len(self.tag_order)]
        self.cv.itemconfig(self.tag, text=text[:n])
        x1, y0, x2, y1 = self.cv.bbox(self.tag) or (20, 0, 20, 0)
        self.cv.coords(self.cursor, x2 + 4, BANNER_H + 13, x2 + 12, BANNER_H + 25)
        if n < len(text):
            self.after(32, self.type_tagline, n + 1)
        else:
            self.tag_i += 1
            self.after(6000, self.type_tagline, 0)

    # ------------------------------------------------ list logic
    def refresh(self):
        term = self.q.get().lower()
        self.shown = [g for g in self.games
                      if term in g["name"].lower()
                      or term in str(g.get("genre", "")).lower()
                      or term in str(g.get("year", ""))]
        self.lb.delete(*self.lb.get_children())
        for i, g in enumerate(self.shown):
            self.lb.insert("", "end", iid=str(i), text="  " + g["name"])
        if self.shown:
            self.lb.selection_set("0")
        self.show_details()
        d = find_dosbox()
        db = ("DOSBOX-X OK" if d and "dosbox-x" in d.lower() else
              "DOSBOX (NO SAVESTATES)" if d else "DOSBOX MISSING")
        self.cv.itemconfig(self.status,
                           text=f"{len(self.shown)}/{len(self.games)} CASES  //  {db}  //  ENTER TO PLAY")

    def move(self, step):
        if not self.shown or self.focus_get() is self.lb:
            return
        sel = self.lb.selection()
        i = max(0, min(len(self.shown) - 1, (int(sel[0]) if sel else 0) + step))
        self.lb.selection_set(str(i))
        self.lb.see(str(i))

    def selected(self):
        sel = self.lb.selection()
        return self.shown[int(sel[0])] if sel else None

    def show_details(self):
        g = self.selected()
        if not g:
            self.cv.itemconfig(self.d_hint, text="")
            self.cv.itemconfig(self.d_title, text="NO SUSPECTS" if not self.games else "NO MATCH")
            self.cv.itemconfig(self.d_info, text="" if self.games else
                               f"Put each game in its own folder in:\n\n{GAMES_DIR}")
            return
        kind = {"dos": "DOS (DOSBOX-X)", "windows": "WINDOWS", "mac": "MAC (MINI VMAC)",
                "win16": "WINDOWS 3.1 (WINEVDM)", "cpc": "AMSTRAD CPC (CAPRICE32)",
                "url": "BROWSER"}.get(
            g["type"].lower(), g["type"].upper())
        lines = []
        if g.get("year"):
            lines.append(f"YEAR ..... {g['year']}")
        if g.get("genre"):
            lines.append(f"GENRE .... {g['genre']}")
        lines.append(f"RUNS ON .. {kind}")
        if g["type"].lower() in ("dos", "windows", "win16"):
            lines.append(f"EVIDENCE . {g.get('exe') or '(not found)'}")
        k = g["type"].lower()
        if k == "dos":
            sf = state_file(g)
            if os.path.isfile(sf):
                ts = datetime.datetime.fromtimestamp(os.path.getmtime(sf)).strftime("%b %d %H:%M")
                lines.append(f"SAVED .... {ts}")
                hint = "RESUME: Capture menu > Load state"
            else:
                lines.append("SAVED .... none yet")
                hint = "SAVE ANYTIME: Capture > Save state"
        elif k == "mac":
            hint = "Progress saves inside the disk image."
        elif k in ("windows", "win16"):
            hint = "Use the game's own save menu."
        elif k == "cpc":
            hint = ""
        else:
            hint = ""
        if g.get("notes"):
            lines.append(g["notes"])
        self.cv.itemconfig(self.d_hint, text=hint)
        self.cv.itemconfig(self.d_title, text=g["name"].upper())
        self.cv.itemconfig(self.d_info, text="\n\n".join(lines))

    def play(self):
        g = self.selected()
        if not g:
            return
        try:
            launch(g)
            remember_last(g)
            self.cv.itemconfig(self.status, text=f"OPENING CASE: {g['name'].upper()} ...")
        except Exception as e:
            messagebox.showerror("Dead end, detective", str(e))


if __name__ == "__main__":
    fam = load_pixel_font()
    App(fam).mainloop()
