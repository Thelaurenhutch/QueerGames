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
  "win16"    Windows 3.x game, runs through winevdm/otvdm (otvdm/ folder).
             "ini": {"file": "X.INI", "section": "X", "values": {"path": "{folder}"}}
             recreates the settings file its installer would have made
  "cpc"      Amstrad CPC, runs in Caprice32. game.json: "disk": "game.dsk", "run": "run\"game"
  "mac"      runs in Mini vMac. game.json needs "disks": ["System.dsk", "Caper.dsk"]
             (disk images in the game folder; vMac.ROM goes in the minivmac folder)
  "url"      opens a link (optional fallback)
"guide": "guide_en.txt" adds an EN GUIDE button. Sections start with "== NAME",
headings with "# ", commands with "> ". A section named WALKTHROUGH gets a spoiler warning.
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
INK      = "#050b18"
NIGHT    = "#0a1830"
SMOKE    = "#1d3a63"
FOG      = "#7fa6cf"
PAPER    = "#e6eef8"
SOFT     = "#b9cfe9"
MAGENTA  = "#d65fe0"
TEAL     = "#4cc8f4"      # neon cyan
RED      = "#e03a3a"
ORANGE   = "#f2a33a"
LAMP     = "#f6c46a"
WINDOW_ON = ("#f6c46a", "#e8743a", "#5fd3f3", "#cfe6f7")
WINDOW_OFF = "#132a4a"
RAIN     = "#6f93c8"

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
            if f.startswith("._"):
                continue    # macOS metadata files left on exFAT drives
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


def write_ini(game, dirs):
    """Recreate settings a Windows 3.x installer would have written (paths follow the drive)."""
    ini = game.get("ini")
    if not ini:
        return
    folder = game["folder"].rstrip("\\/") + "\\"
    body = f"[{ini['section']}]\r\n" + "".join(
        f"{k}={str(v).replace('{folder}', folder)}\r\n" for k, v in ini.get("values", {}).items())
    for d in dirs:
        try:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, ini["file"]), "w", encoding="latin-1") as fh:
                fh.write(body)
        except OSError:
            pass


def cue_to_iso(cue_path, progress=None):
    """Turn a single-track MODE1/2352 .cue/.bin CD into a plain .iso (done once, cached
    next to the .bin). DOSBox-X on Windows reliably mounts plain ISOs."""
    folder = os.path.dirname(cue_path)
    with open(cue_path, encoding="latin-1") as fh:
        lines = [ln.strip() for ln in fh if ln.strip()]
    bin_name = next(ln.split('"')[1] for ln in lines if ln.upper().startswith("FILE"))
    modes = [ln.split()[-1].upper() for ln in lines if ln.upper().startswith("TRACK")]
    if len(modes) != 1 or modes[0] not in ("MODE1/2352", "MODE1/2048"):
        return cue_path                        # multi-track / audio: leave as is
    src = os.path.join(folder, bin_name)
    iso = os.path.splitext(src)[0] + ".iso"
    if modes[0] == "MODE1/2048":
        return src
    if os.path.isfile(iso) and os.path.getsize(iso) == os.path.getsize(src) // 2352 * 2048:
        return iso
    tmp = iso + ".part"
    total = os.path.getsize(src) // 2352
    with open(src, "rb") as fi, open(tmp, "wb") as fo:
        done = 0
        while True:
            chunk = fi.read(2352 * 512)
            if not chunk:
                break
            fo.write(b"".join(chunk[i + 16:i + 16 + 2048] for i in range(0, len(chunk), 2352)))
            done += len(chunk) // 2352
            if progress:
                progress(done * 100 // max(total, 1))
    os.replace(tmp, iso)
    return iso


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


def launch(game, progress=None):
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
        write_ini(game, [os.path.join(os.path.dirname(otvdm), "WINDOWS"),
                         os.path.join(os.path.dirname(exe_path), "WINDOWS"),
                         os.path.dirname(exe_path)])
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
        extra.setdefault("dos", {}).setdefault("automount", "false")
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
        cd = os.path.join(folder, game["cd"])
        if cd.lower().endswith(".cue"):
            cd = cue_to_iso(cd, progress)
        cmd += ["-c", f'imgmount d "{cd}" -t iso']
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
    "H": "#15151d", "B": RED, "h": "#2a1e2c", "s": "#d9a88a",
    "L": MAGENTA, "c": "#e6eef8", "C": "#2d313f", "g": "#1a1d29", "b": "#0b0c12",
}


class App(tk.Tk):
    def __init__(self, family):
        super().__init__()
        self.title("CASE FILES")
        self.configure(bg=INK)
        self.resizable(False, False)
        self.geometry(f"{W}x{H}")

        self.pix = family if family in tkfont.families(self) else None
        self._fonts = {}

        self.games = load_games()
        self.shown = []
        self.rng = random.Random()

        self.cv = tk.Canvas(self, width=W, height=H, bg=INK, highlightthickness=0)
        self.cv.pack()

        self.draw_city()
        self.draw_lamp_and_detective()
        self.make_rain()
        self.draw_railing()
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

    # ------------------------------------------------ fonts
    def f(self, size):
        """Font in whole pixels (negative size). The pixel font is only crisp at 8/16/24/32 px."""
        return (self.pix, -size) if self.pix else ("Courier New", -(size + 4), "bold")

    def font(self, size):
        if size not in self._fonts:
            fam, px, *rest = self.f(size)
            self._fonts[size] = tkfont.Font(self, family=fam, size=px,
                                            weight="bold" if "bold" in rest else "normal")
        return self._fonts[size]

    def fit_size(self, text, width, sizes=(16, 8)):
        for sz in sizes:
            if self.font(sz).measure(text) <= width:
                return sz
        return sizes[-1]

    def wrap(self, text, size, width):
        fnt, out, line = self.font(size), [], ""
        for word in str(text).split():
            trial = f"{line} {word}".strip()
            if fnt.measure(trial) <= width or not line:
                line = trial
            else:
                out.append(line)
                line = word
        if line:
            out.append(line)
        return out

    # ------------------------------------------------ scene
    def draw_city(self):
        cv = self.cv
        bands = ["#06101f", "#091729", "#0c1e36", "#102743", "#143050", "#18395e"]
        bh = BANNER_H // len(bands)
        for i, c in enumerate(bands):
            cv.create_rectangle(0, i * bh, W, (i + 1) * bh + 1, fill=c, width=0)

        r = random.Random(1969)
        self.windows = []
        # far skyline: tall towers with cyan strip lights
        x = -20
        while x < W:
            bw, top = r.randint(50, 110), r.randint(20, 110)
            cv.create_rectangle(x, top, x + bw, BANNER_H, fill="#11284a", width=0)
            for wy in range(top + 8, BANNER_H - 40, 10):
                if r.random() < 0.18:
                    sx = x + r.randint(4, max(5, bw - 30))
                    cv.create_rectangle(sx, wy, sx + r.randint(10, 26), wy + 2,
                                        fill=r.choice(("#2f6fa8", "#5fd3f3", "#3d82c2")), width=0)
            x += bw + r.randint(0, 8)
        # near row with lit windows
        x = -10
        while x < W:
            bw, top = r.randint(60, 120), r.randint(95, 160)
            cv.create_rectangle(x, top, x + bw, BANNER_H, fill="#0b1c35", width=0)
            for wy in range(top + 10, BANNER_H - 12, 13):
                for wx in range(x + 8, x + bw - 10, 13):
                    lit = r.random() < 0.26
                    col = r.choice(WINDOW_ON) if lit else WINDOW_OFF
                    self.windows.append(cv.create_rectangle(wx, wy, wx + 5, wy + 7,
                                                            fill=col, width=0))
            x += bw + r.randint(2, 10)

        # cyan fog rolling between the buildings
        for i in range(18):
            fx = -40 + i * 60 + r.randint(-15, 15)
            fy = r.randint(168, 196)
            cv.create_oval(fx, fy, fx + r.randint(90, 150), fy + r.randint(28, 46),
                           fill=r.choice(("#2a8cc9", "#3aa7de", "#4cc8f4")),
                           stipple=r.choice(("gray50", "gray25")), outline="")

        # hanging neon sign
        sx0, sy0, sx1, sy1 = 560, 34, 760, 84
        cv.create_line(sx0 + 20, 0, sx0 + 20, sy0, fill="#3b4f6e", width=2)
        cv.create_line(sx1 - 20, 0, sx1 - 20, sy0, fill="#3b4f6e", width=2)
        cv.create_rectangle(sx0 - 6, sy0 - 6, sx1 + 6, sy1 + 6, fill=MAGENTA, stipple="gray12",
                            outline="")
        cv.create_rectangle(sx0, sy0, sx1, sy1, fill="#1a0f2a", outline=MAGENTA, width=3)
        cv.create_rectangle(sx0 + 5, sy0 + 5, sx1 - 5, sy1 - 5, outline="#7a3a86", width=1)
        self.neon = cv.create_text((sx0 + sx1) // 2, (sy0 + sy1) // 2, text="DYKE NOIR",
                                   fill="#f0a8f6", font=self.f(16))

    def draw_lamp_and_detective(self):
        cv = self.cv
        lx = 790
        cv.create_polygon(lx + 10, 92, lx - 60, BANNER_H - 6, lx + 110, BANNER_H - 6,
                          fill=LAMP, stipple="gray12", outline="")
        cv.create_rectangle(lx + 6, 88, lx + 12, BANNER_H - 6, fill="#14243d", width=0)
        cv.create_rectangle(lx - 6, 80, lx + 24, 92, fill="#14243d", width=0)
        cv.create_line(lx - 6, 80, lx + 24, 80, fill=RED, width=1)
        self.bulb = cv.create_rectangle(lx, 92, lx + 18, 96, fill=LAMP, width=0)

        px = 5
        ox, oy = 830, BANNER_H - 6 - len(SPRITE) * px
        for ry, row in enumerate(SPRITE):
            for rx, ch in enumerate(row):
                if ch != ".":
                    cv.create_rectangle(ox + rx * px, oy + ry * px,
                                        ox + rx * px + px, oy + ry * px + px,
                                        fill=SPRITE_COLORS[ch], width=0)
        # red rim light down the coat edge, like the reference
        for ry, row in enumerate(SPRITE):
            if ry < 3 or "C" not in row:
                continue
            last = row.rstrip(".")
            rx = len(last) - 1
            cv.create_rectangle(ox + rx * px + px - 1, oy + ry * px,
                                ox + rx * px + px + 1, oy + ry * px + px, fill=RED, width=0)
        cv.create_rectangle(ox, oy + 3 * px, ox + 13 * px, oy + 3 * px + 1, fill=RED, width=0)
        # cigarette + ember
        cv.create_rectangle(ox + 1 * px, oy + 7 * px, ox + 3 * px, oy + 7 * px + 2,
                            fill="#e6eef8", width=0)
        self.ember = cv.create_rectangle(ox, oy + 7 * px, ox + 3, oy + 7 * px + 3,
                                         fill=ORANGE, width=0)
        self.smoke = [cv.create_rectangle(0, 0, 0, 0, fill=FOG, width=0, stipple="gray50")
                      for _ in range(5)]
        self.smoke_origin = (ox, oy + 7 * px)
        self.smoke_t = 0

    def make_rain(self):
        self.drops = []
        for _ in range(160):
            x, y = self.rng.randint(0, W), self.rng.randint(0, BANNER_H)
            ln = self.rng.randint(6, 16)
            self.drops.append([self.cv.create_line(x, y, x - 1, y + ln, fill=RAIN), x, y, ln])

    def draw_railing(self):
        cv = self.cv
        y0 = BANNER_H - 30
        for x in range(0, W, 70):
            cv.create_rectangle(x, y0, x + 5, BANNER_H - 6, fill="#5d86b8", width=0)
        cv.create_rectangle(0, y0, W, y0 + 4, fill="#7fa6cf", width=0)
        cv.create_rectangle(0, y0 + 12, W, y0 + 15, fill="#5d86b8", width=0)
        cv.create_rectangle(0, BANNER_H - 6, W, BANNER_H, fill="#14243d", width=0)
        cv.create_line(0, BANNER_H, W, BANNER_H, fill=RED, width=2)

    def draw_title(self):
        cv = self.cv
        cv.create_rectangle(20, 22, 520, 120, fill=INK, outline=RED, width=3)
        cv.create_rectangle(26, 28, 514, 114, outline=TEAL, width=1)
        cv.create_text(44, 64, text="CASE FILES", anchor="w", fill="#4a1f55", font=self.f(32))
        cv.create_text(40, 60, text="CASE FILES", anchor="w", fill=MAGENTA, font=self.f(32))
        cv.create_text(42, 100, text="QUEER GAMES 1985-1995  //  FOR ALEXA", anchor="w",
                       fill=TEAL, font=self.f(8))
        cv.create_rectangle(0, BANNER_H + 2, W, BANNER_H + 30, fill=NIGHT, width=0)
        self.tag = cv.create_text(20, BANNER_H + 16, text="", anchor="w", fill=PAPER,
                                  font=self.f(8))
        self.cursor = cv.create_rectangle(0, 0, 0, 0, fill=MAGENTA, width=0)

    # ------------------------------------------------ lower half
    def build_lower(self):
        cv = self.cv
        top = BANNER_H + 42
        bottom = H - 30

        cv.create_text(20, top + 10, text="SEARCH >", anchor="w", fill=TEAL, font=self.f(8))
        self.q = tk.StringVar()
        self.q.trace_add("write", lambda *_: self.refresh())
        ent = tk.Entry(self, textvariable=self.q, bg=NIGHT, fg=PAPER, insertbackground=MAGENTA,
                       relief="flat", font=self.f(8), highlightthickness=1,
                       highlightbackground=SMOKE, highlightcolor=MAGENTA)
        cv.create_window(110, top + 10, window=ent, anchor="w", width=250, height=24)
        ent.focus_set()

        cv.create_rectangle(18, top + 30, 362, bottom, outline=TEAL, width=2)
        st = ttk.Style(self)
        st.theme_use("clam")
        st.layout("Case.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Case.Treeview", background=NIGHT, fieldbackground=NIGHT,
                     foreground=PAPER, rowheight=26, borderwidth=0, font=self.f(8))
        st.map("Case.Treeview", background=[("selected", MAGENTA)],
               foreground=[("selected", INK)])
        self.lb = ttk.Treeview(self, style="Case.Treeview", show="tree", selectmode="browse")
        self.lb.column("#0", width=320)
        cv.create_window(24, top + 36, window=self.lb, anchor="nw", width=332,
                         height=bottom - top - 42)
        self.list_w = 300
        self.lb.bind("<<TreeviewSelect>>", lambda _: self.show_details())
        self.lb.bind("<Double-Button-1>", lambda _: self.play())
        self.bind("<Return>", lambda _: self.play())
        self.bind("<Up>", lambda e: self.move(-1))
        self.bind("<Down>", lambda e: self.move(1))

        # case file panel
        self.panel = (380, top, W - 20, bottom)
        px0, py0, px1, py1 = self.panel
        cv.create_rectangle(px0, py0, px1, py1, fill=NIGHT, outline=RED, width=2)
        cv.create_rectangle(px0, py0, px0 + 140, py0 + 20, fill=RED, width=0)
        cv.create_text(px0 + 10, py0 + 10, text="CASE FILE", anchor="w", fill=PAPER,
                       font=self.f(8))
        self.d_hint = cv.create_text(px0 + 18, py1 - 34, text="", anchor="w", fill=TEAL,
                                     font=self.f(8), width=px1 - px0 - 250)

        bx0, by0, bx1, by1 = px1 - 224, py1 - 54, px1 - 16, py1 - 14
        self.btn = cv.create_rectangle(bx0, by0, bx1, by1, fill=MAGENTA, outline=PAPER, width=2)
        self.btn_t = cv.create_text((bx0 + bx1) // 2, (by0 + by1) // 2, text="> OPEN CASE",
                                    fill=INK, font=self.f(16))
        for item in (self.btn, self.btn_t):
            cv.tag_bind(item, "<Button-1>", lambda _: self.play())
            cv.tag_bind(item, "<Enter>", lambda _: (cv.itemconfig(self.btn, fill=TEAL),
                                                    cv.config(cursor="hand2")))
            cv.tag_bind(item, "<Leave>", lambda _: (cv.itemconfig(self.btn, fill=MAGENTA),
                                                    cv.config(cursor="")))

        gx0, gx1 = bx0 - 176, bx0 - 12
        self.gbtn = cv.create_rectangle(gx0, by0, gx1, by1, fill=TEAL, outline=PAPER, width=2,
                                        state="hidden")
        self.gbtn_t = cv.create_text((gx0 + gx1) // 2, (by0 + by1) // 2, text="EN GUIDE",
                                     fill=INK, font=self.f(16), state="hidden")
        for item in (self.gbtn, self.gbtn_t):
            cv.tag_bind(item, "<Button-1>", lambda _: self.open_guide())
            cv.tag_bind(item, "<Enter>", lambda _: (cv.itemconfig(self.gbtn, fill=ORANGE),
                                                    cv.config(cursor="hand2")))
            cv.tag_bind(item, "<Leave>", lambda _: (cv.itemconfig(self.gbtn, fill=TEAL),
                                                    cv.config(cursor="")))
        self.guide_x0 = gx0

        self.status = cv.create_text(20, H - 14, text="", anchor="w", fill=FOG, font=self.f(8))

    # ------------------------------------------------ animation
    def animate(self):
        for d in self.drops:
            item, x, y, ln = d
            y += 15
            x -= 1
            if y > BANNER_H:
                y = self.rng.randint(-40, 0)
                x = self.rng.randint(0, W + 20)
            d[1], d[2] = x, y
            self.cv.coords(item, x, y, x - 1, y + ln)

        self.smoke_t += 1
        ox, oy = self.smoke_origin
        for i, s in enumerate(self.smoke):
            t = (self.smoke_t + i * 9) % 45
            sx = ox - 4 + int(3 * ((t // 6) % 2)) - t // 8
            sy = oy - t * 2
            size = 2 + t // 15
            self.cv.coords(s, sx, sy, sx + size, sy + size)
        self.cv.itemconfig(self.ember, fill=ORANGE if self.smoke_t % 20 < 14 else "#ffd27a")
        self.after(40, self.animate)

    def flicker(self):
        on = self.rng.random() > 0.12
        self.cv.itemconfig(self.neon, fill="#f0a8f6" if on else "#5a2a66")
        if self.rng.random() < 0.5:
            w = self.rng.choice(self.windows)
            cur = self.cv.itemcget(w, "fill")
            self.cv.itemconfig(w, fill=WINDOW_OFF if cur in WINDOW_ON
                               else self.rng.choice(WINDOW_ON))
        self.after(self.rng.choice((80, 120, 400, 900)), self.flicker)

    def type_tagline(self, n=0):
        text = self.tag_order[self.tag_i % len(self.tag_order)]
        if n == 0:
            self.cv.itemconfig(self.tag, font=self.f(8))
        self.cv.itemconfig(self.tag, text=text[:n])
        x1, y0, x2, y1 = self.cv.bbox(self.tag) or (20, 0, 20, 0)
        self.cv.coords(self.cursor, x2 + 4, BANNER_H + 10, x2 + 11, BANNER_H + 22)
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
                      or term in str(g.get("year", ""))
                      or term in str(g.get("trivia", "")).lower()]
        self.lb.delete(*self.lb.get_children())
        fnt = self.font(8)
        for i, g in enumerate(self.shown):
            name = g["name"]
            while fnt.measure(name) > self.list_w and len(name) > 4:
                name = name[:-2].rstrip() + "."
            self.lb.insert("", "end", iid=str(i), text="  " + name)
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

    def draw_block(self, x, y, lines, size, color, step):
        for ln in lines:
            self.cv.create_text(x, y, text=ln, anchor="nw", fill=color, font=self.f(size),
                                tags="detail")
            y += step
        return y

    def show_details(self):
        cv = self.cv
        cv.delete("detail")
        px0, py0, px1, py1 = self.panel
        x, width = px0 + 18, px1 - px0 - 36
        limit = py1 - 62          # keep clear of hint + button
        g = self.selected()
        if not g:
            cv.itemconfig(self.d_hint, text="")
            for item in (self.gbtn, self.gbtn_t):
                cv.itemconfig(item, state="hidden")
            title = "NO SUSPECTS" if not self.games else "NO MATCH"
            cv.create_text(x, py0 + 38, text=title, anchor="nw", fill=MAGENTA,
                           font=self.f(16), tags="detail")
            if not self.games:
                self.draw_block(x, py0 + 66, self.wrap(f"Put each game in its own folder in: {GAMES_DIR}", 7, width),
                                7, PAPER, 14)
            return

        kind = {"dos": "DOS (DOSBOX-X)", "windows": "WINDOWS", "mac": "MAC (MINI VMAC)",
                "win16": "WINDOWS 3.1", "cpc": "AMSTRAD CPC",
                "url": "BROWSER"}.get(g["type"].lower(), g["type"].upper())
        fields = []
        if g.get("year"):
            fields.append(("YEAR", str(g["year"])))
        if g.get("genre"):
            fields.append(("GENRE", g["genre"]))
        fields.append(("RUNS ON", kind))
        k = g["type"].lower()
        hint = ""
        if k == "dos":
            sf = state_file(g)
            if os.path.isfile(sf):
                ts = datetime.datetime.fromtimestamp(os.path.getmtime(sf)).strftime("%b %d %H:%M")
                fields.append(("SAVED", ts))
                hint = "RESUME: Capture menu > Load state"
            else:
                fields.append(("SAVED", "none yet"))
                hint = "SAVE ANYTIME: Capture > Save state"
        elif k == "mac":
            hint = "Progress saves inside the disk image."
        elif k in ("windows", "win16"):
            hint = "Use the game's own save menu."
        has_guide = bool(g.get("guide")) and os.path.isfile(os.path.join(g["folder"], g["guide"]))
        for item in (self.gbtn, self.gbtn_t):
            cv.itemconfig(item, state="normal" if has_guide else "hidden")
        if has_guide and not hint:
            hint = ""
        cv.itemconfig(self.d_hint, text=hint)

        tsize = self.fit_size(g["name"].upper(), width, (16, 8))
        y = py0 + 38
        cv.create_text(x, y, text=g["name"].upper(), anchor="nw", fill=MAGENTA,
                       font=self.f(tsize), tags="detail")
        y += 26

        # pick the largest text size where everything fits above the button
        for size, step in ((8, 16), (8, 13), (8, 11)):
            notes = self.wrap(g.get("notes", ""), size, width) if g.get("notes") else []
            trivia = self.wrap(g.get("trivia", ""), size, width) if g.get("trivia") else []
            need = len(fields) * step + (len(notes) * step + 6 if notes else 0) \
                + ((len(trivia) + 1) * step + 10 if trivia else 0)
            if y + need <= limit:
                break

        for label, val in fields:
            cv.create_text(x, y, text=f"{label:<8}", anchor="nw", fill=FOG,
                           font=self.f(size), tags="detail")
            cv.create_text(x + self.font(size).measure("M" * 9), y, text=val, anchor="nw",
                           fill=PAPER, font=self.f(size), tags="detail")
            y += step
        if notes:
            y = self.draw_block(x, y + 6, notes, size, SOFT, step)
        if trivia:
            y += 10
            cv.create_text(x, y, text="WHY IT MATTERS", anchor="nw", fill=ORANGE,
                           font=self.f(size), tags="detail")
            self.draw_block(x, y + step, trivia, size, PAPER, step)

    def open_guide(self):
        g = self.selected()
        if not g or not g.get("guide"):
            return
        path = os.path.join(g["folder"], g["guide"])
        try:
            with open(path, encoding="utf-8") as fh:
                raw = fh.read()
        except OSError as e:
            messagebox.showerror("No guide", str(e))
            return
        sections, cur = [], None
        for line in raw.splitlines():
            if line.startswith("== "):
                cur = [line[3:].strip(), []]
                sections.append(cur)
            elif cur is not None:
                cur[1].append(line)
        if not sections:
            sections = [["GUIDE", raw.splitlines()]]

        win = tk.Toplevel(self)
        win.title(f"English guide - {g['name']}")
        win.configure(bg=INK)
        win.geometry("820x600")
        win.minsize(600, 400)

        bar = tk.Frame(win, bg=INK)
        bar.pack(fill="x", padx=12, pady=(12, 6))
        body = tk.Frame(win, bg=NIGHT, highlightthickness=2, highlightbackground=RED)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        txt = tk.Text(body, bg=NIGHT, fg=PAPER, font=self.f(8), wrap="word", relief="flat",
                      padx=16, pady=14, spacing1=4, spacing2=5, spacing3=4, insertwidth=0,
                      highlightthickness=0, cursor="arrow")
        sb = tk.Scrollbar(body, command=txt.yview, bg=SMOKE, troughcolor=NIGHT,
                          activebackground=TEAL, relief="flat", width=14)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_configure("h", foreground=MAGENTA, font=self.f(16), spacing1=12, spacing3=6)
        txt.tag_configure("cmd", foreground=TEAL, lmargin1=24, lmargin2=24)
        txt.tag_configure("warn", foreground=ORANGE)
        txt.bind("<MouseWheel>", lambda e: txt.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        tabs = []

        def show(i):
            for j, (lbl, name) in enumerate(tabs):
                lbl.configure(bg=MAGENTA if j == i else NIGHT, fg=INK if j == i else PAPER)
            title, lines = sections[i]
            txt.configure(state="normal")
            txt.delete("1.0", "end")
            if "WALKTHROUGH" in title.upper():
                txt.insert("end", "SPOILERS BELOW - the full solution.\n\n", "warn")
            for ln in lines:
                if ln.startswith("# "):
                    txt.insert("end", ln[2:] + "\n", "h")
                elif ln.startswith("> "):
                    txt.insert("end", ln[2:] + "\n", "cmd")
                else:
                    txt.insert("end", ln + "\n")
            txt.configure(state="disabled")
            txt.yview_moveto(0)

        for i, (title, _) in enumerate(sections):
            lbl = tk.Label(bar, text=f" {title} ", font=self.f(8), bg=NIGHT, fg=PAPER,
                           padx=8, pady=6, cursor="hand2", highlightthickness=1,
                           highlightbackground=TEAL)
            lbl.pack(side="left", padx=(0, 6))
            lbl.bind("<Button-1>", lambda _e, i=i: show(i))
            tabs.append((lbl, title))
        show(0)
        win.bind("<Escape>", lambda _e: win.destroy())
        win.focus_set()

    def play(self):
        g = self.selected()
        if not g or getattr(self, "busy", False):
            return
        self.busy = True
        self.cv.itemconfig(self.status, text=f"OPENING CASE: {g['name'].upper()} ...")

        def progress(pct):
            self.after(0, lambda: self.cv.itemconfig(
                self.status, text=f"PREPARING CD IMAGE (FIRST TIME ONLY): {pct}%"))

        def work():
            err = None
            try:
                launch(g, progress)
                remember_last(g)
            except Exception as e:
                err = str(e)

            def done():
                self.busy = False
                if err:
                    messagebox.showerror("Dead end, detective", err)
                else:
                    self.cv.itemconfig(self.status, text=f"CASE OPENED: {g['name'].upper()}")
            self.after(0, done)

        import threading
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    fam = load_pixel_font()
    App(fam).mainloop()
