import math
import os
import sys
import struct
import random
import time

try:
    import numpy as np
except ImportError:
    sys.exit("MINI DOOM HD needs numpy.  Install it with:  pip install numpy")
import pygame

# MINI DOOM HD - E1M1: HELL KEEP  (fast build for phones / Pydroid 3)
# Textured floors and ceilings, high-resolution wall textures, dynamic torch
# and fireball lighting, distance fog and smooth anti-aliased sprites.
# The 3D view adapts its internal resolution to keep the game smooth.
#
# Touch controls (mouse also works for testing on a PC):
#   LEFT/RIGHT turn, UP/DOWN walk, FIRE shoots, MAP toggles the minimap.

pygame.init()

# ---------------------------------------------------------------- sound
try:
    if pygame.mixer.get_init() != (22050, -16, 1):   # pygame.init() may have opened it as 44100 stereo
        pygame.mixer.quit()
        pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
    AUDIO_OK = pygame.mixer.get_init() == (22050, -16, 1)
except pygame.error:
    AUDIO_OK = False


def make_sound(kind):
    if not AUDIO_OK:
        return None
    rate = 22050
    dur = {"shot": 0.30, "hurt": 0.16, "pickup": 0.12, "fireball": 0.35,
           "death": 0.45, "ambient": 1.0, "shotgun": 0.55, "mini": 0.08}[kind]
    buf = bytearray()
    for i in range(int(rate * dur)):
        t = i / rate
        if kind == "shot":
            env = math.exp(-t * 16)
            v = (random.random() * 2 - 1) * env * 21000
            v += math.sin(2 * math.pi * (80 - 50 * t) * t) * env * 9000
        elif kind == "hurt":
            env = math.exp(-t * 15)
            v = math.sin(2 * math.pi * (115 - 55 * t) * t) * env * 15000
        elif kind == "pickup":
            env = math.exp(-t * 18)
            v = math.sin(2 * math.pi * (520 + 900 * t) * t) * env * 9000
        elif kind == "fireball":
            env = math.exp(-t * 6) * min(1.0, t * 30)
            v = (random.random() * 2 - 1) * env * 8000 * (0.5 + 0.5 * math.sin(2 * math.pi * 30 * t))
            v += math.sin(2 * math.pi * (160 - 100 * t) * t) * env * 6000
        elif kind == "death":
            env = math.exp(-t * 7)
            v = (random.random() * 2 - 1) * env * 10000 * (0.5 + 0.5 * math.sin(2 * math.pi * 18 * t))
            v += math.sin(2 * math.pi * (70 - 40 * t) * t) * env * 14000
        elif kind == "shotgun":
            env = math.exp(-t * 8) * min(1.0, t * 400)
            v = (random.random() * 2 - 1) * env * 26000
            v += math.sin(2 * math.pi * (70 - 45 * t) * t) * env * 16000
        elif kind == "mini":
            env = math.exp(-t * 48)
            v = (random.random() * 2 - 1) * env * 15000
            v += math.sin(2 * math.pi * 150 * t) * env * 7000
        else:  # ambient: low hellish drone that loops seamlessly (integer Hz)
            v = (math.sin(2 * math.pi * 37 * t) * 2600 +
                 math.sin(2 * math.pi * 55 * t) * 1200 +
                 math.sin(2 * math.pi * 3 * t) * math.sin(2 * math.pi * 91 * t) * 700)
        buf.extend(struct.pack("<h", max(-32767, min(32767, int(v)))))
    return pygame.mixer.Sound(buffer=bytes(buf))


shot_sound = make_sound("shot")
hurt_sound = make_sound("hurt")
pickup_sound = make_sound("pickup")
fireball_sound = make_sound("fireball")
death_sound = make_sound("death")
shotgun_sound = make_sound("shotgun")
mini_sound = make_sound("mini")
if mini_sound:
    mini_sound.set_volume(0.55)
ambient_sound = make_sound("ambient")


def play(snd):
    if snd:
        snd.play()


# ---------------------------------------------------------------- save file + settings
import json
import tempfile


def _save_path():
    cands = []
    f = globals().get("__file__")
    if f:
        cands.append(os.path.dirname(os.path.abspath(f)))
    cands += [os.path.expanduser("~"), tempfile.gettempdir()]
    for d in cands:
        try:
            p = os.path.join(d, "minidoom_save.json")
            with open(p, "a"):
                pass
            return p
        except Exception:
            continue
    return None


SAVE_PATH = _save_path()
DEFAULT_SETTINGS = {"sfx": 0.8, "music": 0.7, "gfx": "auto", "fps": False, "res": "auto",
                    "fixed": False, "sens": 0.5, "layout": {}}
STORE = {"settings": dict(DEFAULT_SETTINGS), "game": {}}
try:
    if SAVE_PATH and os.path.getsize(SAVE_PATH) > 0:
        with open(SAVE_PATH, "r", encoding="utf-8") as _f:
            _d = json.load(_f)
        if isinstance(_d, dict):
            if isinstance(_d.get("settings"), dict):
                STORE["settings"].update(_d["settings"])
            if isinstance(_d.get("game"), dict):
                STORE["game"] = _d["game"]
except Exception:
    pass
SET = STORE["settings"]


def write_store():
    if not SAVE_PATH:
        return
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            json.dump(STORE, f)
    except Exception:
        pass


# ---------------------------------------------------------------- extra sounds (numpy)
SR = 22050


def _np_sound(a, peak=0.9):
    if not AUDIO_OK:
        return None
    try:
        a = np.asarray(a, dtype=np.float64)
        m = float(np.max(np.abs(a))) or 1.0
        return pygame.mixer.Sound(buffer=(a / m * peak * 32767).astype("<i2").tobytes())
    except Exception:
        return None


def make_monster_death(kind):
    dur = {"imp": 0.6, "brute": 0.9, "wraith": 1.0, "spitter": 0.75, "boss": 2.6, "boss2": 3.4}[kind]
    n = int(SR * dur)
    t = np.arange(n) / SR
    nz = np.random.uniform(-1, 1, n)
    two = 2 * np.pi

    def osc(f):
        return np.sin(two * np.cumsum(f) / SR)
    if kind == "imp":            # shrill screech that falls away
        f = 1100 - 800 * t / dur
        a = osc(f) * np.exp(-t * 4.5) * (1 + 0.6 * np.sin(two * 40 * t)) + 0.3 * nz * np.exp(-t * 10)
    elif kind == "brute":        # deep growl
        f = 120 - 60 * t / dur
        a = (osc(f) + 0.6 * osc(2 * f) + 0.35 * osc(3 * f)) * np.exp(-t * 2.6) * (1 + 0.5 * np.sin(two * 22 * t))
        a += 0.25 * nz * np.exp(-t * 6)
    elif kind == "wraith":       # ghostly wail
        f = 760 - 520 * t / dur + 70 * np.sin(two * 6.5 * t)
        a = (osc(f) + 0.4 * osc(f * 1.5)) * np.sin(np.pi * np.minimum(1, t / dur * 1.2)) * np.exp(-t * 1.6)
        a += 0.12 * nz * np.exp(-t * 3)
    elif kind == "spitter":      # wet gurgle
        f = 200 + 70 * np.sin(two * 15 * t) - 80 * t / dur
        a = osc(f) * (0.55 + 0.45 * nz) * np.exp(-t * 3.2) + 0.2 * nz * np.exp(-t * 7)
    else:                        # boss: long roar and a boom
        f = 85 - 45 * t / dur
        a = (osc(f) + 0.7 * osc(2 * f) + 0.5 * osc(3 * f) + 0.3 * osc(5 * f)) * np.exp(-t * 1.1)
        a *= 1 + 0.4 * np.sin(two * 9 * t)
        a += np.sin(two * 42 * t) * np.exp(-t * 2.5) * 1.6 + 0.5 * nz * np.exp(-t * 4)
    a[:40] *= np.linspace(0, 1, 40)
    a[-200:] *= np.linspace(1, 0, 200)
    return _np_sound(a)


def make_menu_theme():
    """12 second seamless loop: low drone, slow pad and the 'Dawn Bell' motif."""
    D = 12
    n = SR * D
    t = np.arange(n) / SR
    two = 2 * np.pi

    def cyc(f):
        return round(f * D) / D          # whole cycles per loop = no click at the seam
    out = np.zeros(n)
    for f, a in ((55, .5), (82.5, .25), (110, .12)):
        out += a * np.sin(two * cyc(f) * t)
    swell = 0.5 + 0.5 * np.sin(two * t / D * 2)
    for f in (110, 130.81, 164.81, 220):
        out += 0.10 * swell * np.sin(two * cyc(f) * t)
    motif = [(0, 440), (2, 523.25), (4, 659.25), (6, 587.33), (8, 523.25), (9.5, 440)]
    for t0, f in motif:
        tt = (t - t0) % D
        for i, (ratio, amp) in enumerate(((1, 1), (2, .5), (2.76, .35), (5.4, .2), (8.93, .1))):
            out += 0.16 * amp * np.sin(two * f * ratio * tt) * np.exp(-tt * (1.3 + 0.9 * i)) * (1 - np.exp(-tt * 300))
    return _np_sound(out, 0.8)


def make_click():
    t = np.arange(int(SR * 0.07)) / SR
    return _np_sound(np.sin(2 * np.pi * (900 + 600 * t / 0.07) * t) * np.exp(-t * 55), 0.7)


click_sound = make_click()


def make_gold_shot():
    t = np.arange(int(SR * 0.22)) / SR
    nz = np.random.uniform(-1, 1, len(t))
    a = nz * np.exp(-t * 60) + 0.7 * np.sin(2 * np.pi * (1500 - 900 * t) * t) * np.exp(-t * 18) \
        + 0.25 * np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 9)
    return _np_sound(a)


def make_flame():
    n = int(SR * 0.16)
    t = np.arange(n) / SR
    nz = np.random.uniform(-1, 1, n)
    low = np.convolve(nz, np.ones(12) / 12, mode="same")
    return _np_sound((low * 3 + nz * 0.35) * np.minimum(1, t * 60) * np.exp(-t * 5), 0.8)


def make_chime():
    t = np.arange(int(SR * 1.5)) / SR
    a = np.zeros(len(t))
    for i, f in enumerate((660, 880, 1320)):
        tt = np.maximum(0, t - i * 0.18)
        env = (t >= i * 0.18) * np.exp(-tt * 3)
        a += env * (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 3))
    return _np_sound(a, 0.8)


gold_sound = make_gold_shot()
flame_sound = make_flame()
chime_sound = make_chime()
menu_music = make_menu_theme()
DEATH_SOUNDS = {k: make_monster_death(k) for k in ("imp", "brute", "wraith", "spitter", "boss", "boss2")}

SFX_LIST = [(shot_sound, 1.0), (hurt_sound, 1.0), (pickup_sound, 1.0), (fireball_sound, 1.0),
            (death_sound, 1.0), (shotgun_sound, 1.0), (mini_sound, 0.55), (click_sound, 0.8)]
SFX_LIST += [(v, 1.0) for v in DEATH_SOUNDS.values()]
SFX_LIST += [(gold_sound, 0.8), (flame_sound, 0.7), (chime_sound, 0.8)]
MUSIC_LIST = {"ambient": (ambient_sound, 0.22), "menu": (menu_music, 0.55)}
music_cur = None


def apply_volumes():
    for snd, base in SFX_LIST:
        if snd:
            snd.set_volume(max(0.0, min(1.0, base * SET["sfx"])))
    for snd, base in MUSIC_LIST.values():
        if snd:
            snd.set_volume(max(0.0, min(1.0, base * SET["music"] * 1.4)))


def set_music(mode):
    global music_cur
    if mode == music_cur or not AUDIO_OK:
        return
    music_cur = mode
    for k, (snd, _b) in MUSIC_LIST.items():
        if snd and k != mode:
            snd.fadeout(400)
    snd = MUSIC_LIST[mode][0]
    if snd:
        snd.play(loops=-1, fade_ms=500)


apply_volumes()


# ---------------------------------------------------------------- display
RENDER_W, RENDER_H = 640, 400   # base size of the 3D view (times SCALE)
SCALE_MIN, SCALE_MAX, SCALE_START = 0.2, 0.4, 0.3   # lower internal resolution = faster; it is smoothed when shown
LW, LH = 480, 300            # logical UI space (button layout, HUD)
W, H = LW, LH
screen = pygame.display.set_mode((0, 0))          # real full screen
SW, SH = screen.get_size()
FIT = min(SW / LW, SH / LH)
OUT_W, OUT_H = int(LW * FIT) // 2 * 2, int(LH * FIT) // 2 * 2
OUT_X, OUT_Y = (SW - OUT_W) // 2, (SH - OUT_H) // 2
DISPLAY_W, DISPLAY_H = OUT_W, OUT_H   # UI, text and weapon are drawn at the real screen resolution
U = OUT_W / LW                        # UI scale: logical units -> screen pixels
window = pygame.Surface((OUT_W, OUT_H))
mid_buf = pygame.Surface((OUT_W // 2, OUT_H // 2))   # smooth 3D view, then an exact 2x blow-up
big_buf = None
screen.fill((0, 0, 0))
pygame.display.set_caption("MINI DOOM HD - Hell Keep")
clock = pygame.time.Clock()

FOV = math.radians(70)
MOVE, TURN = 3.0, 2.0
PLAYER_R, ENEMY_R = 0.2, 0.25
MAX_DIST = 24.0

# 0 = floor, 1 = stone brick, 2 = hell flesh + skull, 3 = tech panel
# LEVELS-BEGIN
LEVELS = [
    {   # ------------------------------------------------ level 1
        "name": "E1M1 - HELL KEEP",
        "map": [
            "121111211112111",
            "100000000000001",
            "103300030220301",
            "100000000000001",
            "100022000220001",
            "100000000000001",
            "103000330003301",
            "100000000000001",
            "100220000022001",
            "100000000000001",
            "121111211112111",
        ],
        "start": (2.5, 1.7, 0.0),
        "enemies": [(7.5, 1.5, "imp"), (11.5, 3.5, "imp"), (6.5, 7.5, "imp"), (4.5, 5.5, "imp"),
                    (8.5, 8.5, "imp"), (12.5, 9.5, "brute"), (13.5, 5.5, "brute")],
        "pickups": [(1.5, 1.5, "ammo"), (3.5, 3.5, "ammo"), (5.5, 9.5, "ammo"), (9.5, 5.5, "ammo"),
                    (10.0, 1.5, "health"), (1.5, 7.5, "health"), (7.5, 7.5, "health"), (9.5, 9.5, "health")],
        "decor": [(4.5, 1.2, "torch"), (9.0, 1.2, "torch"), (12.0, 1.2, "torch"), (1.3, 5.0, "torch"),
                  (13.7, 7.0, "torch"), (3.0, 9.8, "torch"), (7.5, 9.8, "torch"), (11.0, 9.8, "torch"),
                  (6.0, 3.4, "pike"), (10.5, 5.5, "pike"), (2.5, 7.5, "pike"), (12.5, 3.0, "pike"),
                  (5.5, 5.5, "pool"), (9.5, 7.5, "pool"), (3.5, 1.7, "pool"), (8.0, 9.0, "pool")],
    },
    {   # ------------------------------------------------ level 2
        "name": "E1M2 - BONE CRYPT",
        "map": [
            "12111121111211121",
            "10000000100000001",
            "10333000100033301",
            "10000000000000001",
            "10022000330002201",
            "10000000000000001",
            "13000200000200031",
            "10000000000000001",
            "10022000330002201",
            "10000000000000001",
            "10333000100033301",
            "10000000100000001",
            "12111121111211121",
        ],
        "start": (1.5, 1.5, 0.3),
        "enemies": [(5.5, 3.5, "imp"), (11.5, 3.5, "imp"), (4.5, 7.5, "imp"), (12.5, 7.5, "imp"),
                    (8.5, 5.5, "imp"), (8.5, 9.5, "imp"), (14.5, 11.5, "brute"), (14.5, 5.5, "brute")],
        "pickups": [(1.5, 5.5, "ammo"), (15.5, 5.5, "ammo"), (8.5, 3.5, "ammo"), (5.5, 11.5, "ammo"),
                    (11.5, 11.5, "ammo"), (1.5, 11.5, "health"), (15.5, 11.5, "health"),
                    (8.5, 7.5, "health"), (15.5, 1.5, "health")],
        "decor": [(4.0, 1.2, "torch"), (13.0, 1.2, "torch"), (2.0, 7.0, "torch"), (15.0, 7.0, "torch"),
                  (4.0, 11.8, "torch"), (13.0, 11.8, "torch"), (8.5, 6.0, "torch"),
                  (6.0, 5.5, "pike"), (11.0, 5.5, "pike"), (4.5, 9.5, "pike"), (12.5, 9.5, "pike"),
                  (6.0, 7.5, "pool"), (10.5, 3.5, "pool"), (5.0, 11.0, "pool"), (12.0, 9.0, "pool")],
    },
    {   # ------------------------------------------------ level 3
        "name": "E1M3 - GATES OF HELL",
        "map": [
            "1211121112111211121",
            "1000000000000000001",
            "1030003000300030001",
            "1000000000000000001",
            "1002200000000022001",
            "1000000000000000001",
            "1030003300033000301",
            "1000000000000000001",
            "1002200000000022001",
            "1000000000000000001",
            "1030003000300030001",
            "1000000000000000001",
            "1211121112111211121",
        ],
        "start": (9.5, 11.5, -1.5708),
        "enemies": [(3.5, 3.5, "imp"), (15.5, 3.5, "imp"), (3.5, 9.5, "imp"), (15.5, 9.5, "imp"),
                    (9.5, 5.5, "imp"), (6.5, 1.5, "imp"), (12.5, 1.5, "imp"),
                    (9.5, 1.5, "brute"), (4.5, 6.5, "brute"), (14.5, 6.5, "brute")],
        "pickups": [(1.5, 3.5, "ammo"), (17.5, 3.5, "ammo"), (1.5, 9.5, "ammo"), (17.5, 9.5, "ammo"),
                    (9.5, 7.5, "ammo"), (5.5, 11.5, "ammo"), (1.5, 1.5, "health"), (17.5, 1.5, "health"),
                    (1.5, 11.5, "health"), (17.5, 11.5, "health"), (9.5, 9.5, "health"), (9.5, 3.5, "health")],
        "decor": [(6.0, 1.2, "torch"), (13.0, 1.2, "torch"), (1.3, 4.5, "torch"), (17.7, 4.5, "torch"),
                  (1.3, 8.5, "torch"), (17.7, 8.5, "torch"), (6.0, 11.8, "torch"), (13.0, 11.8, "torch"),
                  (7.5, 3.5, "pike"), (11.5, 3.5, "pike"), (7.5, 9.5, "pike"), (11.5, 9.5, "pike"),
                  (9.5, 6.0, "pike"), (5.5, 5.0, "pool"), (13.5, 5.0, "pool"), (5.5, 8.0, "pool"),
                  (13.5, 8.0, "pool"), (9.5, 10.5, "pool")],
    },
]


def build_map(w, h, plain=(), mirrored=(), theme=(1, 2)):
    """Builds a bordered room. Ops are (kind, x0, y0, x1, y1, tex): kind 'wall' fills, 'open' carves.
    `mirrored` ops are also reflected left/right and up/down (symmetric layouts)."""
    g = [[0] * w for _ in range(h)]
    for x in range(w):
        g[0][x] = g[h - 1][x] = theme[1] if x % 5 == 2 else theme[0]
    for y in range(h):
        g[y][0] = g[y][w - 1] = theme[1] if y % 5 == 2 else theme[0]

    def apply(op):
        kind, x0, y0, x1, y1, t = op
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if 0 < x < w - 1 and 0 < y < h - 1:
                    g[y][x] = t if kind == "wall" else 0

    for op in plain:
        apply(op)
    for kind, x0, y0, x1, y1, t in mirrored:
        apply((kind, x0, y0, x1, y1, t))
        apply((kind, w - 1 - x1, y0, w - 1 - x0, y1, t))
        apply((kind, x0, h - 1 - y1, x1, h - 1 - y0, t))
        apply((kind, w - 1 - x1, h - 1 - y1, w - 1 - x0, h - 1 - y0, t))
    return ["".join(str(c) for c in row) for row in g]


LEVELS.extend([
    {   # ------------------------------------------------ level 4
        "name": "E1M4 - FLESH PITS",
        "map": build_map(21, 13, mirrored=[("wall", 3, 3, 5, 3, 2), ("wall", 3, 3, 3, 5, 2), ("wall", 8, 2, 8, 4, 1)],
                         plain=[("wall", 9, 5, 11, 7, 3)], theme=(1, 2)),
        "start": (2.5, 6.5, 0.0),
        "spawn": {"imp": 5, "wraith": 3, "brute": 1},
        "ammo": 8, "health": 5, "torch": 8, "pike": 4, "pool": 5,
    },
    {   # ------------------------------------------------ level 5
        "name": "E1M5 - ACID WELL",
        "map": build_map(21, 15, mirrored=[("wall", 2, 2, 3, 3, 2)],
                         plain=[("wall", 6, 4, 14, 4, 3), ("wall", 6, 10, 14, 10, 3), ("wall", 6, 4, 6, 10, 3),
                                ("wall", 14, 4, 14, 10, 3), ("open", 10, 10, 10, 10, 0), ("open", 10, 4, 10, 4, 0)],
                         theme=(3, 2)),
        "start": (10.5, 13.5, -1.5708),
        "spawn": {"imp": 4, "spitter": 3, "wraith": 2},
        "ammo": 8, "health": 5, "torch": 8, "pike": 3, "pool": 4,
    },
    {   # ------------------------------------------------ level 6
        "name": "E1M6 - IRON CATHEDRAL",
        "map": build_map(23, 15, mirrored=[("wall", 4, 3, 4, 3, 3), ("wall", 8, 3, 8, 3, 3), ("wall", 4, 5, 4, 5, 3),
                                           ("wall", 8, 5, 8, 5, 3), ("wall", 1, 6, 4, 6, 1)],
                         plain=[("wall", 10, 6, 12, 8, 2)], theme=(1, 3)),
        "start": (11.5, 13.5, -1.5708),
        "spawn": {"brute": 3, "wraith": 4, "spitter": 2, "imp": 3},
        "ammo": 9, "health": 5, "torch": 10, "pike": 6, "pool": 3,
    },
    {   # ------------------------------------------------ level 7
        "name": "E1M7 - SCREAM HALLS",
        "map": build_map(25, 13, plain=[],
                         mirrored=[("wall", 6, 1, 6, 5, 3), ("wall", 6, 7, 6, 11, 3),
                                   ("wall", 12, 1, 12, 4, 2), ("wall", 12, 8, 12, 11, 2), ("wall", 9, 6, 9, 6, 1)],
                         theme=(2, 1)),
        "start": (1.5, 6.5, 0.0),
        "spawn": {"wraith": 7, "imp": 5, "spitter": 3},
        "ammo": 9, "health": 5, "torch": 10, "pike": 4, "pool": 4,
    },
    {   # ------------------------------------------------ level 8
        "name": "E1M8 - BLOOD FOUNDRY",
        "map": build_map(23, 15, mirrored=[("wall", 5, 1, 5, 3, 3), ("wall", 1, 5, 3, 5, 3), ("wall", 8, 3, 8, 3, 2)],
                         plain=[("wall", 9, 6, 13, 8, 2)], theme=(3, 2)),
        "start": (11.5, 13.5, -1.5708),
        "spawn": {"brute": 4, "spitter": 4, "wraith": 4, "imp": 4},
        "ammo": 10, "health": 6, "torch": 10, "pike": 5, "pool": 5,
    },
    {   # ------------------------------------------------ level 9
        "name": "E1M9 - THE BLACK STAIRS",
        "map": build_map(25, 15, mirrored=[("wall", 4, 3, 8, 3, 3), ("wall", 8, 3, 8, 5, 3)],
                         plain=[("wall", 10, 7, 14, 7, 2), ("wall", 12, 5, 12, 9, 2)], theme=(1, 2)),
        "start": (12.5, 13.5, -1.5708),
        "spawn": {"imp": 6, "brute": 4, "wraith": 6, "spitter": 4},
        "ammo": 12, "health": 6, "torch": 12, "pike": 6, "pool": 5,
    },
    {   # ------------------------------------------------ level 10 : BOSS
        "name": "E1M10 - THRONE OF THE HOLLOW KING",
        "map": build_map(25, 17, mirrored=[("wall", 5, 4, 6, 5, 3), ("wall", 9, 7, 9, 7, 2)], theme=(2, 3)),
        "start": (12.5, 14.5, -1.5708),
        "boss": (12.5, 3.5),
        "spawn": {"imp": 2},
        "extra": ["wraith", "spitter", "imp"],
        "intro": "THE HOLLOW KING AWAITS. FIND A BIG GUN FIRST!",
        "ammo": 7, "health": 4, "torch": 14, "pike": 0, "pool": 6,
    },
])
LEVELS.extend([
    {   # ------------------------------------------------ level 11
        "name": "E2M1 - ASH STAIRS",
        "map": build_map(25, 15, mirrored=[("wall", 4, 3, 8, 3, 2), ("wall", 4, 3, 4, 5, 2), ("wall", 10, 2, 10, 4, 3)],
                         plain=[("wall", 11, 6, 13, 8, 3)], theme=(2, 3)),
        "start": (12.5, 13.5, -1.5708),
        "spawn": {"imp": 6, "wraith": 4, "brute": 3, "spitter": 2},
        "ammo": 10, "health": 6, "torch": 12, "pike": 5, "pool": 5,
    },
    {   # ------------------------------------------------ level 12
        "name": "E2M2 - BURNT LIBRARY",
        "map": build_map(27, 15, mirrored=[("wall", 4, 2, 4, 5, 1), ("wall", 8, 2, 8, 5, 1), ("wall", 4, 4, 8, 4, 1)],
                         plain=[("wall", 11, 6, 15, 6, 2), ("wall", 13, 4, 13, 8, 2)], theme=(1, 2)),
        "start": (13.5, 13.5, -1.5708),
        "spawn": {"wraith": 6, "spitter": 4, "imp": 5, "brute": 3},
        "ammo": 10, "health": 6, "torch": 12, "pike": 4, "pool": 4,
    },
    {   # ------------------------------------------------ level 13
        "name": "E2M3 - TAR LAKE",
        "map": build_map(27, 17, mirrored=[],
                         plain=[("wall", 8, 5, 18, 5, 3), ("wall", 8, 11, 18, 11, 3), ("wall", 8, 5, 8, 11, 3),
                                ("wall", 18, 5, 18, 11, 3), ("open", 13, 5, 13, 5, 0), ("open", 13, 11, 13, 11, 0),
                                ("open", 8, 8, 8, 8, 0), ("open", 18, 8, 18, 8, 0), ("wall", 12, 8, 14, 8, 2)],
                         theme=(3, 2)),
        "start": (13.5, 15.5, -1.5708),
        "spawn": {"brute": 5, "spitter": 5, "wraith": 4, "imp": 4},
        "ammo": 11, "health": 7, "torch": 12, "pike": 3, "pool": 8,
    },
    {   # ------------------------------------------------ level 14
        "name": "E2M4 - BONE CITY",
        "map": build_map(29, 17, mirrored=[("wall", 3, 3, 6, 3, 1), ("wall", 3, 3, 3, 6, 1), ("wall", 9, 3, 9, 6, 2),
                                           ("wall", 12, 2, 12, 4, 1)],
                         plain=[("wall", 13, 7, 15, 9, 2)], theme=(1, 2)),
        "start": (14.5, 15.5, -1.5708),
        "spawn": {"imp": 7, "wraith": 6, "brute": 4, "spitter": 4},
        "ammo": 12, "health": 7, "torch": 14, "pike": 8, "pool": 5,
    },
    {   # ------------------------------------------------ level 15
        "name": "E2M5 - HALL OF MIRRORS",
        "map": build_map(27, 15, mirrored=[("wall", 4, 3, 4, 3, 3), ("wall", 8, 3, 8, 3, 3), ("wall", 4, 5, 4, 5, 3),
                                           ("wall", 8, 5, 8, 5, 3), ("wall", 6, 4, 6, 4, 1), ("wall", 11, 3, 11, 5, 3)],
                         plain=[("wall", 12, 6, 14, 8, 3)], theme=(3, 1)),
        "start": (13.5, 13.5, -1.5708),
        "spawn": {"wraith": 8, "spitter": 5, "brute": 4, "imp": 4},
        "ammo": 12, "health": 7, "torch": 14, "pike": 2, "pool": 3,
    },
    {   # ------------------------------------------------ level 16
        "name": "E2M6 - ASH GARDEN",
        "map": build_map(29, 17, mirrored=[("wall", 3, 3, 5, 3, 2), ("wall", 3, 3, 3, 5, 2), ("wall", 7, 6, 9, 6, 3),
                                           ("wall", 11, 2, 11, 5, 2)],
                         plain=[("wall", 13, 7, 15, 9, 3)], theme=(2, 3)),
        "start": (14.5, 15.5, -1.5708),
        "spawn": {"brute": 6, "spitter": 5, "wraith": 6, "imp": 5},
        "ammo": 13, "health": 8, "torch": 14, "pike": 6, "pool": 6,
    },
    {   # ------------------------------------------------ level 17
        "name": "E2M7 - SOUL PRISON",
        "map": build_map(27, 17, mirrored=[("wall", 4, 3, 10, 3, 1), ("wall", 4, 3, 4, 7, 1), ("wall", 7, 6, 7, 8, 2)],
                         plain=[("wall", 12, 5, 14, 11, 3)], theme=(1, 3)),
        "start": (13.5, 15.5, -1.5708),
        "spawn": {"spitter": 7, "brute": 5, "wraith": 6, "imp": 4},
        "ammo": 13, "health": 8, "torch": 14, "pike": 8, "pool": 4,
    },
    {   # ------------------------------------------------ level 18
        "name": "E2M8 - THE GREAT FURNACE",
        "map": build_map(29, 19, mirrored=[("wall", 4, 4, 8, 4, 3), ("wall", 8, 4, 8, 7, 3), ("wall", 12, 3, 12, 6, 2)],
                         plain=[("wall", 11, 8, 17, 8, 2), ("wall", 11, 10, 17, 10, 2), ("wall", 11, 8, 11, 10, 2),
                                ("wall", 17, 8, 17, 10, 2), ("open", 14, 8, 14, 8, 0)], theme=(3, 2)),
        "start": (14.5, 17.5, -1.5708),
        "spawn": {"brute": 7, "spitter": 6, "wraith": 6, "imp": 5},
        "ammo": 14, "health": 8, "torch": 16, "pike": 4, "pool": 8,
    },
    {   # ------------------------------------------------ level 19
        "name": "E2M9 - THE ASHEN GATE",
        "map": build_map(29, 19, mirrored=[("wall", 3, 3, 3, 7, 3), ("wall", 3, 3, 7, 3, 3), ("wall", 6, 6, 9, 6, 2),
                                           ("wall", 11, 2, 11, 4, 3), ("wall", 9, 9, 9, 9, 2)],
                         plain=[("wall", 13, 8, 15, 10, 2)], theme=(2, 3)),
        "start": (14.5, 17.5, -1.5708),
        "spawn": {"brute": 8, "spitter": 7, "wraith": 8, "imp": 6},
        "ammo": 16, "health": 9, "torch": 16, "pike": 6, "pool": 6,
    },
    {   # ------------------------------------------------ level 20 : FINAL BOSS
        "name": "E2M10 - THRONE OF THE ASHEN SOVEREIGN",
        "map": build_map(31, 21, mirrored=[("wall", 6, 5, 7, 6, 3), ("wall", 10, 8, 10, 8, 2), ("wall", 5, 10, 5, 10, 3),
                                           ("wall", 9, 3, 9, 3, 2)],
                         plain=[("wall", 13, 10, 17, 10, 2)], theme=(2, 3)),
        "start": (15.5, 19.5, -1.5708),
        "boss": (15.5, 3.5),
        "bosskind": "boss2",
        "spawn": {"brute": 2, "spitter": 2},
        "extra": ["wraith", "spitter", "imp", "brute"],
        "intro": "THE ASHEN SOVEREIGN RISES. THIS IS THE LAST FIGHT!",
        "ammo": 10, "health": 6, "torch": 18, "pike": 0, "pool": 8,
    },
])
# LEVELS-END

# puzzles hidden in most levels (0-based level index -> kind)
PUZZLE_AT = {1: "runes", 2: "order", 3: "timed", 4: "runes", 5: "order", 6: "timed", 7: "runes", 8: "order",
             10: "timed", 11: "runes", 12: "order", 13: "timed", 14: "runes", 15: "order", 16: "timed",
             17: "runes", 18: "order"}
for _i, _k in PUZZLE_AT.items():
    LEVELS[_i]["puzzle"] = _k


STORY = [
    ["Night has no end. The Hollow King stole the Dawn Bell,",
     "and the sun has not risen over Emberfall since.",
     "You are Kael, the last Warden of the village.",
     "The gates of Hell Keep stand open. Step inside."],
    ["The Keep's dead do not rest.",
     "Somewhere among the bones lies a weapon left",
     "behind by the Wardens who fell before you.",
     "Search the map for it."],
    ["Beyond these gates the stone turns to flesh.",
     "The King's army knows your name now.",
     "Turn back, and Emberfall stays dark forever."],
    ["The walls breathe here.",
     "Pale wraiths drift through the pits, faster",
     "than any man. Do not stand still."],
    ["Spitters guard the well that poisons the rivers.",
     "Break their line, and the water will run clean",
     "when the sun returns."],
    ["This was a place of prayer, now the King's war hall.",
     "Somewhere above, the Dawn Bell is tolling softly.",
     "It is close. You can feel its light."],
    ["The halls echo with wraiths who were once",
     "the bell-ringers of Emberfall.",
     "End their torment, Warden."],
    ["Here the King forges his army from stolen souls.",
     "Smash the foundry, and no more demons",
     "will rise behind you."],
    ["The last stairs climb to the throne.",
     "Every demon left in the Keep stands in your way.",
     "There is no retreat now."],
    ["The Hollow King sits before the Dawn Bell,",
     "crowned in gold, hollow behind his eyes.",
     '"Come, Warden. Ring it, if you can."',
     "Bring the big guns."],
    ["The Hollow King is dead, and the Dawn Bell cracks.",
     "Its light reaches only half the sky.",
     "Beneath the throne, a stair of ash descends.",
     "Kael follows it down."],
    ["The library of the Keep, burned to the shelves.",
     "Sigils glow in the ash. Someone left riddles",
     "for those who would follow."],
    ["A lake of black tar. Nothing that fell in came out.",
     "Spitters wait along the shore.",
     "Watch your step, Warden."],
    ["A city built from the bones of the fallen.",
     "Every street is named for a lost Warden.",
     "Do not leave your name on the wall."],
    ["A thousand mirrors, and in each a shadow",
     "that is not yours.",
     "Listen for footsteps behind the glass."],
    ["A garden of fire flowers and ash leaves.",
     "Here the Sovereign breeds his hounds.",
     "Touch nothing that blooms."],
    ["Stolen souls moan behind iron bars.",
     "Kill the jailers and they may go free.",
     "Can you hear them calling your name?"],
    ["The furnace where the Sovereign melted the Bell's heart.",
     "The air burns. The floor shakes.",
     "Break it, and the Bell can be whole again."],
    ["The Ashen Gate, last threshold before the throne.",
     "The Sovereign's whole army gathers here.",
     "Break through, and nothing stands behind you."],
    ["The Ashen Sovereign sits on a throne of embers,",
     "the Bell's heart burning in his chest.",
     "You killed my king. I made him.",
     "This is the last fight. Bring everything."],
]
EPILOGUE = ["THE ASHEN SOVEREIGN FALLS.",
            "KAEL TAKES THE BELL'S HEART FROM THE EMBERS.",
            "THE DAWN BELL RINGS, WHOLE AT LAST.",
            "DAWN RISES OVER ALL OF EMBERFALL."]
MAP = LEVELS[0]["map"]
MW, MH = len(MAP[0]), len(MAP)
MAPARR = np.array([[int(c) for c in row] for row in MAP], np.int8)


def clamp(v, lo=0, hi=255):
    return max(lo, min(hi, int(v)))


def lerpc(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Draw:
    """Draws in logical units; every coordinate and width is scaled by k."""

    def __init__(self, surf, k):
        self.s, self.k = surf, k

    def _w(self, w):
        return max(1, int(round(w * self.k)))

    def _r(self, r):
        k = self.k
        return pygame.Rect(int(round(r[0] * k)), int(round(r[1] * k)),
                           max(1, int(round(r[2] * k))), max(1, int(round(r[3] * k))))

    def rect(self, color, r, width=0, br=0):
        pygame.draw.rect(self.s, color, self._r(r), self._w(width) if width else 0,
                         border_radius=int(round(br * self.k)))

    def ellipse(self, color, r, width=0):
        pygame.draw.ellipse(self.s, color, self._r(r), self._w(width) if width else 0)

    def circle(self, color, c, rad, width=0):
        k = self.k
        pygame.draw.circle(self.s, color, (int(round(c[0] * k)), int(round(c[1] * k))),
                           max(1, int(round(rad * k))), self._w(width) if width else 0)

    def line(self, color, a, b, width=1):
        k = self.k
        pygame.draw.line(self.s, color, (a[0] * k, a[1] * k), (b[0] * k, b[1] * k), self._w(width))

    def lines(self, color, closed, pts, width=1):
        k = self.k
        pygame.draw.lines(self.s, color, closed, [(x * k, y * k) for x, y in pts], self._w(width))

    def polygon(self, color, pts, width=0):
        k = self.k
        pygame.draw.polygon(self.s, color, [(x * k, y * k) for x, y in pts], self._w(width) if width else 0)

    def text(self, fnt, s, color, center, shadow=True):
        k = self.k
        if shadow:
            sh = fnt.render(s, True, (0, 0, 0))
            self.s.blit(sh, sh.get_rect(center=(center[0] * k + 1.5, center[1] * k + 1.5)))
        t = fnt.render(s, True, color)
        self.s.blit(t, t.get_rect(center=(center[0] * k, center[1] * k)))


ui = Draw(window, U)
font = pygame.font.SysFont("consolas", int(10 * U), bold=True)
big = pygame.font.SysFont("consolas", int(16 * U), bold=True)
large = pygame.font.SysFont("consolas", int(25 * U), bold=True)
title_font = pygame.font.SysFont("consolas", int(46 * U), bold=True)

# ---------------------------------------------------------------- Persian text support
# Pygame cannot shape Persian by itself, so this block joins the letters, puts the line in
# visual (right-to-left) order and renders it with a tiny font embedded below.
# Font: subset of DejaVu Sans Bold (free Bitstream Vera / DejaVu licence), renamed "MiniDoomFa".
# In story text use "_" where Persian uses a half-space (zero-width non-joiner), e.g. می_خواهد
import base64
import io
import re
import unicodedata

_FA_FONT_B64 = """
AAEAAAAOAIAAAwBgR0RFRg42DkwAAHo0AAAAakdQT1NEdkx1AAB6oAAAACBHU1VCJ6Q/wwAAesAAAACWT1MvMotucG4AAAFoAAAA
VmNtYXBhl3x/AAAKFAAAATRnYXNwAAcABwAAeigAAAAMZ2x5ZoPIMHEAAA90AABqVmhlYWQyYrQtAAAA7AAAADZoaGVhElUH+wAA
ASQAAAAkaG10eJLVrycAAAHAAAAIVGxvY2HbvvQJAAALSAAABCxtYXhwAiUAvQAAAUgAAAAgbmFtZQMZCpgAAHnMAAAAOnBvc3T/
2wBaAAB6CAAAACAAAQAAAAJeuCExhoBfDzz1AB0IAAAAAADg+tE5AAAAAOdPOiv/gvzgC2MINAABAAgAAgAAAAAAAAABAAAHbf4d
AAALT/+C/HkLYwABAAAAAAAAAAAAAAAAAAACFQABAAACFQBSAAUAaAAHAAEAAAAAAAAAAAAAAAAAAwACAAEElQK8AAUAAAUzBZkA
AAEeBTMFmQAAA9cAZgISAAACCwgDAwYEAgIEgAAgA4AAAAAAAAAIAAAAAFBmRWQAIAAg/vwGFP4UAZoHbQHjAAAAQAAAAAAAAATN
AGYCyQAAA6YBHwQrAMMGtACLBZEAoAgEAEIG+gB7AnMAwwOoALADqACkBC8AKQa0ANkDCgBtA1IAbwMKANEC7AAABZEAYgWRAOcF
kQCiBZEAiQWRAFwFkQCeBZEAfwWRAIkFkQB9BZEAagMzAOUDMwCBBrQA2Qa0ANkGtADZBKQAjQgAAIcGMQAKBhkAvAXfAGYGpAC8
BXcAvAV3ALwGkQBmBrIAvAL6ALwC+v+NBjMAvAUZALwH9gC8BrIAvAbNAGYF3QC8Bs0AZgYpALwFwwCTBXUACgZ/ALwGMQAKCNMA
PQYrACcFy//sBc0AXAOoALAC7AAAA6gAiwa0AM8EAAAABAAAXgVmAFgFugCsBL4AWAW6AFwFbQBYA3sAJwW6AFwFsgCsAr4ArAK+
/7wFUgCsAr4ArAhWAKoFsgCsBX8AWAW6AKwFugBcA/IArATDAGoD0wAbBbIAoAU3AB8HZABIBSkAHwU3ABkEqABcBbIBAALsAQQF
sgEABrQA2QUrAJ4FKwDBBVb//AVW//wHEgCFCUIAhQMKAMgAAAD3AzMAyASkAI0EFwB9Ar7/2AK+AJkE+f+sAr4AmwdVAIECvgCs
CAoAgQS5AGAICgCBCAoAgQXEAJ0FxACdBcQAnQQbAH0EGwB9BJv/qwSb/6sLCgCCCwoAggrDAIIKwwCCCE8AkAhPAJAFdwCzBXcA
swK8/+wJSwCCBycAawdVAJAG8QCPBd0AjAbUAH4EuQBgBPn/rAdVAIEHVQCBAAAA3AAAANwAAADcAAAA3AAAANwAAADcAAAAtAAA
AOwAAAB5AAABOgAAATwAAADcBAAAywTiAb8E4gEeBOIAGQTiABkE4gCYBOIAggTiAEsE4gAeBOIAHgTiAD8E4gCFAv0AAAMKAIEE
XABXCAoAgQcnAGsAAAG6AlYAZwgKAIEICgCBCAoAgQgKAIEICgCBCAoAgQgKAIEICgCBBcQAnQXEAJ0FxACdBcQAnQXEAJ0FxACd
BcQAnQOQAH0DkAB9A5AAfQOQAH0DkAB9A5AAfQOQAH0DkAB9A5AAfQSb/6sEm/+rBJv/qwSb/6sFc/+rBJv/qwSb/6sEm/+rBJv/
qwsKAIILCgCCCwoAggrDAIIKwwCCCE8AkAV3ALMJSwCCCUsAgglLAIIJSwCCCUsAgglLAIIHJwBrBycAawgxAIEKLACCCDEAgQdV
AJAHVQCQB1UAkAgxAIEIMQCBCDEAgQgxAIEIMQCBCDEAgQbxAI8G8QCPBvEAjwbxAI8G1AB+BtQAfgbUAH4G1AB+BtQAfgeAAJAF
xACdBPn/rAT5/6wE+f+sBPn/rAdVAIEHVQCBB1UAgQS5AGAE4gG/BOIBHgTiABkE4gAZBOIAGQTiAD4E4gCvBOIAHgTiAB4E4gA/
AAAAAAQAAG4IAABuAwoAgQgAAKIICgCBCHgAgQMB/+wDRP/sCAoAgQh4AIEDAf/sA0T/7AgKAIEIeACBAwH/7ANE/+wICgCBCHgA
gQMB/+wDRP/sCAoAgQh4AIEDAf/sA0T/7AgKAIEIeACBAwH/7ANE/+wJSwCCCYcAgQU9/+wFwv/sCUsAggmHAIEFPf/sBcL/7AXE
AJ0FxACdBcT/7AXE/+wFxACdBcQAnQXE/+wFxP/sBcQAnQXEAJ0FxP/sBcT/7AXEAJ0FxACdBcT/7AXE/+wEGwB9BJ8AfQQbAH0E
nwB9BBsAfQSfAH0EGwB9BJ8AfQSb/6sE+v+rBJv/qwT6/6sIMQCBCDEAgQSn/+wEp//sCDEAgQgxAIEEp//sBKf/7AgxAIEIMQCB
BKf/7ASn/+wIMQCBCDEAgQSn/+wEp//sBtQAfgczAH4G1AB+BzMAfgMB/+wDRP/sB4AAkAcKAJAFjP/sBUj/7AaYAJAGvgCQA8//
7ARr/+wE+f+sBQT/rAT5/6wFBP+sBPn/rAUE/6wE+f+sBQT/rAdVAIEIGACBAwH/7ANE/+wDAf/sA0T/7AdVAIEIGACBAwH/7ANE
/+wCvAA6Arz/7AK8ADoCxABpArwAOgK8ADoCvP/sArwAOgK8/+wCvAA6Arz/7AK8ABICvP/sArwASgK8/+wEFwB9Ar7/2AMB/9gC
vgCZAwEAmQT5/6wFBP+sAr4AmwMBAJsHVQCBB1UAgQMB/+wDRP/sAr4ArAMBAKwICgCBCHgAgQMB/+wDRP/sBLkAYATaAIUICgCB
CHgAgQMB/+wDRP/sCAoAgQh4AIEDAf/sA0T/7AXEAJ0FxACdBcT/7AXE/+wFxACdBcQAnQXE/+wFxP/sBcQAnQXEAJ0FxP/sBcT/
7AQbAH0EnwB9BBsAfQSfAH0Em/+rBPr/qwSb/6sE+v+rCwoAggtPAIIH3v/sCCT/7AsKAIILTwCCB97/7Agk/+wKwwCCCuoAgge7
/+wH4v/sCsMAggrqAIIHu//sB+L/7AhPAJAIkQCQB4n/7AfL/+wITwCQCJEAkAeJ/+wHy//sBXcAswV3AHUFd//sBIT/7AV3ALMF
dwB1BXf/7ASE/+wJSwCCCYcAgQU9/+wFwv/sBycAawc2AGQFPf/sBcL/7AdVAJAHcwCQBKf/7ASn/+wG8QCPByQAjwMB/+wDRP/s
Bd0AjAZGAIwE9P/sBV3/7AbUAH4HMwB+AwH/7ANE/+wEuQBgBNoAhQWM/+wFSP/sBPn/rAUE/6wHVQCBCBgAgQdVAIEIGACBAwH/
7ANE/+wF9f+CBhP/ggX1AEMGEwBDBfUAVAYTAFQF9QBUBhMAVACWAAABkAAAAZAAAAGQAAAAlgAAAZAAAAh4AIEDAf/sA0T/7AmH
AIEFPf/sBcL/7Ac2AGQFPf/sBcL/7AG2AAAEJgAAAAAAAgAAAAMAAAAUAAMAAQAAABQABAEgAAAARABAAAUABAB+AKsAuwYHBgoG
DAYVBhsGHwY6BlUGVwZaBnAGdAa/BsgGzAbOBtAG1Qb5IAwgFCAm+6P7rfvc+9/76fv//nT+/P//AAAAIACrALsGBgYJBgwGFQYb
Bh8GIQZABlcGWgZgBnQGeQbGBssGzgbQBtUG8CAMIBMgJvtS+6r70/ve++T7/P5w/nb////h/7X/pvpc+lv6WvpS+k36SvpJ+kT6
Q/pB+jz6Ofo1+i/6Lfos+iv6J/oN4Pvg9eDlBboFtAWPBY4FigV4AwgDBwABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAVABUALgBCAH4AzwEcAWsBeQGWAbMB2QHyAgMCEQIfAi0C
XQJ2AqIC3wL+Ay8DbgOCA8wECgQfBDcETARfBHMEqwUhBT8FdgWkBdEF6wYCBjYGUAZeBncGkwakBsMG3AcMBzEHZgeYB9gH7AgP
CCQIRghnCH8IlwiqCLkIzAjiCO8I/wk6CWsJmAnJCfwKHQpeCocKnAq5CtUK4wsdC0ULcwukC9UL9QwzDFYMgAyVDLQM0wzzDQsN
PQ1LDX0NrQ3NDe8OPA6TDrkO5w74DyQPPQ91D6oPtg/CD84P2g/mD/QQABAMEBgQJBAwEGcQcxCXEKMQxRDRETQRQBGgEawR5BHw
EjYSQhJREl0SaRLJEvgTQhNOE4QTzBQiFC4UQxSUFKgUtRT+FQsVThVwFZYVnxWoFe8WAhYQFikWWRaXFt0XDhc0F10XhhfIF+YY
BxgPGCkYWhizGMEY7xj7GQcZExkjGS8ZOxlHGVMZXxlrGXcZgxmPGZsZpxmzGb8ZyxnbGecZ8xn/GgsaFxojGi8aOxpHGlMaYxpv
GnsahxqXGqMasxq/Gssa1xrjGzwbSBtYG2QbcBt8G4gblBviHDAcPBxIHFQcYBxsHHgchByQHJwcqBy0HMAczBzYHOgdGh0mHTYd
Qh2WHaYdsh2+Hcod1h3eHeod9h3+HgYeDh4WHh4eYR6fHtUe3R7lHu0e7R77HwkfGh84H0QfUB9cH2gfdB+AH4wfmB+kH7AfvB/I
H9Qf4B/sH/ggBCAQIBwgKCA0IEAgTCBYIGQgcCB8IIgglCCgIKwguCDEINAg3CDoIPQhACEMIRghJCEwITwhSCFUIWAhbCF4IYQh
kCGcIaghtCHAIcwh2CHkIfAh/CIIIhAiZiJuInYigiKOIpoipiKyIr4iyiLWIuIi7iL6IwYjDiNNI1kjZSNxI30jhSPQI9gj4CPs
I/gkBCQQJBwkKCQ0JEAkTCRYJGQkcCR8JIgklCSgJLwk4CToJPAk/CUIJRElHSUmJUMlTCVVJWElaiV2JX8liyWUJaAlqSW1Jb0l
ySXVJeEl7SX5JgUmESYdJikmNSZBJk0mVSZyJn4miiaWJqImria6JsYm0ibeJuom9icCJw4nGicmJzInPidKJ1InoSfYKB4oKig2
KEIoTihWKIcokyifKKco1yjjKO8o9yllKa8qBCoQKhwqKCo0KjwqqCrwK0UrUStdK2krdSt9K8Er+Sw9LEksVSxhLG0sdSzBLPYt
Ly07LUctUy1fLWstdy2DLY8tmy2nLbMtvy3HLjEuay6tLrUu7S8ILy0vNS+JL9AwIjAuMDowRjBSMFowmTD2MUMxSzGbMaMx8zH/
MgsyFzIjMi8yOzJHMlMyXzJrMpcyzTLYMukzADMXMygzRDOAM4gzkDPuNDk0gDThNOk08TUZNSsAAgBm/pYEZgWkAAMABwAAExEh
ESUhESFmBAD8cwMb/OX+lgcO+PJyBikAAgEfAAAChwXVAAUACQAAASERAyEDESERIQEfAWgz/v4zAWj+mAXV/cP+XgGi/cz+nAAC
AMMDqgNoBdUAAwAHAAABESMRIxEjEQNo7cvtBdX91QIr/dUCKwAAAgCLAAAGKQW+ABsAHwAAAQMhEzMDIRUhAyEVIQMjEyEDIxMh
NSETITUhEwEhAyEDj2ABCGHdYQEV/rZFARz+sGDdYP74YN9g/ukBSEb+5QFSYAFQ/vhGAQgFvv5/AYH+f9X+7tf+gQF//oEBf9cB
EtUBgf2q/u4AAwCg/tMFBgYUACMAKgAxAAABIwMmJicRFhYXEScmJjU0Njc3MxUWFhcVJiYnERcWFhUUBgcDEQYGFRQWExE2NjU0
JgMbogF96m9z63kh78n14wGiZMhlZMhlIP7N9PeiR1VO8FdXUP7TAS0FLikBBjs/BAE3Biq0qbPJCefjCCIb/iovBf7hBii7t7jF
DgNCAQUERTU7Q/6x/uoBQkJEQwAABQBC/+MHwwXwAAsAFwAbACcAMwAAASIGFRQWMzI2NTQmJzIWFRQGIyImNTQ2ASMBMyEyFhUU
BiMiJjU0NhciBhUUFjMyNjU0JgYzR05NSEhMTUe61ta6utfX/SXdA6Xe+4261dW6utXVukhOTkhITU4CaHtyc3t7c3J7qNi9vdvb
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
IRQXFjMyNTARMCEwERQHBgcGIyInJicGBwYjIicUBwYHBiMiJyQRNDcwIQYXFhcWMzI3NgQNOhFAAWYkEBwbU0cYJQFmEyRCfQFm
XEiNQ3FROpUKI4pIRlZETnjrYJTHaf7baQFmbAEBjyY1bk5ZKGh0ekDqnEo8OwEBNlTVzTJfzgEm/qrHcVkYDB1IYYUkElq3drVA
GiRlAVXEtM6qnykLOkP//wCC/gwKYASwECcCBgW0AyAQBgB8AAAAAgCC/gwKHgLlADMAQQAAJTQnMCEWFxYXNjc2MzIXFhUUBwYh
MCMiJyYnFAcGBwYjIickETQ3MCEGFxYXFjMyNzY3NiUwMzI3NjU0JyYjBgcGBEczAUoCDQ4kaMCknLl357iu/m75PUQbFU5462CU
x2n+22kBZmwBAY8mNW5OWSc6ApxEnX52OzUxS25DtFq0HigtLd97aTNjwdNgWx4MHrd2tUAaJGUBVcS0zqqfKQs6Q0RowDIvNxwb
FgJPMgD//wCC/gwKHgOnECcCBAVfAxEQBgB+AAAAAgCQAAAHxQYUAA0AJAAAATAzMjc2NTQnJiMGBwYTMCEhMBEwITARIRE2NzYz
MhcWFRQHBgSKRJ1+djs1MUtuQwv9dP5PAVABZoqepJy5d+e4rgEAMi83HBsWAk8y/p4BAAUU+1atZWkzY8HTYFsA//8AkAAAB8UG
FBAnAgQEbwNDEAYAgAAAAAEAs/4MBcIEOgArAAABNjcmJyY3Njc2BTARJgcGFRQXFjc2JTARBAcGFRQXFjcgNzARBiEkJyY1NAEs
MC4yMFkBAeJ3AZvpTl0wLn6VAQf+lXitZ1rtAS3OpP6u/iejnQFhNxoEHjihlqJVEP8ABiYtUDEcHC83Ev8AM1F2iWdZTgGZ/u2G
AaGauNb//wCz/gwFwgU3ECcCBAHbBKEQBgCCAAAAAf/sAAAC0AEAAAcAACMwETAhMBEwFALkAQD/AAD//wCC/84IqAUFECcCBAZy
BG8QBgDWAAD//wBr/kgGmQUUECcCBQPoBH4QBgCrAAAAAgCQ/8gGhAYUACMAPwAAATAVJgcGFRQXFhcWFQYHBiMiJzA1FjMyNzY1
NCcmJyY3Njc2ATY1ESEREAcGBwYnJCckNTQ3IQYVFBcWMzI3NgQxOzVQJiMVZgFXUoZCOEQtVSA8TkAcIAECS1IBUkkBZm6W3IzC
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
ECcAZ//+/wYQBgB4AAD//wB9/pAD2ANSECcCEwFV/pAQBgB4AAD//wB9/qID2ANSECcCBAHl/qIQBgB4AAD//wB9/qID2AX3ECcA
Z//+/wYQJgB4AAAQBwIEAeX+ov//AH3/yQPYBLAQJwIFATYEGhAGAHgAAP//AH3+1APYA1IQJwIFAWf+1BAGAHgAAP//AH3/yQPY
BaoQJwIGATYEGhAGAHgAAP//AH3/yQPYBXgQJwIHATYE4hAGAHgAAP//AH3/yQPYBaoQJwIJATYFFBAGAHgAAP///6v+DAQoBS8Q
JwBnASD+PhAGAHoAAP///6v+DARVBHIQJwCbASD+PhAGAHoAAP///6v+DASzAiYQJwITAv3+DBAGAHoAAP///6v+DAQuAiYQJwIE
A5j+SBAGAHoAAP///6v+DAYHAiYQJwCbAtL5HhAGAHoAAP///6v+DAQuAiYQJwIEARgAKBAmAHoAABAHAgQDmP5I////q/4MBBAD
thAnAgUCWAMgEAYAegAA////q/4MBBAEsBAnAgYCWAMgEAYAegAA////q/4MBBAEsBAnAgkCWAQaEAYAegAA//8Agv4MCmADthAm
AHwAABAnAgQF3AMgEAcCBAZy/qL//wCC/gwKYALuECYAfAAAEAcCBwX1/wb//wCC/gwKYASwECYAfAAAECcCBgVfAyAQBwIHBfX/
Bv//AIL+DAoeAuUQJgB+AAAQBwIFBfX+ov//AIL+DAoeBLAQJgB+AAAQBwIGBPsDIP//AJAAAAfFBhQQJgCAAAAQBwIGBAEDUv//
ALP+DAXCBkAQJgCCAAAQBwIGAakEsAACAIL/zgioA+AADwA5AAABNjU0JyYHIgcGFRQXFjMyFwYjJicmNTQ3Njc2NzIXFhcWFRQH
BgcEIQQnJBE0NzAhBhcWFxYzMiU2BwskMhwrLxwaIxYwNBU3Q95eYggZlG2Z7GdRPSFxX8n+x/4M/hAm/rY/AWZJFi6PhsToARTn
Ak8cJjsdEAEdGjEoHRLXFARSVIQ0LKA5KgE5LaRZrbp9aSY7AQlNARZwdocxZhkZLyf//wCC/qIIqAPgECYA1gAAEAcCBAPo/qL/
/wCC/qIIqAUUECYA1gAAECcCBAZyBH4QBwIEA+j+ov//AIL/zgioBkoQJwIGBfUEuhAGANYAAP//AIL9qAioA+AQJgDWAAAQBwIH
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
AAMAABMhESFuAyT83AKy/v4AAAEAbgGwB5ICsgADAAATIREhbgck+NwCsv7+AAABAIEDWAI5BdUABQAAEyERAyMT5QFU49VkBdX+
4/6gAWAAAwCiAAAHXgGDAAMABwALAAABIREhASERIQEhESEF9gFo/pj6rAFo/pgCqgFo/pgBg/59AYP+fQGD/n3//wCB/gwHkAKd
ECYAqgAAEAcCCAN//wb//wCB/gwIjAKdECcCCAN//wYQBgIKAAD////s/gwCVQJYECcCCAFS/wYQBgILAAD////s/gwDWAJYECcC
CAFS/wYQBgIMAAD//wCB/gwHkAKdECYAqgAAEAcCBwMH/wb//wCB/gwIjAKdECcCBwMH/wYQBgIKAAD////s/gwCagJYECcCBwDa
/wYQBgILAAD////s/gwDWAJYECcCBwDa/wYQBgIMAAD//wCB/gwHkAKdECYAqgAAEAcCCQMH/wb//wCB/gwIjAKdECcCCQMH/wYQ
BgIKAAD////s/gwCagJYECcCCQDa/wYQBgILAAD////s/gwDWAJYECcCCQDa/wYQBgIMAAD//wCB//UHkASIECYAqgAAEAcCCAN/
A/L//wCB//UIjASIECcCCAN/A/IQBgIKAAD////sAAACVQUeECcCCAFSBIgQBgILAAD////sAAADWAUeECcCCAFSBIgQBgIMAAD/
/wCB//UHkASIECYAqgAAEAcCCQMHA/L//wCB//UIjASIECcCCQMHA/IQBgIKAAD////sAAACagUeECcCCQDaBIgQBgILAAD////s
AAADWAUeECcCCQDaBIgQBgIMAAD//wCB//UHkATLECYAqgAAEAcAZwHP/dr//wCB//UIjATLECcAZwHP/doQBgIKAAD////sAAAC
qgVhECcAZ/+i/nAQBgILAAD////sAAADWAVhECcAZ/+i/nAQBgIMAAD//wCC/84IqAZKECYA1gAAEAcCBgX1BLr//wCB/8UJmwZK
ECcCBgX1BLoQBgINAAD////sAAAEmgZKECcCBgHbBLoQBgIOAAD////sAAAF1gZKECcCBgIZBLoQBgIPAAD//wCC/84IqAZKECYA
1gAAEAcCCQX1BbT//wCB/8UJmwZKECcCCQX1BbQQBgINAAD////sAAAEmgZKECcCCQHbBbQQBgIOAAD////sAAAF1gZKECcCCQIZ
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
ETAhMBEUBwYHBiMiJyYnBgcGIyIBmUpX/vRiRCwyAQEBZi0bU0cYJQFmEyRCfQFmXEiNQ3FROpUKI4pIRv9OTgEALDJpkZwkYjsB
ATZU1c0yX84BJv6qx3FZGAwdSGGFJBIAAf/s/+MIOALuAEEAAAUGIyInJicGBwYjIicGIzAhMBEwMzI3NicwJzAhMBUUFxYXFjc2
NTAhFBcWMzI1MBEwITARFBcWMzAzMBEwISInBgYEQ3FROpUKI4pIRv9TSlf+9GJELDIBAQFmLRtTRxglAWYTJEJ9AWYxLERi/vRQ
MVgRDB1IYYUkEmBOAQAsMmmRnCRiOwEBNlTVzTJfzgEm/tlqMSz/ADQ3AP//AIL+DApgBLAQJwIGBbQDIBAGAHwAAP//AIL+DAtj
BLAQJwIGBbQDIBAGAbkAAP///+z/4wc1BLAQJwIGAyoDIBAGAboAAP///+z/4wg4BLAQJwIGAyoDIBAGAbsAAP//AIL+DAoeAuUQ
BgB+AAAAAgCC/gwK/gLlAD8ATQAAISInJicUBwYHBiMiJyQRNDcwIQYXFhcWMzI3Njc2NTQnMCEWFxYXNjc2MzIXFhUUFxYzMDMw
ETAjIicGBwYhMAMwMzI3NjU0JyYjBgcGBi09RBsVTnjrYJTHaf7baQFmbAEBjyY1bk5ZJzozAUoCDQ4kaMCknLl350ctKkJWvVgV
GKP+Y0NEnX52OzUxS25DHgwet3a1QBokZQFVxLTOqp8pCzpDRGh0WrQeKC0t33tpM2PBMjkj/wB4EA1bAQAyLzccGxYCTzIAAv/s
AAAHFgLlACUAMwAAJQYjMCEwETAzMjc2JzAnMCEwFRQXNjc2MzIXFhUUBwYhMCEiJyYlMDMyNzY1NCcmIwYHBgHIbGT+9GJELDIB
AQFmQ2jApJy5d+e4rv5u/uxnX0wB40SdfnY7NTFLbkNycgEALDJpkZxlNd97aTNjwdNgWx4YyjIvNxwbFgJPMgAAAv/sAAAH9gLl
ADEAPwAAJQYhMCEiJyYnBiMwITARMDMyNzYnMCcwITAVFBc2NzYzMhcWFRQXFjMwMzARMCMiJwYlMDMyNzY1NCcmIwYHBgZep/5n
/uxnX0wwbGT+9GJELDIBAQFmQ2jApJy5d+dHLSpCVr1YGf1pRJ1+djs1MUtuQ1tbHhg8cgEALDJpkZxlNd97aTNjwTI5I/8AeBOb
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
NzY3NhERIREUFxYzMDMwETAjIgX0cP7V/qL+uv7cAQFAAWZHBgWhgouhPU4BZjEsRF73QhDUUmFVTAEhilxmgHIiGy00TGEBAARq
+5ZNMSz/AAAB/+wAAAJVBhQADQAAARQHBiMhETMyNzY1ESECVURAgP6bYkQsMQFmAXO2YVwBACwxagRNAAAB/+wAAANYBhQAGwAA
IzARMDMyNzY1MBEhERQXFjMwMzARMCMiJwYjMBRiRCwxAWYxLERi+25NTW4BACwxagRN+7NqMSz/AG1t//8AjP4MBUcC8xAGAIkA
AAACAIz+DAZaAnsAKQA7AAAlBiMgJyYHBhUwETAhMBE0NzY3MCc0NzYzMhcWFxYXFjMwMzARMCMiJwYlNjU0JyYnJgcGBwYVFBcW
MzIE5XjG/upSFiUS/pp4lVsCok2fnk+KMTAeHXxLgrMkFf7wIhcMIAsoIBAdCho7JyVVQxJEIDn+hAF830VVDBeUhD8kP2ppIyL/
ADsRuRccKRcMFAgCAhMfNBwaDgAC/+z/0AReAnsAEQAvAAAlNjU0JyYnJgcGBwYHBgcWMzIlNjc2MzIXFhcWFRQHBiMiJyYnBiMw
IzARMDMyNzYC8yIXBiYLKB8RHgUEDjw7J/5DJGxNn55PuxcIYnjG7HwaB0BooXU+Ny7jFxwpFwYaCAICEyEeHBQotGBYPyRVpTUw
jkVVQw4PMAEAJh8AAv/s/9AFcQJ7ACcAOQAAJQYjIicmJwYjMCMwETAzMjc2NzY3NjMyFxYXFhcWMzAzMBEwIyInBiU2NTQnJicm
BwYHBgcGBxYzMgP8eMbsfBoHQGihdT43LhckbE2fokuMLzAeHXxLgrMkFf7wIhcGJgsoHxEeBQQOPDsnJVVDDg8wAQAmHz9gWD8k
RGVpIyL/ADsRuRccKRcGGggCAhMhHhwUKP//AH7+rgY9A6cQJgDvAAAQBwIEAqMDEf//AH7+DAdHAxEQJwIEAqMCexAGAVkAAP//
/+wAAAJVA9kQJgFyAAAQBwIEAVcDQ////+wAAANYA9kQJgFzAAAQBwIEAVcDQ///AGH/xARUAt4QBgCLAAAAAgCFAAAE7gLuAAsA
KQAAASYnJicGBwYVFDMyEyY1MCEWFxYXFjMwMzARMCMiJyYnBiciJyY1NDc2Ar8OCAQFXyktRGEBBQFmAiMUKUQLS+BcR0IRbOw4
OsnYagE9KDMbFwogIzYwAaEhFciOUhos/wAiHyNBAQ8wur6KRAAAA//s/70FEQQNAA0ALwA9AAABNjU0JyYjIgcGFxYXFgMmJzAR
BAUWFxYVFAcGIyInBiMwIzARMDMyNyYnJjU0NzYBBgcGBxYzMjc2NTQnJgIlYw8QJy4cEgIBDxWHVzoBtQEZ+UITXnrp4JNp/4lr
T042CiR4LgJtFiIqPB0VehQHJAQBSjwtJh8hLR4eIxMbAZcSBQEAOdK6tjQ5oFdxZyQBAAs+FkhFcGIm/sE+Mj04BUMeISQ9BwAA
A//s/gsFXAL1AB8AKwA3AAATNjc2MyQXFhUUBzAhMBEwIRYVFAcGJSInJicwIzARMCEwMzI3NjU0IyIHBhEUFxYzMjU0JyYjMLMF
nIjYAQR4V6MBeP6Io1d4/vzYiJwFxwItE0lUX2RILTY2LUhkX1RJAQDEoo4BVUBoeID/AIB4aEBVAY6ixAEARE00MTlH/op2Rzkx
NE1E////q/4MBGAClBAGAIwAAAAC/6v+DAUYApUAJQA1AAAhIicmJyY1NDc2NzY3NhcWFxYXMDMwETAjBgcGBwYhMBEWNzY3NhMm
JyYHBgcGFRQXFjMwMzQCyiBj311iCByRbZn0X1k1FAe4yQk/X9r2/dPvrK5XZT0GLx0nKh0eIyQiegIFUVSENCyhOCoBATo3mjlR
/wBbZZdKUwEACBscNkABlCknGAEBHR4cLRMTJwD//wCB/yQG6AOyEAYAjQAAAAEAgf78CCwCUgA3AAAFBiMEJyQnJjcwIQYXFhcW
MzI3NjUmJyYnJjU0NzY3NjMgFxYzMDMwETAjIicmIyIHBhUUFxYVFATEvrb+q1T+3AEBQAFmRgUCgDOhuoKSARo2Cx8wSjJMlQEB
Z1Y1HT2rblpEEgctOULaKQEeafmLW2WBRCoRIygiGhElCyVUYi9JFyO4mv8AtJMDESYsGBt4s///AIH+DAboA7IQJgCNAAAQBwIF
Aor+DP//AIH+DAgsAlIQJwIFAor+DBAGAfcAAP///+z+rAJqAlgQJwIFANr+rBAGAXIAAP///+z+rANYAlgQJwIFANr+rBAGAXMA
AP///4L/4gUkBw4QJwCX/wkBLBAGAgIAAP///4L/4gYnBw4QJwCX/wkBLBAGAgMAAP//AET/4gUkB44QJwCY/wkA+hAGAgIAAP//
AET/4gYnB44QJwCY/wkA+hAGAgMAAP//AFT+DAUkBhQQJgICAAAQBwCZ/14AAP//AFT+DAYnBhQQJwCZ/14AABAGAgMAAAABAFT/
4gUkBhQAGAAAARAHBgcGISInMDUWNzY3MAEhATY3NjURIQUkiztJ3P5WlWpomGpP/gsBagGqHRQlAWYDQv7R11tBvir0JQEBLAR5
/EErN4m4Aq4AAQBU/+IGJwYUACIAACUGISInMDUWNzY3MAEhATY3NjURIREUFxYzMDMwETAhIicmA+3P/nGVamiYak/+CwFqAaod
FCUBZjEsRGL+m3I2JYOhKvQlAQEsBHn8QSs3ibgCrvuzajEs/wA/KgAAAQAAAAAAlgCWAAMAADUzFSOWlpaWAAIAAAAAAZAAlgAD
AAcAADczFSMnMxUj+paW+paWlpaWlgADAAAAAAGQAZAAAwAHAAsAABMzFSMXMxUjJzMVI32Wln2WlvqWlgGQlmSWlpYAAwAA/wYB
kACWAAMABwALAAAXMxUjEzMVIyczFSN9lpZ9lpb6lpZklgGQlpaWAAIAAP8GAJYAlgADAAcAABUzFSMRMxUjlpaWlmSWAZCWAAAE
AAD/BgGQAJYAAwAHAAsADwAAFzMVIxEzFSMHMxUjETMVI/qWlpaW+paWlpZklgGQlmSWAZCWAAEAgf/1CIwCnQAnAAAlBgcEBQYn
JAMmNzAhBhUUFxYzMjc2NzYnMCEWFRQXFjMwMzARMCMgBpYrnf7d/onqfv63AQFAAWYzvUhUzZzzMUAiAWYQNjJrS4L+8qI0KU0C
AR1NASCKXF5aW0IZL0lWcWdLLZNNRf8A////7AAAAlUCWBAGAXIAAP///+wAAANYAlgQBgFzAAAAAgCB/8UJmwPgADEAPwAAARYz
MDMwETAjIicmJzAHBgUEJyQDJjcwIQYVFBcWISA3JicmNTQ3Njc2MzIXFhcWFRQFNjU0JyYjIgcGFRQXFghQfZ8va8GfQDpHZP03
/muB/rcBAUABZjO9SAECAVlADQuMGDFzaJLGjVc0JP48SzIZLjAbGkMaAQ8P/wAPBQkdOAIBHUsBDYpcXlpGQhkKDA2grmdBhkA6
Qil1UZuDJl9ySjweKilOZT8ZAAAC/+wAAASaA+EADwAxAAABNjU0JyYHIgcGFRQXFjMyAzAhMBEwITI3NjcGJyInJjU0NzY3Njc2
FxYXFhUUBwYHBgL9JDIcKy8cGiMWMDRk/XACQDslUhcBeetRYggckW2Z6WpRPSFxL45lAk8cJjsdEAEdGjEoHRL9xwEACRRFBgFH
VIQ0LKE4KgEBOi2kWa2XoEIzJAAC/+wAAAXWA+AAJgAxAAAAIBcWFxYVFAcWMzAzMBEwIyInJicGBwYjMCMwETAzMjcmNTQ3NjcB
NjU0JyYiBwYVFAIbAYyNVzQkp6fEL2vBn8RmZsSfwWsvxKenJDRXAVOJLhmEGS4D4EIpdVGbfoIU/wAPEzIyEw8BABSCfptRdSn+
AjRoTjceHjdOaAAAAgBk/ggHSgKVAA8APwAAASYnJgcGBwYVFBcWMzAzNAEGBwYHBCUkJyY3NjcwIQYVFBcWMyA3NjciJyYnJjU0
NzY3Njc2FxYXFhcwMzARMAUgBi8dJyodHiMkInoBWxNHX6/+6f62/oKBVAcIJwFmNQs8qgEJqGwaFmPfXWIIHJFtmfRfWTUUB7cB
RSknGAEBHR4cLRMTJ/7YbmaDPmMEA717eHgtLUA6HJViQFICBVFUhDQsoTgqAQE6N5o5Uf8AAP///+wAAASaA+EQBgIOAAD////s
AAAF1gPgEAYCDwAAAAIAAAAAAbYBtwALABcAACU0JyYiBhUUFjI3NjYUBwYiJyY0NzYyFwEzGhlKMjJKGRqDP0C4P0BAP7hA3CQa
GTIlJjIaGYG4QEBAQLhAPz8AAQAABTwEJgdHAAcAAAEwATA1MAEwBCb72gQmBpX+p7IBWQAAAAAAAAIAHgADAAEECQABABQAAAAD
AAEECQACAAgAFABNAGkAbgBpAEQAbwBvAG0ARgBhAEIAbwBsAGQAAAADAAAAAAAA/9gAWgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
AgAIAAL//wADAAEAAAAMAAAAAAAAAAIADwABAGYAAQBnAGcAAwBoAGoAAQBrAG8AAgBwAI4AAQCPAJsAAwCcAKsAAQCsAKwAAwCt
AQkAAQELAXcAAQF4AXoAAgF7AXsAAQF8AYYAAgGHAfsAAQH8AgMAAgAAAAEAAAAKABwAHgABREZMVAAIAAQAAAAA//8AAAAAAAAA
AQAAAAoAkgCUABRERkxUAHphcmFiAIRhcm1uAIRicmFpAIRjYW5zAIRjaGVyAIRjeXJsAIRnZW9yAIRncmVrAIRoYW5pAIRoZWJy
AIRrYW5hAIRsYW8gAIRsYXRuAIRtYXRoAIRua28gAIRvZ2FtAIRydW5yAIR0Zm5nAIR0aGFpAIQABAAAAAD//wAAAAAAAAAAAAAA
AA==
"""

FA_OK = False
FA_FONT = FA_BIG = None
try:
    _fa_bytes = base64.b64decode("".join(_FA_FONT_B64.split()))
    try:
        FA_FONT = pygame.font.Font(io.BytesIO(_fa_bytes), int(11 * U))
        FA_BIG = pygame.font.Font(io.BytesIO(_fa_bytes), int(17 * U))
    except Exception:
        import tempfile
        _fa_path = os.path.join(tempfile.gettempdir(), "minidoom_fa.ttf")
        with open(_fa_path, "wb") as _fh:
            _fh.write(_fa_bytes)
        FA_FONT = pygame.font.Font(_fa_path, int(11 * U))
        FA_BIG = pygame.font.Font(_fa_path, int(17 * U))
    FA_OK = True
except Exception:
    FA_OK = False

_FORMS = {}      # letter -> {"isolated": .., "final": .., "initial": .., "medial": ..}
_LAMALEF = {}    # alef variant -> forms of the lam+alef ligature


def _init_forms():
    for lo, hi in ((0xFB50, 0xFDFF), (0xFE70, 0xFEFF)):
        for cp in range(lo, hi + 1):
            dec = unicodedata.decomposition(chr(cp))
            if not dec.startswith("<"):
                continue
            parts = dec.split()
            tag = parts[0].strip("<>")
            if tag not in ("isolated", "final", "initial", "medial"):
                continue
            bases = [int(x, 16) for x in parts[1:]]
            if len(bases) == 1:
                _FORMS.setdefault(chr(bases[0]), {}).setdefault(tag, chr(cp))
            elif len(bases) == 2 and bases[0] == 0x0644 and bases[1] in (0x0622, 0x0623, 0x0625, 0x0627, 0x0671):
                _LAMALEF.setdefault(chr(bases[1]), {}).setdefault(tag, chr(cp))


_init_forms()
_FA_NORM = {"\u064a": "\u06cc", "\u0643": "\u06a9", "_": "\u200c"}
_LTR_RUN = re.compile("[0-9A-Za-z\u0660-\u0669\u06f0-\u06f9]+")
_fa_cache = {}


def fa_shape(text):
    """Joins Persian letters into their connected presentation forms (logical order)."""
    s = [_FA_NORM.get(c, c) for c in text]
    out, n, prev_conn, i = [], len(s), False, 0
    while i < n:
        c = s[i]
        if c == "\u200c":                      # half-space: breaks the join
            prev_conn = False
            i += 1
            continue
        if c not in _FORMS:
            out.append(c)
            prev_conn = False
            i += 1
            continue
        nxt = s[i + 1] if i + 1 < n else ""
        if c == "\u0644" and nxt in _LAMALEF:  # lam + alef ligature
            lig = _LAMALEF[nxt]
            out.append(lig["final"] if (prev_conn and "final" in lig) else lig.get("isolated", c + nxt))
            prev_conn = False
            i += 2
            continue
        f = _FORMS[c]
        can_prev = prev_conn and "final" in f
        can_next = "initial" in f and "final" in _FORMS.get(nxt, {})
        if can_prev and can_next:
            form = f.get("medial") or f.get("final") or c
        elif can_prev:
            form = f.get("final") or f.get("isolated") or c
        elif can_next:
            form = f.get("initial") or f.get("isolated") or c
        else:
            form = f.get("isolated") or c
        out.append(form)
        prev_conn = can_next
        i += 1
    return "".join(out)


def fa(text):
    """Persian text -> string that pygame can draw left-to-right and that reads right-to-left."""
    r = _fa_cache.get(text)
    if r is None:
        r = _LTR_RUN.sub(lambda m: m.group(0)[::-1], fa_shape(text)[::-1])
        _fa_cache[text] = r
    return r


def fa_digits(text):
    return str(text).translate({ord("0") + i: 0x06F0 + i for i in range(10)})


CHAPTER_FA = ["قلعه_ی جهنم", "دخمه_ی استخوان", "دروازه_های دوزخ", "گودال_های گوشت", "چاه اسید",
              "معبد آهنین", "تالارهای فریاد", "کوره_ی خون", "پلکان سیاه", "تخت پادشاه تهی",
              "پله_های خاکستر", "کتاب_خانه_ی سوخته", "دریاچه_ی قیر", "شهر استخوانی", "تالار آینه_ها",
              "باغ خاکستر", "زندان ارواح", "کوره_ی بزرگ", "دروازه_ی خاکستری", "تخت فرمانروای خاکستر"]
STORY_FA = [
    ["شب پایان ندارد. پادشاه تهی ناقوس سپیده_دم را دزدیده",
     "و از آن روز خورشید بر سحرآباد طلوع نکرده است.",
     "تو کیان هستی، آخرین نگهبان روستا.",
     "دروازه_های قلعه_ی جهنم باز است. وارد شو."],
    ["مردگان قلعه آرام نمی_گیرند.",
     "جایی میان استخوان_ها سلاحی افتاده است",
     "که نگهبانان پیش از تو جا گذاشته_اند.",
     "روی نقشه دنبالش بگرد."],
    ["آن_سوی این دروازه_ها سنگ به گوشت تبدیل می_شود.",
     "سپاه پادشاه حالا نام تو را می_داند.",
     "اگر برگردی، سحرآباد برای همیشه تاریک می_ماند."],
    ["دیوارها اینجا نفس می_کشند.",
     "شبح_های رنگ_پریده میان گودال_ها می_گردند،",
     "تندتر از هر انسانی. یک_جا نایست."],
    ["تف_اندازها از چاهی که رودها را مسموم می_کند",
     "نگهبانی می_دهند. صفشان را بشکن تا آب،",
     "با بازگشت خورشید، دوباره زلال شود."],
    ["اینجا روزگاری جای دعا بود، حالا تالار جنگ پادشاه است.",
     "جایی بالاتر، ناقوس سپیده_دم آرام به صدا درمی_آید.",
     "خیلی نزدیک است. نورش را حس می_کنی."],
    ["تالارها پر از شبح_هایی است که روزی",
     "ناقوس_زنان سحرآباد بودند.",
     "به رنجشان پایان بده، نگهبان."],
    ["اینجا پادشاه از روح_های دزدیده_شده سپاه می_سازد.",
     "کارگاه را نابود کن تا دیگر هیولایی",
     "پشت سرت برنخیزد."],
    ["آخرین پلکان به تخت پادشاه می_رسد.",
     "هر هیولایی که در قلعه مانده سر راه توست.",
     "دیگر راه برگشتی نیست."],
    ["پادشاه تهی با تاج زرین و چشم_های خالی",
     "مقابل ناقوس سپیده_دم نشسته و می_گوید:",
     "بیا نگهبان، اگر می_توانی آن را به صدا درآور!",
     "سلاح_های سنگین را با خودت ببر."],
    ["پادشاه تهی مرد، اما ناقوس سپیده_دم ترک برداشت.",
     "نورش فقط نیمی از آسمان را روشن می_کند.",
     "زیر تخت، پلکانی از خاکستر پایین می_رود.",
     "کیان به دنبالش پایین می_رود."],
    ["این کتاب_ها حافظه_ی قلعه بودند، حالا همه سوخته_اند.",
     "میان خاکستر نشانه_هایی از نور جا مانده است.",
     "شاید جواب هر معمایی همین_جا باشد."],
    ["دریاچه_ای از قیر سیاه، و هر چیزی که در آن افتاد",
     "هرگز بالا نیامد. تف_اندازها لب دریاچه کمین کرده_اند.",
     "قدم_هایت را سنجیده بردار."],
    ["شهری ساخته_شده از استخوان_های قربانیان.",
     "هر خیابانش نام یک نگهبان گمشده را دارد.",
     "نگذار نام تو هم روی دیوار بماند."],
    ["هزار آینه، و در هرکدام سایه_ای که مال تو نیست.",
     "شبح_ها از شیشه بیرون می_آیند و ناپدید می_شوند.",
     "به صدای قدم_هایشان گوش بسپار."],
    ["باغی که گل_هایش از آتش و برگ_هایش از خاکستر است.",
     "اینجا فرمانروای خاکستر سگ_های جنگی_اش را می_پروراند.",
     "به هیچ گلی دست نزن."],
    ["ارواح دزدیده_شده پشت میله_ها ناله می_کنند.",
     "اگر زندان_بان_ها را بکشی، شاید آزاد شوند.",
     "صدایشان را می_شنوی؟ نام تو را صدا می_زنند."],
    ["کوره_ی بزرگ، جایی که فرمانروا قلب ناقوس را آب کرد.",
     "هوا می_سوزد و زمین می_لرزد.",
     "نابودش کن تا ناقوس دوباره کامل شود."],
    ["دروازه_ی خاکستری، آخرین مرز پیش از تخت.",
     "همه_ی سپاه فرمانروا اینجا جمع شده است.",
     "اگر این دروازه را بشکنی، چیزی پشت سرت نمی_ماند."],
    ["فرمانروای خاکستر بر تختی از اخگر نشسته",
     "و قلب ناقوس در سینه_اش می_سوزد.",
     "تو پادشاه را کشتی، اما من او را ساخته بودم.",
     "این آخرین نبرد است. هرچه داری بیاور."],
]
EPILOGUE_FA = ["فرمانروای خاکستر فرو می_افتد.",
               "کیان قلب ناقوس را از میان اخگرها برمی_دارد.",
               "ناقوس سپیده_دم، کامل و بی_ترک، به صدا درمی_آید",
               "و سپیده بر سراسر سحرآباد می_دمد."]

# ---------------------------------------------------------------- procedural textures
rng = np.random.default_rng(666)


def vnoise(n, size):
    """Tileable smooth value noise, n x n lattice resampled to size x size."""
    g = rng.random((n, n), dtype=np.float32)
    xs = np.arange(size, dtype=np.float32) * (n / size)
    x0 = np.floor(xs).astype(np.int32)
    f = xs - x0
    f = f * f * (3 - 2 * f)
    x1 = (x0 + 1) % n
    a = g[:, x0] * (1 - f) + g[:, x1] * f
    return a[x0, :] * (1 - f)[:, None] + a[x1, :] * f[:, None]


def fbm(size, octaves=5, base=4):
    total = np.zeros((size, size), np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        total += amp * vnoise(base * 2 ** o, size)
        norm += amp
        amp *= 0.5
    return total / norm


def emboss(img, height, strength):
    """Fake bump lighting from a height map (light from the upper left)."""
    gy, gx = np.gradient(height.astype(np.float32))
    size = img.shape[0]
    shade = 1.0 + strength * (size / 64.0) * (-gx * 0.75 - gy * 0.65)
    return np.clip(img * np.clip(shade, 0.35, 1.8)[..., None], 0, 255)


def to_surface(arr):
    return pygame.surfarray.make_surface(np.ascontiguousarray(arr.astype(np.uint8).swapaxes(0, 1)))


def from_surface(surf):
    return pygame.surfarray.array3d(surf).swapaxes(0, 1)


def make_stone(S=512):
    yy, xx = np.mgrid[0:S, 0:S]
    bh, bw = S // 8, S // 4
    row = yy // bh
    shift = (row % 2) * (bw // 2)
    xo = (xx + shift) % bw
    yo = yy % bh
    e = np.minimum(np.minimum(xo, bw - xo), np.minimum(yo, bh - yo)).astype(np.float32)
    ridge = np.clip((e - S * 0.008) / (S * 0.026), 0, 1)
    ridge = ridge * ridge * (3 - 2 * ridge)
    bid = row * 4 + ((xx + shift) // bw) % 4
    tint = rng.uniform(-0.22, 0.2, size=32).astype(np.float32)[bid]
    f1, f2 = fbm(S, 6), fbm(S, 4, 8)
    col = np.array([126, 108, 90], np.float32) * (1 + tint[..., None]) * (0.6 + 0.75 * f1[..., None])
    mortar = np.array([40, 34, 30], np.float32) * (0.7 + 0.6 * f2[..., None])
    img = mortar * (1 - ridge[..., None]) + col * ridge[..., None]
    blood = np.zeros((S, S), np.float32)
    for _ in range(7):
        x = int(rng.integers(int(S * .05), int(S * .95)))
        L = int(rng.uniform(.2, .7) * S)
        w = max(2, int(S * rng.uniform(.008, .02)))
        offs = np.arange(-w * 3, w * 3 + 1)
        prof = np.exp(-(offs[None, :] / w) ** 2) * (1 - 0.5 * np.arange(L)[:, None] / L)
        xi = (x + offs) % S
        blood[:L, xi] = np.maximum(blood[:L, xi], prof)
    img = img * (1 - 0.8 * blood[..., None]) + np.array([125, 12, 10], np.float32) * 0.8 * blood[..., None]
    return emboss(img, ridge * 0.9 + f1 * 0.25, 0.6)


def shaded_ellipse(d, rect, dark, light, steps=8, lx=.35, ly=.28):
    x, y, w, h = rect
    for i in range(steps):
        t = i / (steps - 1)
        s = 1 - 0.72 * t
        ww, hh = w * s, h * s
        d.ellipse(lerpc(dark, light, t), (x + (w - ww) * lx, y + (h - hh) * ly, ww, hh))


def make_flesh(S=512):
    f1, f2 = fbm(S, 6, 3), fbm(S, 5, 6)
    veins = np.clip((1 - np.abs(2 * f2 - 1) - 0.8) / 0.12, 0, 1)
    dark, mid = np.array([66, 6, 10], np.float32), np.array([160, 34, 30], np.float32)
    img = dark + (mid - dark) * f1[..., None]
    img = img * (1 - 0.55 * veins[..., None]) + np.array([220, 80, 40], np.float32) * 0.18 * veins[..., None]
    surf = to_surface(img)
    d = Draw(surf, S / 64)
    shaded_ellipse(d, (19, 8, 26, 27), (120, 108, 86), (226, 214, 184), 10)
    d.rect((190, 178, 150), (24, 31, 16, 10), 0, 3)
    for ex in (24, 34):
        d.ellipse((24, 4, 4), (ex, 19, 6.5, 8))
        d.circle((255, 70, 20), (ex + 3.2, 23), 1.1)
    d.polygon((40, 12, 10), [(32, 27), (29.5, 32), (34.5, 32)])
    for tx in range(25, 40, 3):
        d.line((70, 58, 46), (tx, 36), (tx, 41), 0.7)
    d.line((70, 58, 46), (24, 36), (40, 36), 0.7)
    d.line((120, 12, 12), (22, 34), (21, 56), 1.4)
    d.line((120, 12, 12), (43, 32), (44, 60), 1.4)
    arr = from_surface(surf).astype(np.float32)
    lum = arr.mean(axis=2) / 255.0
    return emboss(arr, lum * 0.9 + f1 * 0.1, 0.55)


def make_tech(S=512):
    surf = pygame.Surface((S, S))
    surf.fill((72, 78, 84))
    d = Draw(surf, S / 64)
    d.rect((34, 38, 42), (0, 0, 64, 64), 2)
    d.rect((26, 30, 34), (6, 6, 52, 30))
    d.rect((96, 104, 110), (4, 4, 56, 34), 1)
    for i in range(6):
        d.rect(random.choice([(40, 220, 120), (220, 50, 30), (40, 70, 60)]), (9 + i * 8, 10, 5, 4), 0, 1)
    for i in range(5):
        d.line((14, 16, 18), (10, 20 + i * 3), (54, 20 + i * 3), 1)
    d.rect((20, 20, 20), (0, 46, 64, 12))
    for i in range(-12, 64, 12):
        d.polygon((214, 176, 30), [(i, 58), (i + 6, 58), (i + 12, 46), (i + 6, 46)])
    for rx, ry in ((3, 3), (61, 3), (3, 61), (61, 61)):
        d.circle((120, 126, 132), (rx, ry), 2)
    arr = from_surface(surf).astype(np.float32)
    arr *= (0.9 + 0.16 * rng.random((S, 1), dtype=np.float32))[..., None]
    arr *= (0.94 + 0.12 * fbm(S, 5, 8))[..., None]
    lum = arr.mean(axis=2) / 255.0
    return emboss(arr, lum, 0.5)


def make_floor(S=256):
    yy, xx = np.mgrid[0:S, 0:S]
    tile = S // 2
    e = np.minimum(np.minimum(xx % tile, tile - xx % tile), np.minimum(yy % tile, tile - yy % tile)).astype(np.float32)
    ridge = np.clip((e - 1.5) / 4, 0, 1)
    tint = rng.uniform(-.15, .15, 4).astype(np.float32)[(yy // tile) * 2 + (xx // tile)]
    f1 = fbm(S, 6, 4)
    col = np.array([88, 76, 70], np.float32) * (1 + tint[..., None]) * (0.55 + 0.8 * f1[..., None])
    img = np.array([24, 18, 16], np.float32) * (1 - ridge[..., None]) + col * ridge[..., None]
    c = fbm(S, 5, 3)
    crack = np.clip((0.035 - np.abs(c - 0.5)) / 0.035, 0, 1) * ridge
    img *= (1 - 0.6 * crack[..., None])
    stain = np.clip((fbm(S, 4, 2) - 0.6) / 0.1, 0, 1)
    img = img * (1 - 0.75 * stain[..., None]) + np.array([100, 10, 10], np.float32) * 0.75 * stain[..., None] * (0.6 + 0.6 * f1[..., None])
    return emboss(img, ridge * 0.8 + f1 * 0.2, 0.9)


def make_ceiling(S=256):
    yy, xx = np.mgrid[0:S, 0:S]
    f1 = fbm(S, 6, 4)
    img = np.array([70, 42, 38], np.float32) * (0.5 + 0.9 * f1[..., None])
    beam = ((xx % (S // 2)) < S // 16).astype(np.float32)
    img = img * (1 - 0.6 * beam[..., None]) + np.array([34, 22, 20], np.float32) * 0.6 * beam[..., None]
    return emboss(img, f1 * 0.5 + (1 - beam) * 0.5, 0.8)


WALL_BASE = [make_stone(), make_flesh(), make_tech()]
MIP_SIZES = [512, 256, 128, 64]
WALL_MIPS = []
for ms in MIP_SIZES:
    layer = []
    for t in WALL_BASE:
        s0 = to_surface(t)
        if ms != 512:
            s0 = pygame.transform.smoothscale(s0, (ms, ms))
        layer.append(from_surface(s0))
    WALL_MIPS.append(np.stack(layer).astype(np.uint8))
FTEX = make_floor().astype(np.uint8)
CTEX = make_ceiling().astype(np.uint8)
FTS = FTEX.shape[0]

# ---------------------------------------------------------------- sprites (pre-rendered, anti-aliased)


def radial_surface(size, color, power=2.0):
    ys, xs = np.mgrid[0:size, 0:size]
    r = np.sqrt((xs - size / 2 + .5) ** 2 + (ys - size / 2 + .5) ** 2) / (size / 2)
    a = np.clip(1 - r, 0, 1) ** power
    arr = (a[..., None] * np.array(color, np.float32)).astype(np.uint8)
    return pygame.surfarray.make_surface(np.ascontiguousarray(arr.swapaxes(0, 1)))


def grain(surf, amount=.12):
    px3 = pygame.surfarray.pixels3d(surf)
    n = rng.random(px3.shape[:2], dtype=np.float32)
    px3[:] = np.clip(px3 * (1 - amount / 2 + amount * n)[..., None], 0, 255).astype(np.uint8)
    del px3


def make_demon(kind, pose):
    imp = kind == "imp"
    if imp:
        dark, mid, light, belly, horn, eye = (54, 22, 16), (128, 62, 36), (206, 126, 80), (214, 156, 108), (232, 214, 170), (255, 230, 80)
    else:
        dark, mid, light, belly, horn, eye = (26, 4, 8), (98, 18, 24), (184, 62, 52), (164, 54, 46), (238, 224, 190), (255, 150, 30)
    k = 8
    surf = pygame.Surface((100 * k, 150 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    d.ellipse((0, 0, 0, 105), (10, 139, 80, 10))
    lift = {"a": (6, 0), "b": (0, 6), "attack": (0, 0)}[pose]
    wide = 0 if imp else 6
    for lx, lf in ((29 - wide // 2, lift[0]), (57 + wide // 2, lift[1])):
        yo = -lf
        shaded_ellipse(d, (lx - 3, 90 + yo, 20 + wide // 2, 36), dark, mid)
        shaded_ellipse(d, (lx - 1, 112 + yo, 16 + wide // 2, 32), dark, mid)
        shaded_ellipse(d, (lx - 6, 134 + yo, 26 + wide // 2, 10), dark, light)
        for cx in (lx - 5, lx + 4, lx + 13):
            d.polygon(horn, [(cx, 142 + yo), (cx + 3, 142 + yo), (cx + 1.5, 148 + yo)])
    sp = 0 if imp else 1
    d.polygon(dark, [(20 - 6 * sp, 52), (2 - 7 * sp, 28 - 6 * sp), (32, 44)])
    d.polygon(dark, [(80 + 6 * sp, 52), (98 + 7 * sp, 28 - 6 * sp), (68, 44)])
    shaded_ellipse(d, (14 - wide // 2, 38, 72 + wide, 78), dark, mid)
    shaded_ellipse(d, (28, 64, 44, 46), mid, belly)
    shaded_ellipse(d, (24, 44, 26, 26), mid, light)
    shaded_ellipse(d, (50, 44, 26, 26), mid, light)
    for i in range(3):
        d.line(dark, (32, 78 + i * 8), (68, 78 + i * 8), 1.1)
    d.line(dark, (50, 66), (50, 110), 1.0)
    if pose == "attack":
        hands = ((10, 20), (90, 20))
        elbows = ((4, 42), (96, 42))
    else:
        hands = ((12, 108), (88, 108))
        elbows = ((6, 78), (94, 78))
    for sh, el, ha in ((20, elbows[0], hands[0]), (80, elbows[1], hands[1])):
        sy = 52
        for a, b, wd in (((sh, sy), el, 13 + wide // 2), (el, ha, 11 + wide // 2)):
            d.line(dark, a, b, wd)
            d.line(mid, (a[0] - 1, a[1] - 1), (b[0] - 1, b[1] - 1), wd * .62)
            d.line(light, (a[0] - 2, a[1] - 2), (b[0] - 2, b[1] - 2), wd * .22)
            d.circle(dark, b, wd / 2)
        sgn = -1 if ha[0] < 50 else 1
        for kk in (-1, 0, 1):
            d.line(horn, ha, (ha[0] + sgn * 4 + kk * 5, ha[1] + 11), 2.0)
    shaded_ellipse(d, (29, 4, 42, 42), dark, mid)
    hs = 1.0 if imp else 1.6
    for sgn, bx in ((-1, 33), (1, 67)):
        d.polygon(horn, [(bx - sgn * 5, 18), (bx + sgn * 14 * hs, 0 - 8 * (hs - 1)), (bx + sgn * 2, 10)])
        d.line((190, 176, 140), (bx - sgn * 3, 14), (bx + sgn * 12 * hs, 1 - 8 * (hs - 1)), 1.4)
    d.polygon(dark, [(34, 20), (47, 25), (47, 28), (32, 25)])
    d.polygon(dark, [(66, 20), (53, 25), (53, 28), (68, 25)])
    for ex in (39, 61):
        d.circle((255, 150, 40, 90), (ex, 26), 6.5)
        d.circle(eye, (ex, 26), 3.4)
        d.circle((90, 0, 0), (ex, 26), 1.3)
    open_h = 17 if pose == "attack" else 10
    d.ellipse((28, 2, 4), (36, 34, 28, open_h))
    for fx in (39, 45, 51, 57):
        d.polygon((238, 234, 220), [(fx - 2.2, 35), (fx + 2.2, 35), (fx, 41)])
        d.polygon((238, 234, 220), [(fx - 2.2, 34 + open_h - 1), (fx + 2.2, 34 + open_h - 1), (fx, 34 + open_h - 7)])
    if pose == "attack":
        d.circle((220, 70, 10, 150), (50, 18), 11)
        d.circle((255, 160, 40), (50, 18), 7)
        d.circle((255, 240, 170), (50, 18), 3.6)
    out = pygame.transform.smoothscale(surf, (400, 600))
    grain(out, .16)
    return out


def make_corpse(kind):
    k = 6
    surf = pygame.Surface((120 * k, 40 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    shaded_ellipse(d, (4, 6, 112, 30), (60, 3, 6), (150, 14, 14), 8, .5, .5)
    skin = {"imp": (130, 64, 36), "brute": (98, 20, 26), "wraith": (70, 104, 160),
            "spitter": (70, 122, 40), "boss": (104, 34, 128), "boss2": (150, 40, 18)}[kind]
    shaded_ellipse(d, (30, 8, 56, 22), tuple(c // 2 for c in skin), skin)
    for i in range(3):
        d.line((236, 224, 190), (44 + i * 9, 12), (46 + i * 9, 22), 1.4)
    d.polygon((232, 214, 170), [(78, 12), (92, 2), (84, 16)])
    for gx, gy in ((10, 14), (100, 22), (20, 28), (92, 10), (60, 30)):
        d.circle((160, 20, 18), (gx, gy), 2.4)
    out = pygame.transform.smoothscale(surf, (360, 120))
    grain(out, .12)
    return out


def make_wraith(kind, pose):
    """Fast, pale, floating specter with claws."""
    k = 6
    surf = pygame.Surface((100 * k, 150 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    dark, mid, light = (14, 22, 50), (60, 98, 158), (168, 210, 248)
    sway = {"a": -4, "b": 4, "attack": 0}[pose]
    d.ellipse((0, 0, 0, 70), (26, 141, 48, 7))

    def robe(inset, col):
        pts = [(20 + inset, 50), (80 - inset, 50), (91 - inset, 100), (84 - inset, 130 + sway * .3),
               (74 - inset * .6, 114), (66 - inset * .4, 138 - sway), (58, 118), (50, 140 + sway),
               (42, 118), (34 + inset * .4, 136 + sway), (26 + inset * .6, 114), (16 + inset, 130 - sway * .3),
               (9 + inset, 100)]
        d.polygon(col, pts)

    robe(0, dark)
    robe(7, tuple(int(c * .8) for c in mid))
    robe(17, mid)
    robe(29, tuple(int(c * .75) for c in light))
    if pose == "attack":
        hands, elbows = ((8, 30), (92, 30)), ((5, 58), (95, 58))
    else:
        hands, elbows = ((8, 98 + sway), (92, 98 - sway)), ((8, 72), (92, 72))
    for sh, el, ha in (((26, 56), elbows[0], hands[0]), ((74, 56), elbows[1], hands[1])):
        for a, b, wd in ((sh, el, 8), (el, ha, 6.5)):
            d.line(dark, a, b, wd)
            d.line(mid, (a[0] - .8, a[1] - .8), (b[0] - .8, b[1] - .8), wd * .45)
        sgn = -1 if ha[0] < 50 else 1
        for kk in (-1, 0, 1):
            d.line((226, 236, 250), ha, (ha[0] + sgn * 3 + kk * 5, ha[1] + 13), 1.8)
    shaded_ellipse(d, (26, 4, 48, 50), dark, mid)                   # hood
    shaded_ellipse(d, (35, 17, 30, 30), (110, 130, 166), (230, 240, 252))   # pale skull face
    for ex in (42.5, 57.5):
        d.ellipse((6, 10, 22), (ex - 4.6, 25.5, 9.2, 11))
        d.circle((90, 230, 255, 90), (ex, 31), 6)
        d.circle((150, 255, 255), (ex, 31), 2.6)
    d.polygon((60, 70, 96), [(50, 36), (47, 42), (53, 42)])
    mo = 9 if pose == "attack" else 4
    d.ellipse((24, 10, 22), (41, 43, 18, mo))
    for tx in (43, 47, 51, 55):
        d.line((236, 240, 250), (tx, 43), (tx, 43 + mo * .8), 1.0)
    out = pygame.transform.smoothscale(surf, (400, 600))
    grain(out, .14)
    return out


def make_spitter(kind, pose):
    """Squat acid-spitting brute with a glowing belly sac."""
    k = 6
    surf = pygame.Surface((100 * k, 150 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    dark, mid, light, belly = (16, 38, 12), (64, 116, 34), (150, 204, 78), (208, 214, 132)
    d.ellipse((0, 0, 0, 105), (6, 138, 88, 10))
    lift = {"a": (5, 0), "b": (0, 5), "attack": (0, 0)}[pose]
    for fx, lf in ((10, lift[0]), (58, lift[1])):
        shaded_ellipse(d, (fx - 2, 94 - lf, 34, 44), dark, mid)
        shaded_ellipse(d, (fx, 124 - lf, 32, 20), dark, mid)
        for tx in (fx + 3, fx + 12, fx + 21):
            d.polygon((226, 218, 172), [(tx, 139 - lf), (tx + 5, 139 - lf), (tx + 2.5, 147 - lf)])
    shaded_ellipse(d, (6, 44, 88, 80), dark, mid)
    shaded_ellipse(d, (22, 66, 56, 52), mid, belly)
    d.circle((120, 255, 100, 80), (50, 92), 15)                       # glowing acid sac
    d.circle((190, 255, 150, 170), (50, 92), 7.5)
    for sh, el, ha in (((14, 62), (3, 86), (8, 108)), ((86, 62), (97, 86), (92, 108))):
        for a, b, wd in ((sh, el, 12), (el, ha, 10)):
            d.line(dark, a, b, wd)
            d.line(mid, (a[0] - 1, a[1] - 1), (b[0] - 1, b[1] - 1), wd * .55)
        d.circle(dark, ha, 6)
        for kk in (-1, 0, 1):
            d.line((226, 218, 172), ha, (ha[0] + kk * 4, ha[1] + 10), 1.8)
    shaded_ellipse(d, (16, 14, 68, 56), dark, mid)
    for ex in (22, 60):
        shaded_ellipse(d, (ex, 4, 18, 18), (110, 100, 16), (252, 232, 80))
        d.ellipse((12, 10, 6), (ex + 6.5, 7, 5, 12))
    oh = 24 if pose == "attack" else 12
    d.ellipse((50, 4, 8), (24, 44, 52, oh))
    d.ellipse((120, 255, 90), (30, 46 + oh * .3, 40, oh * .6))
    for fx in (30, 38, 46, 54, 62, 69):
        d.polygon((236, 232, 214), [(fx - 2.4, 45), (fx + 2.4, 45), (fx, 52)])
        d.polygon((236, 232, 214), [(fx - 2.4, 44 + oh), (fx + 2.4, 44 + oh), (fx, 44 + oh - 7)])
    for wx, wy in ((18, 56), (78, 58), (30, 80), (72, 84), (46, 54), (12, 90), (86, 98)):
        d.circle(light, (wx, wy), 2.4)
    if pose == "attack":
        d.circle((120, 255, 90, 110), (50, 50), 13)
        d.circle((210, 255, 170), (50, 50), 6)
    out = pygame.transform.smoothscale(surf, (400, 600))
    grain(out, .16)
    return out


def make_boss(kind, pose):
    """The Hollow King: crowned, horned, armored overlord."""
    k = 6
    surf = pygame.Surface((100 * k, 150 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    dark, mid, light = (28, 6, 42), (104, 34, 128), (176, 98, 208)
    plate_d, plate_l, gold = (38, 38, 56), (156, 160, 190), (230, 180, 58)
    if kind == "boss2":                      # the Ashen Sovereign: charred, ember-red, bone-white crown
        dark, mid, light = (40, 8, 6), (150, 40, 18), (244, 130, 64)
        plate_d, plate_l, gold = (24, 24, 28), (128, 124, 132), (255, 240, 210)
    d.ellipse((0, 0, 0, 115), (2, 139, 96, 11))
    d.polygon((46, 12, 34), [(0, 148), (100, 148), (97, 52), (3, 52)])             # cape
    d.polygon((84, 26, 70), [(9, 148), (91, 148), (87, 58), (13, 58)])
    lift = {"a": (5, 0), "b": (0, 5), "attack": (0, 0)}[pose]
    for lx, lf in ((22, lift[0]), (56, lift[1])):
        shaded_ellipse(d, (lx, 92 - lf, 26, 40), dark, mid)
        shaded_ellipse(d, (lx - 3, 112 - lf, 32, 30), plate_d, plate_l)
        shaded_ellipse(d, (lx - 5, 134 - lf, 36, 12), plate_d, plate_l)
        d.polygon(gold, [(lx + 9, 108 - lf), (lx + 17, 108 - lf), (lx + 13, 98 - lf)])
    shaded_ellipse(d, (12, 38, 76, 80), dark, mid)
    shaded_ellipse(d, (24, 46, 52, 46), plate_d, plate_l)                           # chest plate
    d.circle((255, 150, 40, 80), (50, 70), 14)                                      # burning core
    d.circle((255, 210, 100), (50, 70), 7.5)
    d.circle((255, 252, 214), (50, 70), 3.4)
    d.rect(gold, (18, 104, 64, 7), 0, 2)
    d.rect(gold, (46, 100, 8, 15), 0, 2)
    if pose == "attack":
        hands, elbows = ((8, 24), (92, 24)), ((2, 46), (98, 46))
    else:
        hands, elbows = ((8, 104), (92, 104)), ((4, 76), (96, 76))
    for sh, el, ha in (((20, 50), elbows[0], hands[0]), ((80, 50), elbows[1], hands[1])):
        for a, b, wd in ((sh, el, 15), (el, ha, 12)):
            d.line(dark, a, b, wd)
            d.line(mid, (a[0] - 1.2, a[1] - 1.2), (b[0] - 1.2, b[1] - 1.2), wd * .6)
            d.line(light, (a[0] - 2.2, a[1] - 2.2), (b[0] - 2.2, b[1] - 2.2), wd * .2)
        d.circle(plate_d, ha, 8)
        sgn = -1 if ha[0] < 50 else 1
        for kk in (-1, 0, 1):
            d.line((236, 224, 190), ha, (ha[0] + sgn * 4 + kk * 5, ha[1] + 12), 2.4)
    for sx_, sgn in ((4, -1), (62, 1)):                                              # pauldrons
        shaded_ellipse(d, (sx_, 34, 34, 28), plate_d, plate_l)
        cxp = sx_ + 17
        d.polygon(gold, [(cxp - 6, 38), (cxp + 6, 38), (cxp + sgn * 3, 16)])
    shaded_ellipse(d, (28, 8, 44, 42), dark, mid)                                    # head
    for sgn, bx in ((-1, 31), (1, 69)):                                              # great horns
        d.polygon((236, 224, 188), [(bx - sgn * 5, 22), (bx + sgn * 16, 4), (bx + sgn * 22, 18), (bx + sgn * 2, 12)])
        d.line((186, 170, 132), (bx - sgn * 2, 17), (bx + sgn * 19, 8), 1.4)
    for cx_ in (34, 42, 50, 58, 66):                                                 # crown
        d.polygon(gold, [(cx_ - 3.5, 14), (cx_ + 3.5, 14), (cx_, 2 + abs(cx_ - 50) * .25)])
    d.rect(gold, (31, 12, 38, 4), 0, 1)
    for ex in (39, 61):
        d.polygon((10, 0, 6), [(ex - 7, 24), (ex + 7, 24), (ex + (4 if ex < 50 else -4), 30)])
        d.circle((255, 120, 20, 90), (ex, 27), 7)
        d.circle((255, 230, 120), (ex, 27), 3.4)
    oh = 14 if pose == "attack" else 7
    d.ellipse((40, 2, 8), (36, 36, 28, oh))
    for fx in (39, 45, 51, 57):
        d.polygon((238, 234, 220), [(fx - 2.2, 36), (fx + 2.2, 36), (fx, 42)])
        d.polygon((238, 234, 220), [(fx - 2.2, 35 + oh), (fx + 2.2, 35 + oh), (fx, 35 + oh - 6)])
    if pose == "attack":
        d.circle((200, 80, 255, 110), (50, 40), 12)
        d.circle((240, 200, 255), (50, 40), 5.5)
    out = pygame.transform.smoothscale(surf, (400, 600))
    grain(out, .16)
    return out


def make_pool():
    k = 6
    surf = pygame.Surface((100 * k, 34 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    shaded_ellipse(d, (2, 2, 96, 30), (58, 2, 4), (140, 12, 12), 9, .5, .5)
    out = pygame.transform.smoothscale(surf, (300, 102))
    return out


def make_pickup(kind):
    k = 8
    surf = pygame.Surface((48 * k, 36 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    d.ellipse((0, 0, 0, 100), (2, 28, 44, 7))
    if kind == "health":
        d.rect((120, 120, 114), (4, 6, 40, 26), 0, 4)
        d.rect((232, 232, 226), (4, 4, 40, 25), 0, 4)
        d.rect((250, 250, 245), (6, 6, 36, 8), 0, 3)
        d.rect((60, 60, 60), (4, 4, 40, 25), 1.2, 4)
        d.rect((196, 20, 20), (20, 8, 8, 18))
        d.rect((196, 20, 20), (13, 14.5, 22, 7))
    else:
        d.rect((70, 40, 16), (3, 8, 42, 24), 0, 3)
        d.rect((122, 74, 34), (3, 6, 42, 22), 0, 3)
        d.rect((150, 96, 44), (5, 8, 38, 6), 0, 2)
        for i in range(5):
            x = 8 + i * 7.6
            d.rect((204, 172, 70), (x, 14, 5, 12), 0, 1)
            d.rect((206, 40, 30), (x, 8, 5, 7), 0, 1)
        d.rect((40, 22, 8), (3, 6, 42, 22), 1.2, 3)
    out = pygame.transform.smoothscale(surf, (192, 144))
    grain(out, .08)
    return out


def make_torch_pole():
    k = 8
    surf = pygame.Surface((24 * k, 90 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    d.rect((60, 38, 20), (9, 12, 6, 78))
    d.rect((112, 76, 40), (9.5, 12, 2.2, 78))
    d.rect((40, 32, 28), (3, 8, 18, 5), 0, 2)
    d.polygon((60, 50, 44), [(2, 6), (22, 6), (18, 14), (6, 14)])
    d.rect((90, 78, 66), (2, 6, 20, 2.5), 0, 1)
    out = pygame.transform.smoothscale(surf, (96, 360))
    grain(out, .1)
    return out


def make_pike():
    k = 8
    surf = pygame.Surface((28 * k, 100 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    d.rect((92, 74, 52), (12.5, 18, 3.4, 82))
    d.rect((140, 112, 80), (13, 18, 1.2, 82))
    shaded_ellipse(d, (6, 2, 16, 16), (150, 138, 112), (236, 226, 198), 8)
    d.rect((216, 206, 176), (9, 14, 10, 6), 0, 2)
    for ex in (10.2, 15.8):
        d.circle((22, 4, 4), (ex, 9.5), 2.1)
        d.circle((255, 70, 20), (ex, 9.5), .6)
    for tx in (10.5, 12.5, 14.5, 16.5):
        d.line((70, 58, 46), (tx, 15), (tx, 19.5), .6)
    d.line((140, 12, 12), (14.3, 20), (14.6, 60), 1.4)
    d.circle((140, 12, 12), (14.6, 61), 1.2)
    out = pygame.transform.smoothscale(surf, (112, 400))
    grain(out, .1)
    return out


def make_flame(seed):
    r = random.Random(seed)
    k = 6
    surf = pygame.Surface((40 * k, 70 * k))
    d = Draw(surf, k)

    def blob(col, s):
        w = r.uniform(.85, 1.0) * s
        pts = [(20 - 12 * w, 62), (20 - 10 * w, 46), (20 - 5 * w, 30 + r.uniform(-4, 4)),
               (20 + r.uniform(-3, 3), 4 + r.uniform(0, 8)), (20 + 5 * w, 30 + r.uniform(-4, 4)),
               (20 + 10 * w, 46), (20 + 12 * w, 62)]
        d.polygon(col, pts)

    blob((150, 40, 6), 1.0)
    blob((232, 104, 18), .78)
    blob((255, 190, 60), .52)
    blob((255, 246, 190), .28)
    return pygame.transform.smoothscale(surf, (60, 105))


def tube(d, x0, y0, w0, x1, y1, w1, col, slices=12):
    """A shaded cylinder running from a wide near end (x0, y0) to a narrow far end (x1, y1)."""
    for i in range(slices):
        u0 = -1 + 2 * i / slices
        u1 = -1 + 2 * (i + 1) / slices
        um = (u0 + u1) / 2
        sh = 0.30 + 0.95 * max(0.0, math.cos((um + 0.5) * 1.15)) ** 1.5
        c = tuple(max(0, min(255, int(v * sh))) for v in col)
        d.polygon(c, [(x0 + u0 * w0 / 2, y0), (x0 + u1 * w0 / 2, y0),
                      (x1 + u1 * w1 / 2, y1), (x1 + u0 * w1 / 2, y1)])


def make_weapon():
    k = U * 2
    surf = pygame.Surface((int(120 * k), int(170 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    steel = (98, 108, 126)
    d.polygon((52, 34, 22), [(22, 170), (34, 118), (86, 118), (98, 170)])
    d.polygon((92, 58, 32), [(32, 170), (42, 122), (78, 122), (88, 170)])
    tube(d, 60, 124, 34, 60, 28, 22, steel)                      # barrel, narrowing into the distance
    tube(d, 60, 36, 23.4, 60, 28, 22.4, (42, 46, 56), 8)         # muzzle band
    d.polygon((190, 198, 214), [(58.6, 124), (61.4, 124), (60.7, 30), (59.3, 30)])   # top rib
    d.polygon((30, 32, 40), [(58.4, 28), (61.6, 28), (60.9, 16), (59.1, 16)])        # front sight
    d.polygon((46, 52, 64), [(38, 144), (82, 144), (77, 104), (43, 104)])            # receiver
    d.polygon((98, 108, 128), [(42, 144), (60, 144), (59, 106), (46, 106)])
    d.polygon((150, 160, 180), [(46, 106), (59, 106), (59, 109), (46, 109)])
    d.polygon((20, 22, 28), [(60, 106), (76, 106), (80, 144), (60, 144)])
    shaded_ellipse(d, (26, 128, 68, 44), (38, 30, 28), (110, 90, 78), 8)
    d.rect((20, 16, 14), (26, 150, 68, 20))
    return pygame.transform.smoothscale(surf, (int(120 * U), int(170 * U)))


def make_flash():
    s = radial_surface(256, (255, 190, 90), 1.6)
    d = Draw(s, 2.56)
    d.polygon((255, 230, 140), [(50, 6), (58, 40), (82, 30), (62, 56), (94, 70), (50, 62), (6, 70), (38, 56), (18, 30), (42, 40)])
    d.polygon((255, 252, 220), [(50, 28), (55, 48), (70, 56), (50, 60), (30, 56), (45, 48)])
    return s


MINI_FRAMES = 8


def make_shotgun():
    k = U * 2
    surf = pygame.Surface((int(130 * k), int(170 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    steel = (92, 100, 118)
    d.polygon((52, 34, 22), [(18, 170), (30, 116), (100, 116), (112, 170)])
    d.polygon((92, 58, 32), [(29, 170), (40, 120), (90, 120), (101, 170)])
    tube(d, 45, 118, 28, 53, 26, 21, steel)                    # twin barrels converge toward the target
    tube(d, 85, 118, 28, 77, 26, 21, steel)
    d.polygon((176, 140, 60), [(62, 118), (68, 118), (66, 26), (64, 26)])        # brass rib
    tube(d, 53, 34, 21.8, 53, 26, 21.2, (42, 46, 56), 8)
    tube(d, 77, 34, 21.8, 77, 26, 21.2, (42, 46, 56), 8)
    d.polygon((30, 32, 40), [(64, 26), (66, 26), (65.6, 14), (64.4, 14)])
    d.polygon((84, 50, 24), [(30, 122), (100, 122), (94, 68), (36, 68)])              # wooden fore-end
    d.polygon((136, 92, 48), [(36, 120), (70, 120), (66, 70), (42, 70)])
    for i in range(4):
        d.line((70, 40, 16), (44 + i * 6, 116), (52 + i * 3.6, 74), 0.7)
    d.polygon((60, 66, 80), [(28, 142), (102, 142), (94, 116), (36, 116)])           # receiver
    d.polygon((126, 134, 154), [(32, 142), (66, 142), (62, 118), (40, 118)])
    for hx in (42, 80):                                                              # hammers
        d.polygon((40, 44, 52), [(hx, 116), (hx + 9, 116), (hx + 7, 105), (hx + 2, 105)])
    shaded_ellipse(d, (24, 106, 82, 46), (38, 30, 28), (110, 90, 78), 8)
    d.rect((20, 16, 14), (26, 132, 78, 38))
    return pygame.transform.smoothscale(surf, (int(130 * U), int(170 * U)))


def make_goldpair():
    """One golden pistol (the game draws it twice, mirrored): slide, rib, grip and sights."""
    k = U * 2
    surf = pygame.Surface((int(100 * k), int(170 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    gold, gold_d = (232, 182, 58), (150, 104, 24)
    d.polygon((52, 34, 22), [(16, 170), (32, 138), (76, 138), (88, 170)])                  # sleeve
    d.polygon((92, 58, 32), [(26, 170), (40, 142), (70, 142), (78, 170)])
    d.polygon((40, 30, 26), [(36, 150), (47, 112), (70, 112), (63, 150)])                  # grip
    d.polygon((96, 62, 40), [(41, 148), (50, 116), (58, 116), (50, 148)])
    for i in range(4):
        d.line((24, 18, 14), (40 + i * 1.6, 142 - i * 6), (60 + i * 1.2, 142 - i * 6), 0.8)
    d.polygon(gold, [(44, 118), (44, 140), (50, 144), (56, 132), (54, 118)])               # trigger guard
    d.polygon((40, 30, 26), [(47, 121), (47, 136), (51, 139), (53, 131), (51, 121)])
    tube(d, 52, 118, 30, 58, 34, 17, gold)                                                  # slide
    tube(d, 58, 38, 17, 58.6, 28, 12, (36, 38, 46), 8)                                      # muzzle
    d.polygon((255, 238, 170), [(51.6, 118), (53.4, 118), (58.4, 36), (57.6, 36)])         # top rib
    d.line(gold_d, (45, 112), (55, 52), 0.9)                                                # engraving
    d.line(gold_d, (62, 112), (62, 58), 0.9)
    d.polygon(gold_d, [(60, 120), (66, 120), (64, 108), (61, 108)])                         # hammer
    d.polygon((40, 34, 24), [(58, 28), (59.2, 28), (58.8, 20), (58.4, 20)])                 # front sight
    d.rect((20, 18, 14), (22, 160, 54, 10))
    return pygame.transform.smoothscale(surf, (int(100 * U), int(170 * U)))


def make_flamer():
    k = U * 2
    surf = pygame.Surface((int(120 * k), int(170 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    steel, brass = (86, 92, 106), (206, 150, 52)
    d.polygon((52, 34, 22), [(22, 170), (34, 122), (86, 122), (98, 170)])
    d.polygon((92, 58, 32), [(32, 170), (42, 126), (78, 126), (88, 170)])
    tube(d, 22, 170, 34, 26, 104, 26, (170, 40, 34))                                       # fuel canister
    d.ellipse((60, 14, 12), (13, 98, 26, 9), 2)
    d.line((30, 30, 34), (36, 112), (54, 78), 3.6)                                          # fuel hose
    tube(d, 60, 128, 38, 60, 44, 26, steel)                                                # main pipe
    for yy, ww in ((110, 40), (86, 36), (62, 30)):                                         # brass collars
        d.ellipse(brass, (60 - ww / 2, yy - 4, ww, 9), 3)
        d.ellipse((250, 210, 130), (60 - ww / 2 + 2, yy - 3, ww - 4, 3), 1)
    tube(d, 60, 48, 26, 60, 30, 15, brass, 10)                                             # nozzle
    d.ellipse((20, 14, 10), (53, 24, 14, 9))
    d.polygon((190, 198, 214), [(58.6, 126), (61.4, 126), (60.7, 48), (59.3, 48)])
    d.circle((255, 170, 50, 140), (60, 21), 6)                                              # pilot flame
    d.circle((255, 236, 170), (60, 21), 2.6)
    d.rect((20, 16, 14), (26, 150, 68, 20))
    return pygame.transform.smoothscale(surf, (int(120 * U), int(170 * U)))


def make_minigun(frame):
    k = U * 2
    surf = pygame.Surface((int(150 * k), int(180 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    ph = frame / MINI_FRAMES * (math.pi / 3)
    cx, base_y, tip_y, R0, R1 = 75, 114, 26, 25, 19
    d.polygon((52, 34, 22), [(22, 180), (36, 120), (114, 120), (128, 180)])
    d.polygon((92, 58, 32), [(34, 180), (46, 124), (104, 124), (116, 180)])
    bars = sorted((math.cos(ph + i * math.pi / 3), math.sin(ph + i * math.pi / 3)) for i in range(6))
    for depth, side in bars:                     # six rotating barrels, back ones first
        shade = 0.55 + 0.45 * (depth + 1) / 2
        col = tuple(int(c * shade) for c in (100, 110, 128))
        yo = -depth * 7
        tube(d, cx + R0 * side, base_y + yo, 11, cx + R1 * side, tip_y + yo * 0.55, 8.4, col, 8)
    for t in (0.2, 0.55, 0.9):                   # clamp rings, shrinking with distance
        y = tip_y + (base_y - tip_y) * t
        R = R1 + (R0 - R1) * t + 8
        d.ellipse((30, 32, 40), (cx - R, y - 5, 2 * R, 11), 3.4)
        d.ellipse((120, 128, 148), (cx - R + 1, y - 5, 2 * R - 2, 5), 1.2)
    d.polygon((44, 48, 56), [(cx - 36, 152), (cx + 36, 152), (cx + 31, 106), (cx - 31, 106)])   # motor housing
    d.polygon((88, 96, 112), [(cx - 32, 152), (cx - 6, 152), (cx - 6, 108), (cx - 27, 108)])
    shaded_ellipse(d, (cx + 24, 112, 34, 40), (110, 76, 24), (224, 184, 72), 8)                 # ammo drum
    for i in range(4):
        d.line((90, 56, 20), (cx + 28, 120 + i * 8), (cx + 54, 120 + i * 8), 0.9)
    shaded_ellipse(d, (34, 128, 82, 46), (38, 30, 28), (110, 90, 78), 8)
    d.rect((20, 16, 14), (30, 154, 90, 26))
    return pygame.transform.smoothscale(surf, (int(150 * U), int(180 * U)))


def make_pk_gun(kind):
    """Side view of a weapon lying on the floor."""
    k = 6
    surf = pygame.Surface((120 * k, 44 * k), pygame.SRCALPHA)
    d = Draw(surf, k)
    d.ellipse((0, 0, 0, 110), (6, 34, 108, 9))
    if kind == "shotgun":
        d.polygon((92, 56, 30), [(2, 20), (40, 14), (40, 30), (6, 36)])
        d.polygon((140, 92, 48), [(4, 21), (38, 16), (38, 20), (5, 25)])
        for yy in (13, 21):
            d.rect((50, 56, 70), (36, yy, 82, 7), 0, 2)
            d.rect((150, 160, 182), (38, yy + 1, 78, 1.8))
        d.rect((176, 140, 60), (36, 19.4, 82, 1.6))
        d.rect((96, 62, 30), (62, 12, 30, 18), 0, 5)
        d.rect((70, 76, 92), (36, 12, 16, 18), 0, 3)
    elif kind == "minigun":
        for yy in (9, 15, 21):
            d.rect((60, 68, 84), (52, yy, 64, 5.4), 0, 2)
            d.rect((160, 170, 190), (54, yy + 0.8, 60, 1.4))
        for xx in (66, 88, 108):
            d.rect((32, 36, 44), (xx, 7, 3.4, 20), 0, 1)
        d.rect((46, 50, 62), (8, 6, 46, 26), 0, 5)
        d.rect((96, 104, 124), (10, 8, 42, 6), 0, 3)
        d.rect((24, 26, 32), (8, 6, 46, 26), 1.2, 5)
        d.rect((30, 32, 40), (22, 28, 10, 8), 0, 2)
        for i in range(5):
            d.rect((214, 176, 74), (14 + i * 7, 20, 5, 9), 0, 1)
            d.rect((190, 44, 30), (14 + i * 7, 16, 5, 5), 0, 1)
    elif kind == "goldpair":
        for oy in (4, 19):
            d.rect((150, 104, 24), (18, oy + 2, 74, 11), 0, 3)
            d.rect((232, 182, 58), (18, oy, 74, 9), 0, 3)
            d.rect((255, 238, 170), (22, oy + 1, 66, 1.8))
            d.rect((36, 38, 46), (90, oy + 2, 20, 5), 0, 2)
            d.polygon((40, 30, 26), [(22, oy + 9), (40, oy + 9), (34, oy + 20), (18, oy + 20)])
            d.line((176, 130, 40), (50, oy + 5), (80, oy + 5), 1)
    elif kind == "flamer":
        d.rect((120, 26, 22), (8, 8, 36, 24), 0, 9)
        d.rect((190, 60, 46), (10, 10, 32, 8), 0, 4)
        d.rect((70, 76, 90), (42, 15, 56, 9), 0, 3)
        for xx in (56, 72):
            d.rect((206, 150, 52), (xx, 12, 5, 15), 0, 1)
        d.polygon((206, 150, 52), [(98, 13), (116, 17), (116, 25), (98, 28)])
        d.circle((255, 160, 40, 150), (117, 21), 5)
        d.circle((255, 236, 170), (117, 21), 2)
    out = pygame.transform.smoothscale(surf, (192, 70))
    grain(out, .08)
    return out


SPR = {}
_DEMON_FN = {"imp": make_demon, "brute": make_demon, "wraith": make_wraith,
             "spitter": make_spitter, "boss": make_boss, "boss2": make_boss}


def build_sprites(kind):
    """Pre-renders a monster's sprites the first time a level needs it."""
    if (kind, "a") in SPR:
        return
    fn = _DEMON_FN[kind]
    for pose in ("a", "b", "attack"):
        SPR[(kind, pose)] = fn(kind, pose)
        hurt = SPR[(kind, pose)].copy()
        hurt.fill((110, 100, 100), special_flags=pygame.BLEND_RGB_ADD)
        SPR[(kind, pose, "hurt")] = hurt
    SPR[(kind, "corpse")] = make_corpse(kind)


SPR["pk_shotgun"] = make_pk_gun("shotgun")
SPR["pk_minigun"] = make_pk_gun("minigun")
SPR["pool"] = make_pool()
SPR["health"], SPR["ammo"] = make_pickup("health"), make_pickup("ammo")
SPR["pole"], SPR["pike"] = make_torch_pole(), make_pike()
RUNE_RGB = [(230, 60, 50), (70, 220, 90), (70, 130, 255), (255, 205, 60)]
RUNE_NAME = ["RED", "GREEN", "BLUE", "GOLD"]
RUNE_GLOW = [radial_surface(64, tuple(int(v * .7) for v in c), 1.4) for c in RUNE_RGB]
_rune_cache = {}


def rune_img(col, on):
    key = (col, on)
    img = _rune_cache.get(key)
    if img is None:
        k = 6
        surf = pygame.Surface((40 * k, 56 * k), pygame.SRCALPHA)
        d = Draw(surf, k)
        c = RUNE_RGB[col]
        gem = c if on else tuple(v // 3 for v in c)
        d.ellipse((0, 0, 0, 100), (3, 50, 34, 5))
        d.polygon((70, 66, 78), [(8, 54), (32, 54), (28, 34), (12, 34)])               # stone pedestal
        d.polygon((110, 102, 114), [(14, 52), (26, 52), (25, 38), (15, 38)])
        d.rect((50, 54, 60), (10, 33, 20, 3), 0, 1)
        if on:
            d.circle((*c, 90), (20, 20), 16)
        d.polygon(gem, [(20, 4), (31, 20), (20, 35), (9, 20)])                           # crystal
        d.polygon(lerpc(gem, (255, 255, 255), .45), [(20, 4), (31, 20), (20, 20)])
        d.polygon(lerpc(gem, (0, 0, 0), .35), [(20, 20), (31, 20), (20, 35)])
        d.line((232, 220, 196), (20, 4), (31, 20), 1)
        d.line((232, 220, 196), (31, 20), (20, 35), 1)
        d.line((232, 220, 196), (20, 35), (9, 20), 1)
        d.line((232, 220, 196), (9, 20), (20, 4), 1)
        if on:
            d.circle((255, 255, 255), (20, 18), 3)
        img = pygame.transform.smoothscale(surf, (160, 224))
        _rune_cache[key] = img
    return img
FLAMES = [make_flame(i) for i in range(6)]
GLOW_ORANGE = radial_surface(128, (70, 30, 10), 1.5)
FIRE_GLOW = radial_surface(128, (255, 120, 30), 1.8)
FIRE_CORE = radial_surface(64, (255, 240, 180), 1.6)
FB = {"orange": (FIRE_GLOW, FIRE_CORE),
      "green": (radial_surface(128, (60, 255, 90), 1.8), radial_surface(64, (210, 255, 200), 1.6)),
      "purple": (radial_surface(128, (170, 60, 255), 1.8), radial_surface(64, (240, 210, 255), 1.6))}
LCOL = {"orange": np.array([1.0, 0.4, 0.12], np.float32), "green": np.array([0.3, 1.0, 0.2], np.float32),
        "purple": np.array([0.7, 0.25, 1.0], np.float32)}
WGLOW = {"shotgun": radial_surface(64, (40, 120, 190), 1.3), "minigun": radial_surface(64, (190, 50, 160), 1.3),
         "goldpair": radial_surface(64, (200, 150, 30), 1.3), "flamer": radial_surface(64, (200, 80, 20), 1.3)}
PK_WEAPON = {"shotgun": 1, "minigun": 2, "goldpair": 3, "flamer": 4}
PK_COL = {"shotgun": (60, 220, 255), "minigun": (255, 90, 220), "goldpair": (255, 210, 60), "flamer": (255, 120, 30)}
SPR["pk_goldpair"] = make_pk_gun("goldpair")
SPR["pk_flamer"] = make_pk_gun("flamer")
WEAPON = make_weapon()
FLASH = make_flash()
WEAPON_DEFS = [
    {"name": "BLASTER", "img": [WEAPON], "need": 1, "cd": 0.35, "kick": 16, "flash": (60, 10),
     "fsize": 1.0, "snd": shot_sound, "muz": 0.09, "noise": 7},
    {"name": "SHOTGUN", "img": [make_shotgun()], "need": 2, "cd": 0.85, "kick": 34, "flash": (65, 8),
     "fsize": 1.7, "snd": shotgun_sound, "muz": 0.12, "noise": 11},
    {"name": "MINIGUN", "img": [make_minigun(i) for i in range(MINI_FRAMES)], "need": 1, "cd": 0.085,
     "kick": 5, "flash": (75, 12), "fsize": 0.8, "snd": mini_sound, "muz": 0.05, "noise": 9},
    {"name": "GOLDEN", "img": [make_goldpair()], "need": 1, "cd": 0.16, "kick": 14, "flash": (0, 0),
     "fsize": 0.8, "snd": gold_sound, "muz": 0.06, "noise": 10},
    {"name": "FLAMER", "img": [make_flamer()], "need": 1, "cd": 0.11, "kick": 3, "flash": (60, 18),
     "fsize": 0.01, "snd": flame_sound, "muz": 0.0, "noise": 9},
]

# ---------------------------------------------------------------- state
px, py, pa = 2.5, 1.7, 0.0
health, ammo, score = 100, 60, 0
fire_cd, hurt_flash, muzzle = 0.0, 0.0, 0.0
cur_weapon, mini_spin, mini_phase, mini_toggle = 0, 0.0, 0.0, 0
owned = [True, False, False, False, False]      # weapons the player has picked up
gold_hand, flame_toggle, flame_t = 0, 0, 0.0
msg_text, msg_t = "", 0.0
REACH = []                        # floor cells reachable from the start of the level
bob = 0.0
t_game = 0.0
show_map = False
game_state = "menu"
resume_ok = False             # true when the menu was opened from a running game
enemies, pickups, fireballs, particles = [], [], [], []
frame_lights = []

DECOR = []
level_idx = 0
level_start_score = 0

PUZ = None      # the puzzle of the current level (or None)
fingers = {}   # active touches: id -> {"role": stick/look/fire/ui, "pos": (x, y), "c": stick centre}


def _et(**kw):
    base = dict(fire=False, fdmg=0, fspd=3.0, fcd=(2.0, 3.0), fmin=1.6, fmax=10.0, fcol="orange",
                spread=(0.0,), keep=0.0, mr=0.25, phspd=0.35)
    base.update(kw)
    return base


ETYPE = {
    "imp": _et(hp=2, speed=.55, hu=.82, rad=.32, reach=.85, mcd=1.2, mdmg=8, pts=250, corpse=.20,
               fire=True, fdmg=10, fspd=3.2, fcd=(2.0, 3.5)),
    "brute": _et(hp=5, speed=.4, hu=1.08, rad=.48, reach=.85, mcd=1.2, mdmg=14, pts=600, corpse=.26,
                 fire=True, fdmg=18, fspd=2.8, fcd=(1.5, 2.6)),
    "wraith": _et(hp=3, speed=1.25, hu=.95, rad=.30, reach=.85, mcd=.8, mdmg=10, pts=400, corpse=.20),
    "spitter": _et(hp=6, speed=.3, hu=.92, rad=.45, reach=.95, mcd=1.4, mdmg=16, pts=700, corpse=.26,
                   fire=True, fdmg=20, fspd=2.2, fcd=(2.2, 3.4), fmax=11.0, fcol="green", keep=3.2),
    "boss": _et(hp=70, speed=.35, hu=1.75, rad=.8, reach=1.3, mcd=1.0, mdmg=28, pts=5000, corpse=.40,
                fire=True, fdmg=18, fspd=3.0, fcd=(1.4, 2.2), fmin=1.0, fmax=14.0, fcol="purple",
                spread=(-0.22, 0.0, 0.22), keep=3.5, mr=0.45),
    "boss2": _et(hp=230, speed=.45, hu=1.85, rad=.85, reach=1.4, mcd=.8, mdmg=34, pts=20000, corpse=.42,
                 fire=True, fdmg=22, fspd=3.4, fcd=(1.0, 1.7), fmin=1.0, fmax=15.0, fcol="orange",
                 spread=(-0.3, -0.15, 0.0, 0.15, 0.3), keep=3.0, mr=0.5, phspd=0.18),
}
BOSSES = ("boss", "boss2")
BOSS_NAME = {"boss": "THE HOLLOW KING", "boss2": "THE ASHEN SOVEREIGN"}
# (health fraction, minions, health drops, ammo drops, message)
BOSS_PHASES = {
    "boss": [(0.66, [("wraith", 3)], 2, 0, "THE HOLLOW KING CALLS HIS WRAITHS!"),
             (0.33, [("spitter", 2), ("imp", 2)], 2, 2, "THE HOLLOW KING IS ENRAGED!")],
    "boss2": [(0.80, [("brute", 2)], 2, 1, "THE ASHEN SOVEREIGN SUMMONS BRUTES!"),
              (0.60, [("wraith", 4)], 2, 2, "HIS ASH WRAITHS RISE!"),
              (0.40, [("spitter", 3), ("imp", 3)], 2, 2, "EMBER SPITTERS ANSWER HIS CALL!"),
              (0.20, [("brute", 2), ("wraith", 3)], 3, 3, "THE SOVEREIGN BURNS WITH RAGE!")]}


def new_enemy(x, y, kind):
    T = ETYPE[kind]
    hp = T["hp"]
    if kind not in BOSSES and level_idx >= 10:        # the deep levels toughen ordinary demons
        hp = max(1, int(round(hp * (1 + 0.05 * (level_idx - 9)))))
    return {"x": x, "y": y, "kind": kind, "hp": hp, "mhp": hp, "r": T["mr"],
            "state": "alive", "awake": kind in BOSSES, "cool": 0.0,
            "fcool": random.uniform(1.0, 2.5), "flash": 0.0, "attack": 0.0,
            "die_t": 0.0, "ph": random.random() * 6.28}


def set_msg(text, secs=3.0):
    global msg_text, msg_t
    msg_text, msg_t = text, secs


def load_level(idx):
    """Loads a level. Hand-made levels keep their layout; generated ones (and all weapon
    pickups) are placed randomly every time, so each playthrough is different."""
    global MAP, MW, MH, MAPARR, DECOR, px, py, pa, enemies, pickups, fireballs, particles
    global level_idx, fire_cd, hurt_flash, muzzle, bob, mini_spin, REACH, PUZ
    L = LEVELS[idx]
    level_idx = idx
    MAP = L["map"]
    MW, MH = len(MAP[0]), len(MAP)
    MAPARR = np.array([[int(c) for c in row] for row in MAP], np.int8)
    px, py, pa = L["start"]
    seen = {(int(px), int(py))}
    stack = list(seen)
    while stack:
        cx, cy = stack.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = cx + dx, cy + dy
            if (nx, ny) not in seen and 0 <= nx < MW and 0 <= ny < MH and MAP[ny][nx] == "0":
                seen.add((nx, ny))
                stack.append((nx, ny))
    REACH = sorted(seen)
    used = {(int(px), int(py))}

    def take(n, min_d):
        pool = [c for c in REACH if c not in used and math.hypot(c[0] + .5 - px, c[1] + .5 - py) >= min_d]
        if len(pool) < n:
            pool = [c for c in REACH if c not in used]
        random.shuffle(pool)
        out = pool[:n]
        used.update(out)
        return out

    def jit(c, j):
        return c[0] + .5 + random.uniform(-j, j), c[1] + .5 + random.uniform(-j, j)

    def torch_spots(n):
        cands = []
        for cx, cy in REACH:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if wall(cx + dx + .5, cy + dy + .5):
                    cands.append((cx + .5 + dx * .32, cy + .5 + dy * .32, "torch"))
        random.shuffle(cands)
        out = []
        for c in cands:
            if len(out) >= n:
                break
            if all(math.hypot(c[0] - o[0], c[1] - o[1]) > 2.6 for o in out):
                out.append(c)
        return out

    if "enemies" in L:                      # hand-made level
        elist, plist, dlist = list(L["enemies"]), list(L["pickups"]), list(L["decor"])
        for x, y, k in elist + plist:
            used.add((int(x), int(y)))
    else:                                   # generated level
        elist, plist, dlist = [], [], []
        if "boss" in L:
            bx, by = L["boss"]
            elist.append((bx, by, L.get("bosskind", "boss")))
            used.add((int(bx), int(by)))
        for kind, n in L["spawn"].items():
            for c in take(n, 6.0):
                x, y = jit(c, .15)
                elist.append((x, y, kind))
        for kind, n in (("ammo", L["ammo"]), ("health", L["health"])):
            for c in take(n, 1.5):
                x, y = jit(c, .2)
                plist.append((x, y, kind))
        for kind, n in (("pike", L["pike"]), ("pool", L["pool"])):
            for c in take(n, 1.0):
                x, y = jit(c, .25)
                dlist.append((x, y, kind))
        dlist += torch_spots(L["torch"])

    newguns = []
    for wi, wname, minlvl in ((1, "shotgun", 0), (2, "minigun", 1), (3, "goldpair", 3), (4, "flamer", 6)):
        if not owned[wi] and idx >= minlvl:                # weapons lie on the floor at random spots
            for c in take(1, 4.0):
                x, y = jit(c, .2)
                plist.append((x, y, wname))
                newguns.append(wname.upper())

    PUZ = None
    ptype = L.get("puzzle")
    if ptype:
        n = {"runes": 3, "order": 3, "timed": 4}[ptype]
        cells = take(n, 3.5)
        its = []
        for c, col in zip(cells, random.sample(range(4), n)):
            x, y = jit(c, .1)
            its.append({"x": x, "y": y, "col": col, "on": False, "near": False, "taken": False})
        PUZ = {"type": ptype, "items": its, "solved": False, "seq": 0, "timer": 0.0, "limit": 0.0}
        if ptype == "order":
            PUZ["order"] = random.sample(range(len(its)), len(its))
        if ptype == "timed":
            worst = 0.0
            for st in its:                                  # longest greedy walk through all switches
                cur, rest, tour = st, [o for o in its if o is not st], 0.0
                while rest:
                    nxt = min(rest, key=lambda o: math.hypot(o["x"] - cur["x"], o["y"] - cur["y"]))
                    tour += math.hypot(nxt["x"] - cur["x"], nxt["y"] - cur["y"])
                    rest.remove(nxt)
                    cur = nxt
                worst = max(worst, tour)
            PUZ["limit"] = worst / MOVE * 1.5 + 8
    for kind in {k for _, _, k in elist} | set(L.get("extra", [])):
        build_sprites(kind)
    DECOR = [{"x": x, "y": y, "kind": k, "ph": random.random() * 6.28} for x, y, k in dlist]
    enemies = [new_enemy(x, y, k) for x, y, k in elist]
    pickups = [{"x": x, "y": y, "kind": k, "taken": False} for x, y, k in plist]
    fireballs, particles = [], []
    fire_cd = hurt_flash = muzzle = bob = 0.0
    mini_spin = 0.0
    fingers.clear()
    if L.get("intro"):
        set_msg(L["intro"], 5.0)
    elif newguns:
        set_msg("A " + " AND A ".join(newguns) + " LIES ON THIS LEVEL - OPEN THE MAP", 6.0)
    elif PUZ:
        set_msg("A PUZZLE IS HIDDEN HERE - OPEN THE MAP", 5.0)


def reset():
    """Start a brand new game from level 1."""
    global health, ammo, score, level_start_score, game_state, show_map, cur_weapon
    health, ammo, score = 100, 60, 0
    level_start_score = 0
    show_map = False
    cur_weapon = 0
    owned[:] = [True, False, False, False, False]
    load_level(0)
    game_state = "play"


def next_level():
    """Go to the next level, keeping score and part of health/ammo."""
    global health, ammo, level_start_score, game_state
    health = min(100, health + 25)
    ammo += 25
    load_level(level_idx + 1)
    level_start_score = score
    game_state = "story"


def restart_level():
    """After dying: replay the current level with full health and fresh ammo."""
    global health, ammo, score, game_state
    health, ammo = 100, 60
    score = level_start_score
    load_level(level_idx)
    game_state = "play"


# ---------------------------------------------------------------- world logic
def wall(x, y):
    ix, iy = int(math.floor(x)), int(math.floor(y))
    return ix < 0 or iy < 0 or ix >= MW or iy >= MH or MAP[iy][ix] != "0"


def blocked(x, y, r):
    return (wall(x - r, y - r) or wall(x + r, y - r) or
            wall(x - r, y + r) or wall(x + r, y + r))


def move(dx, dy):
    global px, py
    if not blocked(px + dx, py, PLAYER_R):
        px += dx
    if not blocked(px, py + dy, PLAYER_R):
        py += dy


def ray(angle):
    """Exact grid raycast for game logic. Returns the distance to the first wall."""
    ca, sa = math.cos(angle), math.sin(angle)
    mx, my = int(math.floor(px)), int(math.floor(py))
    ddx = abs(1.0 / ca) if ca != 0 else 1e30
    ddy = abs(1.0 / sa) if sa != 0 else 1e30
    if ca < 0:
        stepx, sdx = -1, (px - mx) * ddx
    else:
        stepx, sdx = 1, (mx + 1.0 - px) * ddx
    if sa < 0:
        stepy, sdy = -1, (py - my) * ddy
    else:
        stepy, sdy = 1, (my + 1.0 - py) * ddy
    d = MAX_DIST
    for _ in range(64):
        if sdx < sdy:
            d = sdx
            sdx += ddx
            mx += stepx
        else:
            d = sdy
            sdy += ddy
            my += stepy
        if mx < 0 or my < 0 or mx >= MW or my >= MH or MAP[my][mx] != "0":
            break
    return max(0.0001, min(d, MAX_DIST))


def angle_diff(a, b):
    return (a - b + math.pi) % (2 * math.pi) - math.pi


def has_los(e, dist):
    return ray(math.atan2(e["y"] - py, e["x"] - px)) > dist - 0.05


# ---------------------------------------------------------------- 3D renderer
VW = VH = HH = HZ = MAXOFF = 0
pitch = 0.0            # -1 (look down) .. +1 (look up)
view = None
zbuf = None
scale_buf = None
SCALE = 1.0
AMB_WALL = np.array([0.62, 0.52, 0.50], np.float32)
AMB_FLOOR = np.array([0.55, 0.45, 0.42], np.float32)
AMB_CEIL = np.array([0.40, 0.28, 0.27], np.float32)
FOG = np.array([34, 9, 9], np.float32)
_frame_ref = None


def setup_view(scale):
    global VW, VH, HH, MAXOFF, view, zbuf, scale_buf, SCALE, OFFS, COSOFF, DISTM
    global F_ATT, F_KEEP, F_FOGADD, C_ATT, C_KEEP, C_FOGADD
    SCALE = scale
    VW = int(RENDER_W * scale) // 2 * 2
    VH = int(RENDER_H * scale) // 2 * 2
    HH = VH // 2
    MAXOFF = max(2, int(VH * 0.22))      # how far the horizon may move up/down
    view = pygame.Surface((VW, VH))
    scale_buf = None
    zbuf = np.full(VW, MAX_DIST, np.float32)
    xs = (np.arange(VW, dtype=np.float32) + 0.5) / VW
    OFFS = (-FOV / 2 + FOV * xs).astype(np.float32)
    COSOFF = np.cos(OFFS).astype(np.float32)
    k = np.arange(HH + MAXOFF, dtype=np.float32) + 0.5
    rowdist = (0.5 * VH) / k
    DISTM = (rowdist[:, None] / COSOFF[None, :]).astype(np.float32)
    att = (1.0 / (1.0 + 0.2 * rowdist)).astype(np.float32)
    haze = (1.0 - np.exp(-0.075 * rowdist)).astype(np.float32)
    F_ATT = (att[:, None, None] * AMB_FLOOR[None, None, :]).astype(np.float32)
    C_ATT = (att[:, None, None] * AMB_CEIL[None, None, :]).astype(np.float32)
    F_KEEP = (1 - haze)[:, None, None]
    F_FOGADD = (haze[:, None, None] * FOG[None, None, :]).astype(np.float32)
    C_KEEP, C_FOGADD = F_KEEP, F_FOGADD


def cast_rays(angles):
    n = angles.shape[0]
    ca, sa = np.cos(angles), np.sin(angles)
    ca = np.where(np.abs(ca) < 1e-9, 1e-9, ca)
    sa = np.where(np.abs(sa) < 1e-9, 1e-9, sa)
    ddx, ddy = np.abs(1.0 / ca), np.abs(1.0 / sa)
    stepx, stepy = np.where(ca < 0, -1, 1), np.where(sa < 0, -1, 1)
    mx = np.full(n, int(math.floor(px)), np.int32)
    my = np.full(n, int(math.floor(py)), np.int32)
    sdx = np.where(ca < 0, (px - mx) * ddx, (mx + 1 - px) * ddx)
    sdy = np.where(sa < 0, (py - my) * ddy, (my + 1 - py) * ddy)
    hit = np.zeros(n, bool)
    dist = np.full(n, MAX_DIST)
    side = np.zeros(n, np.int8)
    wt = np.ones(n, np.int8)
    for _ in range(48):
        act = ~hit
        if not act.any():
            break
        sx = sdx < sdy
        dcur = np.where(sx, sdx, sdy)
        advx, advy = act & sx, act & ~sx
        sdx = np.where(advx, sdx + ddx, sdx)
        mx = np.where(advx, mx + stepx, mx)
        sdy = np.where(advy, sdy + ddy, sdy)
        my = np.where(advy, my + stepy, my)
        side = np.where(act, np.where(sx, 0, 1), side)
        dist = np.where(act, dcur, dist)
        inb = (mx >= 0) & (mx < MW) & (my >= 0) & (my < MH)
        cell = np.where(inb, MAPARR[np.clip(my, 0, MH - 1), np.clip(mx, 0, MW - 1)], 1)
        newhit = act & (cell != 0)
        wt = np.where(newhit, cell, wt)
        hit |= newhit
    dist = np.minimum(dist, MAX_DIST)
    hx, hy = px + ca * dist, py + sa * dist
    u = np.where(side == 0, hy % 1.0, hx % 1.0)
    u = np.where(((side == 0) & (ca > 0)) | ((side == 1) & (sa < 0)), 1 - u, u)
    return (dist.astype(np.float32), hx.astype(np.float32), hy.astype(np.float32),
            wt.astype(np.int32), side, u.astype(np.float32))


def gather_lights():
    L = []
    for d in DECOR:
        if d["kind"] != "torch":
            continue
        dd = (d["x"] - px) ** 2 + (d["y"] - py) ** 2
        if dd < 110:
            I = 1.3 + 0.3 * math.sin(t_game * 13 + d["ph"]) + 0.15 * math.sin(t_game * 29 + d["ph"])
            L.append((dd, d["x"], d["y"], np.array([1.0, 0.52, 0.2], np.float32), I, 28.0))
    for f in fireballs:
        dd = (f["x"] - px) ** 2 + (f["y"] - py) ** 2
        L.append((dd - 100, f["x"], f["y"], LCOL[f.get("col", "orange")], 1.9, 10.0))
    if muzzle > 0:
        L.append((-1e6, px + math.cos(pa) * 0.6, py + math.sin(pa) * 0.6,
                  np.array([1.0, 0.82, 0.5], np.float32), 2.8, 42.0))
    L.sort(key=lambda t: t[0])
    return L[:2]   # fewer lights = faster (was 5)


def render_world():
    global _frame_ref, HZ
    HZ = HH + int(max(-1.0, min(1.0, pitch)) * MAXOFF)     # horizon row (moves when looking up/down)
    nf, nc = VH - HZ, HZ                                   # floor rows, ceiling rows
    nrows = max(nf, nc)
    angs = (pa + OFFS).astype(np.float64)
    dist, hx, hy, wt, side, u = cast_rays(angs)
    cd = np.maximum(0.05, dist * COSOFF)
    zbuf[:] = cd

    # ---- floor and ceiling (perspective-correct texture mapping)
    cosA = np.cos(angs).astype(np.float32)
    sinA = np.sin(angs).astype(np.float32)
    FX = np.float32(px) + DISTM[:nrows] * cosA[None, :]
    FY = np.float32(py) + DISTM[:nrows] * sinA[None, :]
    ix = (FX * FTS).astype(np.int32) & (FTS - 1)
    iy = (FY * FTS).astype(np.int32) & (FTS - 1)
    floor_s = FTEX[iy[:nf], ix[:nf]].astype(np.float32)
    ceil_s = CTEX[iy[:nc], ix[:nc]].astype(np.float32)

    LF = np.zeros((nrows, VW, 3), np.float32)
    if frame_lights:
        h2, w2 = (nrows + 1) // 2, (VW + 1) // 2
        FXs, FYs = FX[::2, ::2], FY[::2, ::2]
        acc = np.zeros((h2, w2, 3), np.float32)
        for _, lx, ly, col, I, R2 in frame_lights:
            f = np.clip(1 - ((FXs - lx) ** 2 + (FYs - ly) ** 2) / R2, 0, 1)
            f *= f
            acc += f[..., None] * (col * I)
        LF = np.repeat(np.repeat(acc, 2, axis=0), 2, axis=1)[:nrows, :VW]

    frame = np.empty((VH, VW, 3), np.float32)
    m = (LF[:nf] + F_ATT[:nf]) * F_KEEP[:nf]
    floor_s *= m
    floor_s += F_FOGADD[:nf]
    frame[HZ:] = floor_s
    m = (LF[:nc] * 0.55 + C_ATT[:nc]) * C_KEEP[:nc]
    ceil_s *= m
    ceil_s += C_FOGADD[:nc]
    frame[:HZ] = ceil_s[::-1]

    # ---- walls (high-res textures with distance-selected mip level)
    lineh = (VH / cd).astype(np.float32)
    top = (HZ - lineh / 2).astype(np.float32)
    y = np.arange(VH, dtype=np.float32)[:, None]
    v = (y - top[None, :]) / lineh[None, :]
    mask = (v >= 0) & (v < 1)
    wall_rgb = np.empty((VH, VW, 3), np.float32)
    mip_of = np.where(cd < 2.0, 0, np.where(cd < 4.5, 1, np.where(cd < 10.0, 2, 3)))
    for mi in range(4):
        cols = np.nonzero(mip_of == mi)[0]
        if cols.size == 0:
            continue
        ts = MIP_SIZES[mi]
        ty = np.clip((v[:, cols] * ts).astype(np.int32), 0, ts - 1)
        tx = np.minimum((u[cols] * ts).astype(np.int32), ts - 1)
        wall_rgb[:, cols, :] = WALL_MIPS[mi][(wt[cols] - 1)[None, :], ty, tx[None, :]]

    att = 1.0 / (1.0 + 0.2 * cd)
    sidef = np.where(side == 1, 0.74, 1.0).astype(np.float32)
    lum = AMB_WALL[None, :] * (att * sidef)[:, None]
    for _, lx, ly, col, I, R2 in frame_lights:
        f = np.clip(1 - ((hx - lx) ** 2 + (hy - ly) ** 2) / R2, 0, 1)
        f *= f
        lum += (f * I * 1.15 * sidef)[:, None] * col[None, :]
    haze = 1 - np.exp(-0.075 * cd)
    keep = (lum * (1 - haze)[:, None]).astype(np.float32)
    fogadd = (haze[:, None] * FOG[None, :]).astype(np.float32)
    ao = 1.0 - 0.5 * np.abs(2 * np.clip(v, 0, 1) - 1) ** 6
    wall_rgb *= ao[..., None]
    wall_rgb *= keep[None, :, :]
    wall_rgb += fogadd[None, :, :]
    frame = np.where(mask[..., None], wall_rgb, frame)

    np.clip(frame, 0, 255, out=frame)
    u8 = np.ascontiguousarray(frame.astype(np.uint8))
    _frame_ref = u8
    view.blit(pygame.image.frombuffer(u8, (VW, VH), "RGB"), (0, 0))


# ---------------------------------------------------------------- sprites
def sprite_geom(x, y, hu):
    dx, dy = x - px, y - py
    dist = math.hypot(dx, dy)
    diff = angle_diff(math.atan2(dy, dx), pa)
    cd = dist * math.cos(diff)
    if abs(diff) > FOV * 0.75 or cd < 0.15:
        return None
    sx = int(VW * (0.5 + diff / FOV))
    hw = min(900.0 * SCALE, VH / cd)
    bottom = HZ + int(hw / 2)
    return sx, bottom, int(hw * hu), cd, hw


def sprite_tint(x, y, cd):
    att = 1.0 / (1.0 + 0.2 * cd)
    c = AMB_WALL * att
    for _, lx, ly, col, I, R2 in frame_lights:
        f = max(0.0, 1 - ((x - lx) ** 2 + (y - ly) ** 2) / R2)
        c = c + col * (I * f * f)
    haze = 1 - math.exp(-0.075 * cd)
    mult = tuple(clamp(255 * float(v) * (1 - haze) * 1.15) for v in c)
    add = tuple(clamp(float(v) * haze) for v in FOG)
    return mult, add


_mips = {}


def sprite_for_height(img, h):
    """Picks a pre-shrunk (smooth) copy of the sprite close to the target height, so the fast
    nearest-neighbour resize that follows never has to throw away more than half of the pixels."""
    lst = _mips.get(id(img))
    if lst is None:
        lst = [img]
        cur = img
        while cur.get_height() > 48:
            cur = pygame.transform.smoothscale(cur, (max(1, cur.get_width() // 2), cur.get_height() // 2))
            lst.append(cur)
        _mips[id(img)] = lst
    best = lst[0]
    for m in lst:
        if m.get_height() >= h:
            best = m
        else:
            break
    return best


def blit_sprite(img, sx, bottom, h, cd, tint=None, add=None, wmul=1.0):
    h = int(h)
    if h < 2 or h > VH * 3:
        return
    w = max(1, int(h * img.get_width() / img.get_height() * wmul))
    x0 = sx - w // 2
    if x0 + w <= 0 or x0 >= VW:
        return
    scaled = pygame.transform.scale(sprite_for_height(img, h), (w, h))
    if tint:
        scaled.fill(tint + (255,), special_flags=pygame.BLEND_RGBA_MULT)
    if add:
        scaled.fill(add, special_flags=pygame.BLEND_RGB_ADD)
    top = bottom - h
    xa, xb = max(0, x0), min(VW, x0 + w)
    vis = zbuf[xa:xb] > cd - 0.12
    if vis.all():
        view.blit(scaled, (x0, top))
        return
    if not vis.any():
        return
    edges = np.diff(np.concatenate(([0], vis.astype(np.int8), [0])))
    for s, e in zip(np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]):
        view.blit(scaled, (xa + int(s), top), (xa + int(s) - x0, 0, int(e - s), h))


def center_visible(sx, cd):
    return 0 <= sx < VW and zbuf[sx] > cd - 0.12


def blit_add(img, cx, cy, w, h):
    w, h = int(w), int(h)
    if w < 2 or h < 2 or w > VW * 3:
        return
    view.blit(pygame.transform.scale(img, (w, h)), (int(cx - w / 2), int(cy - h / 2)),
              special_flags=pygame.BLEND_ADD)   # fast scale (was smoothscale)


def spawn_blood(e, n):
    g = sprite_geom(e["x"], e["y"], ETYPE[e["kind"]]["hu"])
    if not g:
        return
    sx, bottom, sh, cd, hw = g
    for _ in range(n):
        particles.append({
            "x": sx + random.uniform(-sh * .12, sh * .12), "y": bottom - sh * random.uniform(.35, .7),
            "vx": random.uniform(-110, 110) * SCALE * 2, "vy": random.uniform(-170, 20) * SCALE * 2,
            "life": random.uniform(.4, .9), "size": random.choice([2, 2, 3]),
            "c": random.choice([(170, 10, 10), (120, 6, 6), (210, 30, 20), (90, 4, 4)])})


def draw_enemy(e):
    T = ETYPE[e["kind"]]
    hu = T["hu"]
    if e["state"] == "dead":
        g = sprite_geom(e["x"], e["y"], 0.2)
        if g:
            sx, bottom, sh, cd, hw = g
            t, a = sprite_tint(e["x"], e["y"], cd)
            blit_sprite(SPR[(e["kind"], "corpse")], sx, bottom + int(hw * .01), hw * T["corpse"], cd, t, a)
        return
    g = sprite_geom(e["x"], e["y"], hu)
    if not g:
        return
    sx, bottom, sh, cd, hw = g
    t, a = sprite_tint(e["x"], e["y"], cd)
    if e["state"] == "dying":
        p = min(1.0, e["die_t"] / 0.7)
        blit_sprite(SPR["pool"], sx, bottom + int(hw * .01), hw * (0.2 + 0.2 * (e["kind"] in BOSSES)) * (0.3 + p), cd, t, a)
        blit_sprite(SPR[(e["kind"], "a")], sx, bottom, max(2, sh * (1 - 0.85 * p)), cd, t, a, 1 + 0.5 * p)
        for _ in range(5):
            pygame.draw.rect(view, (190, 14, 14), (sx + random.randint(-int(sh * .25), int(sh * .25)),
                                                   bottom - random.randint(0, max(1, sh)), 3, 3))
        return
    if e["attack"] > 0:
        pose = "attack"
    elif e["awake"]:
        pose = "a" if int(t_game * 4 + e["ph"]) % 2 == 0 else "b"
    else:
        pose = "a"
    key = (e["kind"], pose, "hurt") if e["flash"] > 0 else (e["kind"], pose)
    blit_sprite(SPR[key], sx, bottom, sh, cd, t, a)
    if e.get("burn", 0) > 0 and center_visible(sx, cd):
        fl = 0.8 + 0.3 * math.sin(t_game * 18 + e["ph"])
        blit_add(FIRE_GLOW, sx, bottom - sh * 0.5, sh * 0.9 * fl, sh * 1.2 * fl)
        blit_add(FIRE_CORE, sx, bottom - sh * 0.3, sh * 0.4 * fl, sh * 0.6 * fl)
    if e["attack"] > 0 and T["fire"] and center_visible(sx, cd):
        blit_add(FB[T["fcol"]][0], sx, bottom - sh * 0.88, sh * 0.5, sh * 0.5)


def draw_pickup(p):
    g = sprite_geom(p["x"], p["y"], 0.22)
    if g:
        sx, bottom, sh, cd, hw = g
        t, a = sprite_tint(p["x"], p["y"], cd)
        if p["kind"] in PK_WEAPON:
            hov = math.sin(t_game * 3 + p["x"]) * hw * 0.02
            if center_visible(sx, cd):
                blit_add(WGLOW[p["kind"]], sx, bottom - sh * 0.5 + hov, sh * 2.4, sh * 1.5)
            blit_sprite(SPR["pk_" + p["kind"]], sx, bottom + int(hw * .01 - hw * .03 + hov), sh * 1.15, cd, t, a)
        else:
            blit_sprite(SPR[p["kind"]], sx, bottom + int(hw * .01), sh, cd, t, a)


def draw_rune(it):
    if it["taken"]:
        return
    g = sprite_geom(it["x"], it["y"], 0.5)
    if not g:
        return
    sx, bottom, sh, cd, hw = g
    t, a = sprite_tint(it["x"], it["y"], cd)
    on = it["on"] or PUZ["type"] == "runes"
    if on and center_visible(sx, cd):
        pulse = 1.0 + 0.12 * math.sin(t_game * 4 + it["x"])
        blit_add(RUNE_GLOW[it["col"]], sx, bottom - sh * 0.55, sh * 1.7 * pulse, sh * 1.5 * pulse)
    blit_sprite(rune_img(it["col"], on), sx, bottom + int(hw * .01), sh, cd, t, a)


def draw_decor(d):
    kind = d["kind"]
    if kind == "pool":
        g = sprite_geom(d["x"], d["y"], 0.1)
        if g:
            sx, bottom, sh, cd, hw = g
            t, a = sprite_tint(d["x"], d["y"], cd)
            blit_sprite(SPR["pool"], sx, bottom + int(hw * .01), hw * 0.2, cd, t, a)
        return
    g = sprite_geom(d["x"], d["y"], 0.85 if kind == "torch" else 0.78)
    if not g:
        return
    sx, bottom, sh, cd, hw = g
    t, a = sprite_tint(d["x"], d["y"], cd)
    if kind == "torch":
        blit_sprite(SPR["pole"], sx, bottom, sh, cd, t, a)
        if center_visible(sx, cd):
            fy = bottom - sh + sh * 0.07
            fl = FLAMES[int(t_game * 14 + d["ph"] * 3) % len(FLAMES)]
            blit_add(GLOW_ORANGE, sx, fy - sh * 0.08, sh * 1.1, sh * 1.1)
            blit_add(fl, sx, fy - sh * 0.1, sh * 0.34, sh * 0.34 * 105 / 60)
    else:
        blit_sprite(SPR["pike"], sx, bottom, sh, cd, t, a)


def draw_fireball(f):
    g = sprite_geom(f["x"], f["y"], 0.5)
    if not g:
        return
    sx, bottom, sh, cd, hw = g
    if not center_visible(sx, cd):
        return
    glow, core = FB[f.get("col", "orange")]
    cy = HZ + hw * .08
    fl = 1.0 + 0.2 * math.sin(t_game * 40)
    r = hw * .1 * fl
    blit_add(glow, sx, cy, r * 6, r * 6)
    blit_add(core, sx, cy, r * 2.4, r * 2.4)


def draw_sprites():
    items = []
    for e in enemies:
        items.append((math.hypot(e["x"] - px, e["y"] - py), draw_enemy, e))
    for p in pickups:
        if not p["taken"]:
            items.append((math.hypot(p["x"] - px, p["y"] - py), draw_pickup, p))
    for d in DECOR:
        items.append((math.hypot(d["x"] - px, d["y"] - py), draw_decor, d))
    for f in fireballs:
        items.append((math.hypot(f["x"] - px, f["y"] - py), draw_fireball, f))
    if PUZ:
        for it in PUZ["items"]:
            items.append((math.hypot(it["x"] - px, it["y"] - py), draw_rune, it))
    items.sort(key=lambda i: i[0], reverse=True)
    for _, fn, obj in items:
        fn(obj)


def render_view():
    global frame_lights
    frame_lights = gather_lights()
    render_world()
    draw_sprites()
    for p in particles:
        sz = max(1, int(p["size"] * SCALE * 1.5))
        pygame.draw.rect(view, p["c"], (int(p["x"]), int(p["y"]), sz, sz))
    if hurt_flash > 0:
        view.fill((int(120 * hurt_flash), 0, 0), special_flags=pygame.BLEND_ADD)
    if muzzle > 0.04:
        view.fill((46, 30, 12), special_flags=pygame.BLEND_ADD)
    if game_state in ("menu", "settings", "story", "layout"):
        view.fill((80, 70, 70), special_flags=pygame.BLEND_MULT)
    elif game_state == "lose":
        view.fill((150, 60, 60), special_flags=pygame.BLEND_MULT)
    elif game_state in ("win", "levelclear"):
        view.fill((120, 120, 120), special_flags=pygame.BLEND_MULT)


# ---------------------------------------------------------------- gameplay
def cycle_weapon():
    global cur_weapon, fire_cd, mini_spin
    for step in range(1, len(WEAPON_DEFS) + 1):
        i = (cur_weapon + step) % len(WEAPON_DEFS)
        if owned[i]:
            if i != cur_weapon:
                cur_weapon = i
                fire_cd = 0.25
                mini_spin = 0.0
            return


def hit_enemy_along(angle, max_range):
    """Nearest living enemy that a bullet fired at this angle would hit, or None."""
    target, best = None, 999
    for e in enemies:
        if e["state"] != "alive":
            continue
        dx, dy = e["x"] - px, e["y"] - py
        dist = math.hypot(dx, dy)
        a = math.atan2(dy, dx)
        diff = angle_diff(a, angle)
        if abs(diff) > 0.6:
            continue
        radius = ETYPE[e["kind"]]["rad"]
        if abs(math.sin(diff)) * dist < radius and dist < max_range and dist < ray(a) + 0.05 and dist < best:
            target, best = e, dist
    return target


def hurt_enemy(e, n=1):
    global score
    e["hp"] -= n
    e["awake"] = True
    e["flash"] = 0.12
    spawn_blood(e, 6 + 4 * min(n, 4))
    if e["hp"] <= 0 and e["state"] == "alive":
        e["state"] = "dying"
        e["die_t"] = 0.0
        score += ETYPE[e["kind"]]["pts"]
        spawn_blood(e, 40)
        play(DEATH_SOUNDS.get(e["kind"]) or death_sound)
        if e["kind"] in BOSSES:            # the boss falls: his minions die with him
            for o in enemies:
                if o is not e and o["state"] == "alive":
                    o["state"] = "dying"
                    o["die_t"] = 0.0
            set_msg(BOSS_NAME[e["kind"]] + " IS DEAD!", 3.0)


def shoot():
    global ammo, muzzle, mini_toggle, gold_hand, flame_toggle, flame_t
    w = WEAPON_DEFS[cur_weapon]
    if ammo < w["need"]:
        return
    if cur_weapon == 2:            # minigun: 1 ammo per 2 bullets
        mini_toggle ^= 1
        if mini_toggle:
            ammo -= 1
    elif cur_weapon == 4:          # flamer: 1 ammo per 4 bursts
        flame_toggle = (flame_toggle + 1) % 4
        if flame_toggle == 0:
            ammo -= 1
    else:
        ammo -= w["need"]
    muzzle = w["muz"]
    play(w["snd"])
    for e in enemies:  # gunfire wakes everything nearby
        if e["state"] == "alive" and math.hypot(e["x"] - px, e["y"] - py) < w["noise"]:
            e["awake"] = True
    if cur_weapon == 1:            # shotgun: 7 pellets, deadly up close
        hits = {}
        for _ in range(7):
            t = hit_enemy_along(pa + random.uniform(-0.16, 0.16), 8.0)
            if t:
                hits.setdefault(id(t), [t, 0])[1] += 1
        for t, n in hits.values():
            hurt_enemy(t, n)
    elif cur_weapon == 2:          # minigun: fast, inaccurate
        t = hit_enemy_along(pa + random.uniform(-0.07, 0.07), 14.0)
        if t:
            hurt_enemy(t, 1)
    elif cur_weapon == 3:          # golden pair: fast, accurate, alternating hands
        gold_hand ^= 1
        t = hit_enemy_along(pa + random.uniform(-0.02, 0.02), 14.0)
        if t:
            hurt_enemy(t, 1)
    elif cur_weapon == 4:          # flamer: short cone that sets demons on fire
        flame_t = 0.14
        for e in enemies:
            if e["state"] != "alive":
                continue
            dx, dy = e["x"] - px, e["y"] - py
            dist = math.hypot(dx, dy)
            if dist > 6.5:
                continue
            a = math.atan2(dy, dx)
            diff = angle_diff(a, pa)
            if abs(diff) < 0.7 and abs(math.sin(diff)) * dist < ETYPE[e["kind"]]["rad"] + 0.4 \
                    and dist < ray(a) + 0.05:
                e["burn"] = 3.5
                e["awake"] = True
                e["fl"] = e.get("fl", 0) + 1
                if e["fl"] >= 3:
                    e["fl"] = 0
                    hurt_enemy(e, 1)
    else:                          # blaster: precise single shot
        t = hit_enemy_along(pa, 12.0)
        if t:
            hurt_enemy(t, 1)


def try_move_enemy(e, ex, ey):
    r = e.get("r", ENEMY_R)
    moved = False
    if not blocked(e["x"] + ex, e["y"], r):
        e["x"] += ex
        moved = True
    if not blocked(e["x"], e["y"] + ey, r):
        e["y"] += ey
        moved = True
    if not moved:
        sx, sy = -ey, ex
        for sgn in (1, -1):
            if not blocked(e["x"] + sx * sgn, e["y"] + sy * sgn, r):
                e["x"] += sx * sgn
                e["y"] += sy * sgn
                break


def free_spots(n, min_player=4.0):
    pool = [c for c in REACH if math.hypot(c[0] + .5 - px, c[1] + .5 - py) >= min_player]
    if len(pool) < n:
        pool = list(REACH)
    random.shuffle(pool)
    return [(c[0] + .5, c[1] + .5) for c in pool[:n]]


def spawn_minions(kind, n):
    build_sprites(kind)
    for x, y in free_spots(n, 5.0):
        e = new_enemy(x, y, kind)
        e["awake"] = True
        enemies.append(e)


def spawn_drop(kind, n):
    for x, y in free_spots(n, 2.5):
        pickups.append({"x": x, "y": y, "kind": kind, "taken": False})


def boss_logic(e, dt):
    """Boss phases: calls minions at health thresholds and drops supplies so the fight stays fair."""
    frac = e["hp"] / e["mhp"]
    ph = e.get("phase", 1)
    phases = BOSS_PHASES[e["kind"]]
    if ph - 1 < len(phases) and frac <= phases[ph - 1][0]:
        _thr, mins, hd, ad, msg = phases[ph - 1]
        e["phase"] = ph + 1
        for k, n in mins:
            spawn_minions(k, n)
        if hd:
            spawn_drop("health", hd)
        if ad:
            spawn_drop("ammo", ad)
        set_msg(msg, 3.0)
    gap = 9.0 if e["kind"] == "boss2" else 12.0
    e["drop_t"] = e.get("drop_t", 8.0) - dt
    if e["drop_t"] <= 0:
        e["drop_t"] = gap
        if sum(1 for p in pickups if not p["taken"] and p["kind"] == "ammo") < (3 if e["kind"] == "boss2" else 2):
            spawn_drop("ammo", 1)


def solve_puzzle():
    global score
    PUZ["solved"] = True
    score += 500
    spawn_drop("health", 2)
    spawn_drop("ammo", 2)
    play(chime_sound)
    set_msg("PUZZLE SOLVED! SUPPLIES APPEARED - CHECK THE MAP", 4.5)


def update_puzzle(dt):
    P = PUZ
    if not P or P["solved"]:
        return
    typ, its = P["type"], P["items"]
    if typ == "timed" and P["timer"] > 0:
        P["timer"] -= dt
        if P["timer"] <= 0:
            P["timer"] = 0.0
            for it in its:
                it["on"] = False
            set_msg("TOO SLOW - THE SWITCHES RESET", 3.0)
    for i, it in enumerate(its):
        near = math.hypot(it["x"] - px, it["y"] - py) < 0.65
        enter = near and not it["near"]
        it["near"] = near
        if not enter or it["taken"]:
            continue
        if typ == "runes":
            it["taken"] = True
            play(pickup_sound)
            n = sum(o["taken"] for o in its)
            if n == len(its):
                solve_puzzle()
            else:
                set_msg(f"RUNE {n}/{len(its)}", 2.0)
        elif typ == "order":
            if it["on"]:
                continue
            if i == P["order"][P["seq"]]:
                it["on"] = True
                P["seq"] += 1
                play(pickup_sound)
                if P["seq"] == len(its):
                    solve_puzzle()
                else:
                    set_msg(f"{RUNE_NAME[it['col']]} PEDESTAL LIT", 1.8)
            else:
                for o in its:
                    o["on"] = False
                P["seq"] = 0
                play(hurt_sound)
                set_msg("WRONG ORDER - THE PEDESTALS WENT DARK", 3.0)
        else:
            if not it["on"]:
                it["on"] = True
                play(pickup_sound)
                if P["timer"] <= 0:
                    P["timer"] = P["limit"]
                if all(o["on"] for o in its):
                    solve_puzzle()
                else:
                    set_msg(f"SWITCH {sum(o['on'] for o in its)}/{len(its)} - HURRY!", 1.8)


def update_enemies(dt):
    global health, hurt_flash
    for e in list(enemies):
        if e["state"] == "dying":
            e["die_t"] += dt
            if e["die_t"] > 0.7:
                e["state"] = "dead"
            continue
        if e["state"] != "alive":
            continue
        T = ETYPE[e["kind"]]
        if e.get("burn", 0) > 0:                  # burning: 1 damage every 0.6 s
            e["burn"] -= dt
            e["bt"] = e.get("bt", 0.0) + dt
            if e["bt"] >= 0.6:
                e["bt"] = 0.0
                hurt_enemy(e, 1)
                if e["state"] != "alive":
                    continue
        e["flash"] = max(0.0, e["flash"] - dt)
        e["attack"] = max(0.0, e["attack"] - dt)
        e["cool"] += dt
        dx, dy = px - e["x"], py - e["y"]
        dist = max(0.001, math.hypot(dx, dy))
        if not e["awake"]:
            if dist < 9 and has_los(e, dist):
                e["awake"] = True
            continue
        e["fcool"] -= dt
        ph = e.get("phase", 1)
        speed = T["speed"] * (1 + T["phspd"] * (ph - 1))
        if dist > max(T["reach"], T["keep"]):
            step = speed * dt
            try_move_enemy(e, dx / dist * step, dy / dist * step)
        elif dist <= T["reach"] and e["cool"] > T["mcd"]:
            health = max(0, health - T["mdmg"])
            e["cool"] = 0.0
            e["attack"] = 0.3
            hurt_flash = 1.0
            play(hurt_sound)
        if T["fire"] and T["fmin"] < dist < T["fmax"] and e["fcool"] <= 0 and has_los(e, dist):
            base = math.atan2(dy, dx)
            spread = T["spread"]
            if ph >= 3:
                spread = (-0.6, -0.4, -0.2, 0.0, 0.2, 0.4, 0.6) if (e["kind"] == "boss2" and ph >= 4) \
                    else (-0.4, -0.2, 0.0, 0.2, 0.4)
            for off in spread:
                a = base + off
                fireballs.append({"x": e["x"], "y": e["y"], "vx": math.cos(a) * T["fspd"],
                                  "vy": math.sin(a) * T["fspd"], "dmg": T["fdmg"], "life": 6.0,
                                  "col": T["fcol"]})
            e["fcool"] = random.uniform(*T["fcd"]) * (0.75 if ph >= 3 else 1.0)
            e["attack"] = 0.35
            play(fireball_sound)
        if e["kind"] in BOSSES:
            boss_logic(e, dt)


def update_fireballs(dt):
    global health, hurt_flash, fireballs
    keep = []
    for f in fireballs:
        f["x"] += f["vx"] * dt
        f["y"] += f["vy"] * dt
        f["life"] -= dt
        if f["life"] <= 0 or wall(f["x"], f["y"]):
            continue
        if math.hypot(f["x"] - px, f["y"] - py) < 0.35:
            health = max(0, health - f["dmg"])
            hurt_flash = 1.0
            play(hurt_sound)
            continue
        keep.append(f)
    fireballs = keep


def update_particles(dt):
    for p in particles:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["vy"] += 380 * SCALE * 2 * dt
        p["life"] -= dt
    particles[:] = [p for p in particles if p["life"] > 0]


# ---------------------------------------------------------------- UI (drawn at full window resolution)
btn_fire = pygame.Rect(W - 82, H - 122, 66, 66)      # small fire button, bottom right
btn_map = pygame.Rect(W - 76, 10, 62, 30)
btn_gun = pygame.Rect(W - 82, H - 158, 66, 30)     # tap to switch weapon
btn_pause = pygame.Rect(W - 136, 10, 54, 30)
btn_restart = pygame.Rect(W // 2 - 65, H // 2 + 55, 130, 48)
_button_cache = {}


def draw_button(rect, label, active=False, color=(52, 36, 34), pf=0):
    key = (rect.width, rect.height, label, active, color, pf)
    surf = _button_cache.get(key)
    if surf is None:
        k = U * 2
        big_s = pygame.Surface((int(rect.width * k), int(rect.height * k)), pygame.SRCALPHA)
        d = Draw(big_s, k)
        base = (150, 70, 52) if active else color
        d.rect((*base, 190), (0, 0, rect.width, rect.height), 0, 16)
        d.rect((*lerpc(base, (255, 255, 255), .18), 120), (2, 2, rect.width - 4, rect.height * .45), 0, 14)
        d.rect((230, 190, 160, 235), (0.5, 0.5, rect.width - 1, rect.height - 1), 1.6, 16)
        surf = pygame.transform.smoothscale(big_s, (int(rect.width * U), int(rect.height * U)))
        if pf and FA_OK:
            t = (FA_BIG if pf == 2 else FA_FONT).render(fa(label), True, (255, 246, 232))
        else:
            t = font.render(label, True, (255, 246, 232))
        surf.blit(t, t.get_rect(center=(surf.get_width() // 2, surf.get_height() // 2)))
        _button_cache[key] = surf
    window.blit(surf, (int(rect.x * U), int(rect.y * U)))


def point_in(rect, pos):
    return rect.collidepoint(int(pos[0]), int(pos[1]))


# ---- touch controls: left = analog stick (floating), right = drag to look, small FIRE button
STICK_R = 34.0                      # stick radius (logical units)
STICK_HOME = (66.0, 192.0)          # where the stick is drawn when not touched
STICK_DEAD = 0.18
LEFT_ZONE_X = W * 0.42              # touches left of this start the stick
LOOK_SENS = 0.016                   # radians turned per logical unit of horizontal drag
LOOK_SENS_Y = 0.02                  # look up/down per logical unit of vertical drag
_stick_base = None
_stick_knob = None


def _make_stick_surfaces():
    global _stick_base, _stick_knob
    k = U * 2
    n = int(2 * (STICK_R + 4) * k)
    s = pygame.Surface((n, n), pygame.SRCALPHA)
    pygame.draw.circle(s, (40, 28, 26, 110), (n // 2, n // 2), int(STICK_R * k))
    pygame.draw.circle(s, (230, 190, 160, 190), (n // 2, n // 2), int(STICK_R * k), max(2, int(1.6 * k)))
    _stick_base = pygame.transform.smoothscale(s, (int(n / 2), int(n / 2)))
    r = 15
    n2 = int(2 * (r + 2) * k)
    s2 = pygame.Surface((n2, n2), pygame.SRCALPHA)
    pygame.draw.circle(s2, (150, 70, 52, 215), (n2 // 2, n2 // 2), int(r * k))
    pygame.draw.circle(s2, (255, 214, 180, 235), (n2 // 2, n2 // 2), int(r * k), max(2, int(1.4 * k)))
    _stick_knob = pygame.transform.smoothscale(s2, (int(n2 / 2), int(n2 / 2)))


def stick_vector():
    """Analog stick as (x, y) in -1..1 (y negative = pushed up = forward)."""
    for f in fingers.values():
        if f["role"] == "stick":
            dx, dy = f["pos"][0] - f["c"][0], f["pos"][1] - f["c"][1]
            m = math.hypot(dx, dy)
            if m < 1e-6:
                return 0.0, 0.0
            m = min(m, STICK_R)
            mag = m / STICK_R
            if mag < STICK_DEAD:
                return 0.0, 0.0
            mag = (mag - STICK_DEAD) / (1 - STICK_DEAD)
            n = math.hypot(dx, dy)
            return dx / n * mag, dy / n * mag
    return 0.0, 0.0


def is_firing():
    return any(f["role"] == "fire" for f in fingers.values())


def draw_stick():
    if _stick_base is None:
        _make_stick_surfaces()
    c, pos = STICK_HOME, STICK_HOME
    for f in fingers.values():
        if f["role"] == "stick":
            c, pos = f["c"], f["pos"]
    sx, sy = stick_vector()
    kx, ky = c[0] + sx * STICK_R, c[1] + sy * STICK_R
    window.blit(_stick_base, (int(c[0] * U - _stick_base.get_width() / 2), int(c[1] * U - _stick_base.get_height() / 2)))
    window.blit(_stick_knob, (int(kx * U - _stick_knob.get_width() / 2), int(ky * U - _stick_knob.get_height() / 2)))


def finger_down(fid, pos):
    was_play = game_state == "play"
    on_press(pos)
    if not was_play:
        role = "ui"
    elif point_in(btn_map, pos) or point_in(btn_gun, pos) or point_in(btn_pause, pos):
        role = "ui"
    elif point_in(btn_fire, pos):
        role = "fire"
    elif SET["fixed"] and math.hypot(pos[0] - STICK_HOME[0], pos[1] - STICK_HOME[1]) < STICK_R * 1.8:
        role = "stick"
    elif not SET["fixed"] and pos[0] < LEFT_ZONE_X:
        role = "stick"
    else:
        role = "look"
    f = {"role": role, "pos": pos}
    if game_state == "settings":
        for key, rm, rb, rp in page_sliders():
            if point_in(pygame.Rect(rb.x - 4, rb.y - 8, rb.w + 8, rb.h + 16), pos):
                f["slider"] = (key, rb)
    if game_state == "layout" and not point_in(R_LDONE, pos) and not point_in(R_LRESET, pos):
        for name in ("pause", "gun", "map", "fire", "stick"):
            r = layout_rect(name)
            if r.inflate(8, 8).collidepoint(int(pos[0]), int(pos[1])):
                f["drag"] = name
                f["off"] = (pos[0] - (STICK_HOME[0] if name == "stick" else r.x),
                            pos[1] - (STICK_HOME[1] if name == "stick" else r.y))
                break
    if role == "stick":
        f["c"] = STICK_HOME if SET["fixed"] else (min(max(pos[0], STICK_R + 4), LEFT_ZONE_X),
                                                  min(max(pos[1], STICK_R + 10), H - 44 - STICK_R))
    fingers[fid] = f


def finger_move(fid, pos):
    global pa, pitch
    f = fingers.get(fid)
    if f is None:
        return
    old = f["pos"]
    f["pos"] = pos
    if f.get("slider") and game_state == "settings":
        slider_set(f["slider"][0], pos, f["slider"][1])
    if f.get("drag") and game_state == "layout":
        place_item(f["drag"], pos[0] - f["off"][0], pos[1] - f["off"][1])
    if f["role"] in ("look", "fire") and game_state == "play":
        sm = sens_mul()
        pa += (pos[0] - old[0]) * LOOK_SENS * sm     # drag right = turn right
        pitch = max(-1.0, min(1.0, pitch + (old[1] - pos[1]) * LOOK_SENS_Y * sm))   # drag up = look up


def finger_up(fid):
    f = fingers.pop(fid, None)
    if f and f.get("drag"):
        save_layout()
    if f and f.get("slider"):
        write_store()
        play(click_sound)


def draw_minimap():
    s = max(4, min(8, 150 // MW))
    ox, oy = 10, 10
    panel = pygame.Surface((int((MW * s + 8) * U), int((MH * s + 8) * U)), pygame.SRCALPHA)
    panel.fill((0, 0, 0, 150))
    window.blit(panel, (int((ox - 4) * U), int((oy - 4) * U)))
    colors = {"1": (120, 108, 94), "2": (160, 44, 36), "3": (84, 100, 116)}
    for j, row in enumerate(MAP):
        for i, c in enumerate(row):
            if c != "0":
                ui.rect(colors[c], (ox + i * s, oy + j * s, s, s))
    blink = int(t_game * 3) % 2 == 0
    legend = []
    for p in pickups:
        if p["taken"]:
            continue
        if p["kind"] in PK_WEAPON:
            col = PK_COL[p["kind"]]
            r = (ox + p["x"] * s - 4, oy + p["y"] * s - 4, 8, 8)
            ui.rect(col, r)
            ui.rect((255, 255, 255) if blink else (20, 20, 20), r, 1)
            legend.append((p["kind"].upper(), col))
        else:
            col = (210, 170, 60) if p["kind"] == "ammo" else (230, 230, 230)
            ui.rect(col, (ox + p["x"] * s - 2, oy + p["y"] * s - 2, 4, 4))
    if PUZ and not PUZ["solved"]:
        for it in PUZ["items"]:
            if not it["taken"]:
                ui.circle(RUNE_RGB[it["col"]] if (it["on"] or blink) else (60, 60, 60),
                          (ox + it["x"] * s, oy + it["y"] * s), 4)
        legend.append(("PUZZLE", (255, 214, 120)))
    for e in enemies:
        if e["state"] == "alive":
            if e["kind"] in BOSSES:
                ui.circle((200, 80, 255), (ox + e["x"] * s, oy + e["y"] * s), 6)
            else:
                ui.circle((255, 60, 60), (ox + e["x"] * s, oy + e["y"] * s), 3)
    ui.circle((60, 255, 60), (ox + px * s, oy + py * s), 3)
    ui.line((60, 255, 60), (ox + px * s, oy + py * s),
            (ox + (px + math.cos(pa) * 1.2) * s, oy + (py + math.sin(pa) * 1.2) * s), 1)
    for n, (name, col) in enumerate(legend):
        ly = oy + MH * s + 14 + n * 12
        ui.rect(col, (ox, ly - 4, 8, 8))
        ui.text(font, name + " HERE", (240, 240, 240), (ox + 54, ly))


_face_cache = {}


def get_face(hp, firing):
    band = 3 if hp <= 0 else 2 if hp <= 33 else 1 if hp <= 66 else 0
    key = (band, firing)
    if key in _face_cache:
        return _face_cache[key]
    k = U * 2
    surf = pygame.Surface((int(40 * k), int(40 * k)), pygame.SRCALPHA)
    d = Draw(surf, k)
    skin = (214, 158, 116) if band < 2 else (190, 128, 96)
    shaded_ellipse(d, (3, 1, 34, 38), tuple(int(c * .6) for c in skin), skin, 8)
    d.polygon((70, 44, 28), [(5, 14), (7, 3), (20, 0), (33, 3), (35, 14), (30, 9), (20, 7), (10, 9)])
    angry = band >= 1
    for ex in (10, 23):
        d.ellipse((244, 240, 232), (ex, 15, 8, 5))
        d.circle((40, 56, 90), (ex + 4 + (1 if firing else 0), 17.5), 1.7)
    d.line((40, 24, 16), (8, 12), (18, 14 + (3 if angry else 0)), 1.8)
    d.line((40, 24, 16), (32, 12), (22, 14 + (3 if angry else 0)), 1.8)
    d.line((150, 98, 70), (20, 19), (19, 27), 1.2)
    if firing:
        d.rect((250, 248, 240), (12, 29, 16, 5), 0, 2)
        d.line((110, 40, 36), (12, 31.5), (28, 31.5), 0.8)
    elif band < 2:
        d.line((124, 52, 46), (13, 31), (27, 31), 1.6)
    else:
        d.lines((124, 52, 46), False, [(12, 33), (16, 30), (20, 33), (24, 30), (28, 33)], 1.6)
    if band >= 1:
        d.line((176, 20, 20), (7, 10), (9, 26), 1.8)
        d.line((176, 20, 20), (5, 28), (11, 22), 1.0)
    if band >= 2:
        d.line((176, 20, 20), (32, 9), (30, 30), 2.0)
        d.line((176, 20, 20), (15, 24), (22, 37), 2.0)
        d.rect((140, 10, 10), (23, 15.5, 9, 6), 0, 2)
    if band >= 3:
        for ex in (10, 23):
            d.line((30, 10, 10), (ex, 15), (ex + 7, 21), 1.6)
            d.line((30, 10, 10), (ex + 7, 15), (ex, 21), 1.6)
    out = pygame.transform.smoothscale(surf, (int(40 * U), int(40 * U)))
    _face_cache[key] = out
    return out


def draw_hud():
    ui.rect((44, 38, 36), (0, H - 44, W, 44))
    ui.rect((120, 106, 94), (0, H - 44, W, 1.5))
    ui.rect((18, 14, 14), (136, H - 42, 208, 42), 0, 3)
    ui.rect((90, 74, 62), (136, H - 42, 208, 42), 1, 3)
    window.blit(get_face(health, muzzle > 0), (int((W // 2 - 20) * U), int((H - 41) * U)))
    ui.text(font, "AMMO", (210, 176, 104), (176, H - 33), False)
    ui.text(big, f"{ammo:03d}", (255, 192, 64), (176, H - 18))
    ui.text(font, "HEALTH", (214, 128, 116), (304, H - 33), False)
    hcol = (236, 54, 44) if health <= 33 else (255, 154, 44) if health <= 66 else (126, 226, 96)
    ui.text(big, f"{health:03d}", hcol, (304, H - 18))
    alive = sum(e["state"] == "alive" for e in enemies)
    ui.text(font, f"LVL {level_idx + 1}/{len(LEVELS)}  SCORE {score:05d}  DEMONS {alive}", (244, 224, 194), (W // 2, 9))
    for e in enemies:
        if e["kind"] in BOSSES and e["state"] == "alive" and game_state != "story":
            frac = max(0.0, e["hp"] / e["mhp"])
            ui.rect((18, 12, 22), (W // 2 - 102, 20, 204, 12), 0, 3)
            ui.rect((176, 40, 200) if frac > 0.33 else (236, 40, 60), (W // 2 - 100, 22, 200 * frac, 8), 0, 2)
            ui.rect((220, 190, 120), (W // 2 - 102, 20, 204, 12), 1, 3)
            ui.text(font, BOSS_NAME[e["kind"]], (240, 214, 150), (W // 2, 44))
    if msg_t > 0 and game_state == "play":
        ui.text(font, msg_text, (255, 232, 150), (W // 2, 62))
    if PUZ and not PUZ["solved"] and game_state == "play":
        its = PUZ["items"]
        if PUZ["type"] == "runes":
            txt = f"PUZZLE: FIND THE RUNES {sum(o['taken'] for o in its)}/{len(its)}"
        elif PUZ["type"] == "order":
            txt = "PUZZLE: " + " > ".join(RUNE_NAME[its[i]["col"]] for i in PUZ["order"]) \
                  + f"  ({PUZ['seq']}/{len(its)})"
        else:
            txt = f"PUZZLE: LIGHT ALL SWITCHES {sum(o['on'] for o in its)}/{len(its)}"
            if PUZ["timer"] > 0:
                txt += f"  {PUZ['timer']:.0f}S"
        ui.text(font, txt, (255, 214, 120), (W // 2, 76))


_gold_flip = None
_flame_cache = {}


def _flame_glow(r, core):
    key = (r, core)
    g = _flame_cache.get(key)
    if g is None:
        g = pygame.transform.smoothscale(FIRE_CORE if core else FIRE_GLOW, (2 * r, 2 * r))
        _flame_cache[key] = g
    return g


def draw_goldpair(w):
    global _gold_flip
    img = w["img"][0]
    if _gold_flip is None:
        _gold_flip = pygame.transform.flip(img, True, False)
    iw = img.get_width()
    base_y = DISPLAY_H - 44 * U + 26 * U - img.get_height() + int(abs(math.cos(bob)) * 4 * U) + int(6 * U)
    sway = int(math.sin(bob) * 5 * U)
    cx = DISPLAY_W // 2
    for hand, im in ((0, img), (1, _gold_flip)):
        t = max(0.0, min(1.0, (fire_cd - (w["cd"] - 0.14)) / 0.14)) if hand == gold_hand else 0.0
        x = (cx - int(iw * 0.78) if hand == 0 else cx - int(iw * 0.22)) + sway
        y = int(base_y + t * w["kick"] * U)
        window.blit(im, (x, y))
        if muzzle > 0 and hand == gold_hand:
            sz = int((40 + random.randint(0, 10)) * U * 1.2)
            fx = x + int((58.5 if hand == 0 else 41.5) * U)
            fy = y + int(26 * U)
            window.blit(pygame.transform.scale(FLASH, (sz * 2, sz * 2)), (fx - sz, fy - int(sz * 1.3)),
                        special_flags=pygame.BLEND_ADD)


def draw_weapon():
    w = WEAPON_DEFS[cur_weapon]
    if cur_weapon == 3:
        draw_goldpair(w)
        return
    if cur_weapon == 2:
        frames = w["img"]
        ph = (mini_phase % (math.pi / 3)) / (math.pi / 3)
        img = frames[int(ph * len(frames)) % len(frames)]
        recoil = int(random.uniform(0, w["kick"]) * U) if (mini_spin > 0.55 and is_firing()) else 0
    else:
        img = w["img"][0]
        t = max(0.0, min(1.0, (fire_cd - (w["cd"] - 0.18)) / 0.18))
        recoil = int(t * w["kick"] * U)
        if cur_weapon == 1 and 0.15 < fire_cd < 0.6:       # pump-action dip
            recoil += int(10 * U * math.sin((0.6 - fire_cd) / 0.45 * math.pi))
    bx = DISPLAY_W // 2 - img.get_width() // 2 + int(math.sin(bob) * 5 * U)
    by = DISPLAY_H - 44 * U + 26 * U - img.get_height() + recoil + int(abs(math.cos(bob)) * 4 * U)
    window.blit(img, (bx, by))
    if cur_weapon == 4 and flame_t > 0:
        tx, ty = bx + int(60 * U), by + int(22 * U)
        for i in range(10):
            f = i / 9
            r = max(4, int((10 + 62 * f) * U * random.uniform(.85, 1.15)) // 4 * 4)
            window.blit(_flame_glow(r, i < 4), (tx + int(random.uniform(-5, 5) * U * f) - r, ty - int(f * 105 * U) - r),
                        special_flags=pygame.BLEND_ADD)
    if muzzle > 0:
        sz = int((60 + random.randint(0, 14)) * U * 1.4 * w["fsize"])
        fx, fy = bx + int(w["flash"][0] * U), by + int(w["flash"][1] * U)
        window.blit(pygame.transform.scale(FLASH, (sz * 2, sz * 2)), (fx - sz, fy - int(sz * 1.3)),
                    special_flags=pygame.BLEND_ADD)


def draw_story():
    panel = pygame.Surface((int(424 * U), int(196 * U)), pygame.SRCALPHA)
    panel.fill((8, 4, 4, 205))
    window.blit(panel, (int(28 * U), int(26 * U)))
    ui.rect((226, 170, 110), (28, 26, 424, 196), 1.2, 6)
    blink = int(t_game * 2) % 2 == 0
    if FA_OK:
        ui.text(FA_FONT, fa("فصل " + fa_digits(level_idx + 1) + " از " + fa_digits(len(LEVELS))),
                (214, 150, 90), (W // 2, 44))
        ui.text(FA_BIG, fa(CHAPTER_FA[level_idx]), (255, 214, 120), (W // 2, 70))
        for i, ln in enumerate(STORY_FA[level_idx]):
            ui.text(FA_FONT, fa(ln), (240, 228, 208), (W // 2, 104 + i * 19))
        if blink:
            ui.text(FA_FONT, fa("برای ادامه، صفحه را لمس کن"), (244, 234, 214), (W // 2, 206))
        return
    ui.text(font, f"CHAPTER {level_idx + 1} OF {len(LEVELS)}", (214, 150, 90), (W // 2, 44))
    ui.text(big, LEVELS[level_idx]["name"].split(" - ", 1)[-1], (255, 214, 120), (W // 2, 68))
    for i, ln in enumerate(STORY[level_idx]):
        ui.text(font, ln, (240, 228, 208), (W // 2, 102 + i * 17))
    if blink:
        ui.text(font, "TAP TO CONTINUE", (244, 234, 214), (W // 2, 206))


# ---------------------------------------------------------------- menu + settings
set_page = 0                                   # settings tab: 0 sound, 1 graphics, 2 controls
R_TABS = [pygame.Rect(43 + (2 - i) * 134, 40, 126, 26) for i in range(3)]
TAB_LABELS = [("صدا", "SOUND"), ("گرافیک", "GRAPHICS"), ("کنترل", "CONTROLS")]
R_SFX_M, R_SFX_B, R_SFX_P = pygame.Rect(60, 98, 34, 24), pygame.Rect(102, 100, 276, 20), pygame.Rect(386, 98, 34, 24)
R_MUS_M, R_MUS_B, R_MUS_P = pygame.Rect(60, 160, 34, 24), pygame.Rect(102, 162, 276, 20), pygame.Rect(386, 160, 34, 24)
R_GFX = [pygame.Rect(43 + (2 - i % 3) * 134, 88 + (i // 3) * 30, 126, 26) for i in range(6)]
R_RES = [pygame.Rect(43 + (5 - i) * 65, 190, 62, 24) for i in range(6)]
R_FPS = pygame.Rect(120, 222, 240, 26)
R_FIXED = pygame.Rect(110, 140, 260, 26)
R_LAYOUT = pygame.Rect(110, 180, 260, 30)
R_BACK = pygame.Rect(170, 258, 140, 28)
GFX_ORDER = ["auto", "vlow", "low", "med", "high", "vhigh"]
RES_VALUES = [0.2, 0.3, 0.45, 0.65, 0.9]
# name: (lowest scale, highest scale, start scale, fps cap, adaptive)
GFX_PRESETS = {"auto": (0.2, 0.9, 0.3, 60, True), "vlow": (0.2, 0.2, 0.2, 30, False),
               "low": (0.3, 0.3, 0.3, 30, False), "med": (0.4, 0.4, 0.4, 45, False),
               "high": (0.6, 0.6, 0.6, 60, False), "vhigh": (0.9, 0.9, 0.9, 60, False)}
GFX_LABEL = {"auto": ("خودکار", "AUTO"), "vlow": ("خیلی کم", "VERY LOW"), "low": ("کم", "LOW"),
             "med": ("متوسط", "MEDIUM"), "high": ("زیاد", "HIGH"), "vhigh": ("خیلی زیاد", "VERY HIGH")}
GFX_HINT = {
    "auto": ("خودکار: بهترین کیفیت و روانی را برای گوشی تو پیدا می_کند", "AUTO: finds the best quality and FPS for your phone"),
    "vlow": ("خیلی کم: سبک_ترین حالت برای گوشی_های خیلی ضعیف", "VERY LOW: lightest, for very weak phones"),
    "low": ("کم: سریع و روان، مناسب گوشی_های ضعیف", "LOW: fast, for weak phones"),
    "med": ("متوسط: تعادل بین کیفیت و روانی", "MEDIUM: balanced"),
    "high": ("زیاد: تصویر شفاف برای گوشی_های قوی", "HIGH: sharp picture for strong phones"),
    "vhigh": ("خیلی زیاد: بهترین تصویر، فقط گوشی_های پرچم_دار", "VERY HIGH: best picture, flagship phones only")}
GFX_LO, GFX_HI, GFX_FPS, GFX_ADAPT = 0.2, 0.8, 60, True
MENU_LABELS = {"continue": ("ادامه مرحله", "CONTINUE"), "start": ("شروع بازی", "NEW GAME"),
               "settings": ("تنظیمات", "SETTINGS"), "exit": ("خروج", "EXIT")}
MENU_COL = {"continue": (110, 44, 34), "start": (90, 40, 34), "settings": (60, 40, 36), "exit": (60, 40, 36)}


def has_save():
    g = STORE.get("game") or {}
    return isinstance(g.get("level"), int) and 0 <= g["level"] < len(LEVELS)


def save_progress():
    STORE["game"] = {"level": level_idx, "health": int(health), "ammo": int(ammo), "score": int(score),
                     "owned": list(owned), "weapon": int(cur_weapon)}
    write_store()


def clear_progress():
    STORE["game"] = {}
    write_store()


def apply_gfx():
    global GFX_LO, GFX_HI, GFX_FPS, GFX_ADAPT
    name = SET.get("gfx", "auto")
    if name not in GFX_PRESETS:
        name = SET["gfx"] = "auto"
    GFX_LO, GFX_HI, start, GFX_FPS, GFX_ADAPT = GFX_PRESETS[name]
    r = SET.get("res", "auto")
    if isinstance(r, (int, float)) and not isinstance(r, bool):      # a fixed 3D resolution was chosen
        start = min(RES_VALUES, key=lambda v: abs(v - r))
        GFX_LO = GFX_HI = start
        GFX_ADAPT = False
    setup_view(float(FIXED_SCALE) if FIXED_SCALE else start)


# ---- button layout (drag buttons around, saved in the settings)
LAYOUT_ITEMS = {"fire": btn_fire, "map": btn_map, "gun": btn_gun, "pause": btn_pause}
LAYOUT_DEFAULT = {k: (r.x, r.y) for k, r in LAYOUT_ITEMS.items()}
LAYOUT_DEFAULT["stick"] = STICK_HOME
R_LDONE = pygame.Rect(W // 2 - 110, 128, 100, 30)
R_LRESET = pygame.Rect(W // 2 + 10, 128, 100, 30)


def layout_rect(name):
    if name == "stick":
        return pygame.Rect(int(STICK_HOME[0] - STICK_R), int(STICK_HOME[1] - STICK_R), int(2 * STICK_R), int(2 * STICK_R))
    return LAYOUT_ITEMS[name]


def place_item(name, x, y):
    """x, y = top-left corner (for the stick: its centre)."""
    global STICK_HOME
    if name == "stick":
        STICK_HOME = (min(max(x, STICK_R + 4), W - STICK_R - 4), min(max(y, STICK_R + 10), H - 46 - STICK_R))
    else:
        r = LAYOUT_ITEMS[name]
        r.x = int(min(max(x, 2), W - r.w - 2))
        r.y = int(min(max(y, 2), H - 46 - r.h))


def apply_layout():
    lay = SET.get("layout") or {}
    for name, dflt in LAYOUT_DEFAULT.items():
        try:
            x, y = lay.get(name, dflt)
            place_item(name, float(x), float(y))
        except Exception:
            place_item(name, *dflt)


def save_layout():
    SET["layout"] = {n: [layout_rect(n).centerx if n == "stick" else layout_rect(n).x,
                         layout_rect(n).centery if n == "stick" else layout_rect(n).y] for n in LAYOUT_DEFAULT}
    write_store()


def sens_mul():
    return 0.4 + 1.2 * SET["sens"]


def load_save():
    global health, ammo, score, level_start_score, game_state, show_map, cur_weapon, resume_ok
    g = STORE["game"]
    health = max(1, min(100, int(g.get("health", 100))))
    ammo = max(0, int(g.get("ammo", 60)))
    score = int(g.get("score", 0))
    level_start_score = score
    ow = g.get("owned") or [True, False, False, False, False]
    owned[:] = [bool(v) for v in (list(ow) + [False] * 5)[:5]]
    owned[0] = True
    cur_weapon = int(g.get("weapon", 0))
    if not (0 <= cur_weapon < len(WEAPON_DEFS)) or not owned[cur_weapon]:
        cur_weapon = 0
    show_map = False
    load_level(int(g["level"]))
    resume_ok = False
    game_state = "story"


def menu_items():
    items = []
    if resume_ok or has_save():
        items.append("continue")
    return items + ["start", "settings", "exit"]


def menu_rect(i, n):
    return pygame.Rect(155, 100 + i * 44, 170, 36)


def go_menu():
    global game_state, resume_ok
    resume_ok = True
    game_state = "menu"


def label(fa_s, en_s, color, center, big_font=False):
    if FA_OK:
        ui.text(FA_BIG if big_font else FA_FONT, fa(fa_s), color, center)
    else:
        ui.text(big if big_font else font, en_s, color, center)


def draw_menu():
    for i in range(15):
        bx = W // 2 - 126 + i * 18
        ui.rect((140, 10, 10), (bx, 6, 4, 8 + (i * 37) % 22), 0, 2)
    for off, col in ((3, (34, 0, 0)), (0, (214, 30, 22))):
        t = title_font.render("MINI DOOM", True, col)
        window.blit(t, t.get_rect(center=((W // 2) * U + off, 48 * U + off)))
    ui.text(font, f"HELL KEEP - {len(LEVELS)} LEVELS", (234, 174, 84), (W // 2, 78))
    items = menu_items()
    for i, k in enumerate(items):
        draw_button(menu_rect(i, len(items)), MENU_LABELS[k][0] if FA_OK else MENU_LABELS[k][1],
                    False, MENU_COL[k], 2)


def draw_slider(rm, rb, rp, v):
    draw_button(rm, "-", False, (60, 40, 36))
    draw_button(rp, "+", False, (60, 40, 36))
    ui.rect((26, 18, 16), (rb.x, rb.y, rb.w, rb.h), 0, 8)
    if v > 0.01:
        ui.rect((214, 120, 56), (rb.x, rb.y, max(rb.h, rb.w * v), rb.h), 0, 8)
    ui.rect((230, 190, 160), (rb.x, rb.y, rb.w, rb.h), 1, 8)
    kx = rb.x + rb.w * v
    ui.rect((255, 240, 214), (kx - 4, rb.y - 3, 8, rb.h + 6), 0, 4)
    ui.text(font, f"{int(round(v * 100))}%", (255, 255, 255), (rb.centerx, rb.centery))


def page_sliders():
    if set_page == 0:
        return [("sfx", R_SFX_M, R_SFX_B, R_SFX_P), ("music", R_MUS_M, R_MUS_B, R_MUS_P)]
    if set_page == 2:
        return [("sens", R_SFX_M, R_SFX_B, R_SFX_P)]
    return []


def res_label(v):
    return f"{int(RENDER_W * v) // 2 * 2}x{int(RENDER_H * v) // 2 * 2}"


def draw_settings():
    panel = pygame.Surface((int(420 * U), int(280 * U)), pygame.SRCALPHA)
    panel.fill((8, 4, 4, 215))
    window.blit(panel, (int(30 * U), int(10 * U)))
    ui.rect((226, 170, 110), (30, 10, 420, 280), 1.2, 6)
    label("تنظیمات", "SETTINGS", (255, 214, 120), (W // 2, 24), True)
    for i, (fs, en) in enumerate(TAB_LABELS):
        draw_button(R_TABS[i], fs if FA_OK else en, set_page == i, (60, 40, 36), 1)
    if set_page == 0:
        label("صدای افکت_ها", "SOUND EFFECTS", (214, 150, 90), (W // 2, 86))
        draw_slider(R_SFX_M, R_SFX_B, R_SFX_P, SET["sfx"])
        label("موسیقی", "MUSIC", (214, 150, 90), (W // 2, 148))
        draw_slider(R_MUS_M, R_MUS_B, R_MUS_P, SET["music"])
    elif set_page == 1:
        label("کیفیت گرافیک", "QUALITY", (214, 150, 90), (W // 2, 78))
        for name, r in zip(GFX_ORDER, R_GFX):
            draw_button(r, GFX_LABEL[name][0] if FA_OK else GFX_LABEL[name][1], SET["gfx"] == name,
                        (60, 40, 36), 1)
        hint = GFX_HINT[SET["gfx"]]
        label(hint[0], hint[1], (200, 176, 150), (W // 2, 158))
        label("رزولوشن تصویر سه_بعدی", "3D RESOLUTION", (214, 150, 90), (W // 2, 178))
        cur = SET.get("res", "auto")
        sel = 0
        if isinstance(cur, (int, float)) and not isinstance(cur, bool):
            sel = 1 + RES_VALUES.index(min(RES_VALUES, key=lambda v: abs(v - cur)))
        for i, r in enumerate(R_RES):
            if i == 0:
                draw_button(r, "خودکار" if FA_OK else "AUTO", sel == 0, (60, 40, 36), 1)
            else:
                draw_button(r, res_label(RES_VALUES[i - 1]), sel == i, (60, 40, 36))
        on = SET["fps"]
        if FA_OK:
            draw_button(R_FPS, "نمایش فریم بر ثانیه: " + ("روشن" if on else "خاموش"), on, (60, 40, 36), 1)
        else:
            draw_button(R_FPS, "SHOW FPS: " + ("ON" if on else "OFF"), on, (60, 40, 36))
    else:
        label("حساسیت چرخش", "LOOK SENSITIVITY", (214, 150, 90), (W // 2, 86))
        draw_slider(R_SFX_M, R_SFX_B, R_SFX_P, SET["sens"])
        fx = SET["fixed"]
        if FA_OK:
            draw_button(R_FIXED, "آنالوگ ثابت: " + ("روشن" if fx else "خاموش"), fx, (60, 40, 36), 1)
            draw_button(R_LAYOUT, "تغییر چیدمان دکمه_ها", False, (90, 40, 34), 1)
        else:
            draw_button(R_FIXED, "FIXED STICK: " + ("ON" if fx else "OFF"), fx, (60, 40, 36))
            draw_button(R_LAYOUT, "EDIT BUTTON LAYOUT", False, (90, 40, 34))
    draw_button(R_BACK, "بازگشت" if FA_OK else "BACK", False, (90, 40, 34), 1)


def draw_layout():
    label("چیدمان دکمه_ها", "BUTTON LAYOUT", (255, 214, 120), (W // 2, 50), True)
    label("هر دکمه را بکش و هرجا خواستی رها کن", "DRAG EACH BUTTON WHERE YOU WANT IT", (240, 228, 208), (W // 2, 82))
    drag = {f["drag"] for f in fingers.values() if f.get("drag")}
    for name in LAYOUT_DEFAULT:
        r = layout_rect(name)
        ui.rect((255, 230, 120) if name in drag else (170, 150, 110), (r.x - 2, r.y - 2, r.w + 4, r.h + 4),
                1.8 if name in drag else 1, 14)
    draw_button(R_LDONE, "ذخیره" if FA_OK else "DONE", False, (90, 40, 34), 1)
    draw_button(R_LRESET, "بازنشانی" if FA_OK else "RESET", False, (60, 40, 36), 1)


def layout_press(pos):
    global game_state, set_page
    if point_in(R_LDONE, pos):
        save_layout()
        play(click_sound)
        set_page = 2
        game_state = "settings"
    elif point_in(R_LRESET, pos):
        SET["layout"] = {}
        apply_layout()
        write_store()
        play(click_sound)


def draw_fps():
    if SET["fps"]:
        ui.text(font, f"FPS {clock.get_fps():.0f}  Q {SCALE:.2f}", (200, 255, 200), (W // 2, 9))


def slider_set(key, pos, rb):
    SET[key] = max(0.0, min(1.0, (pos[0] - rb.x) / rb.w))
    apply_volumes()


def menu_press(pos):
    global game_state, running, resume_ok
    items = menu_items()
    for i, k in enumerate(items):
        if point_in(menu_rect(i, len(items)), pos):
            play(click_sound)
            if k == "continue":
                if resume_ok:
                    resume_ok = False
                    game_state = "play"
                else:
                    load_save()
            elif k == "start":
                resume_ok = False
                reset()
                game_state = "story"
            elif k == "settings":
                game_state = "settings"
            else:
                running = False
            return


def settings_press(pos):
    global game_state, set_page
    for i, r in enumerate(R_TABS):
        if point_in(r, pos):
            set_page = i
            play(click_sound)
            return
    if point_in(R_BACK, pos):
        write_store()
        play(click_sound)
        game_state = "menu"
        return
    for key, rm, rb, rp in page_sliders():
        if point_in(rm, pos):
            SET[key] = max(0.0, round(SET[key] - 0.1, 2))
        elif point_in(rp, pos):
            SET[key] = min(1.0, round(SET[key] + 0.1, 2))
        elif point_in(pygame.Rect(rb.x - 4, rb.y - 8, rb.w + 8, rb.h + 16), pos):
            slider_set(key, pos, rb)
        else:
            continue
        apply_volumes()
        write_store()
        play(click_sound)
        return
    if set_page == 1:
        for name, r in zip(GFX_ORDER, R_GFX):
            if point_in(r, pos):
                if SET["gfx"] != name:
                    SET["gfx"] = name
                    apply_gfx()
                    write_store()
                play(click_sound)
                return
        for i, r in enumerate(R_RES):
            if point_in(r, pos):
                SET["res"] = "auto" if i == 0 else RES_VALUES[i - 1]
                apply_gfx()
                write_store()
                play(click_sound)
                return
        if point_in(R_FPS, pos):
            SET["fps"] = not SET["fps"]
            write_store()
            play(click_sound)
    elif set_page == 2:
        if point_in(R_FIXED, pos):
            SET["fixed"] = not SET["fixed"]
            write_store()
            play(click_sound)
        elif point_in(R_LAYOUT, pos):
            play(click_sound)
            game_state = "layout"


def back_pressed():
    global game_state, resume_ok, set_page
    if game_state == "play":
        go_menu()
    elif game_state == "settings":
        write_store()
        game_state = "menu"
    elif game_state == "layout":
        save_layout()
        set_page = 2
        game_state = "settings"
    elif game_state == "menu" and resume_ok:
        resume_ok = False
        game_state = "play"


def draw_ui():
    if game_state == "play":
        cx, cy = DISPLAY_W // 2, DISPLAY_H // 2
        a, b, c_ = int(3 * U), int(9 * U), max(2, int(U))
        pygame.draw.line(window, (255, 240, 210), (cx - b, cy), (cx - a, cy), c_)
        pygame.draw.line(window, (255, 240, 210), (cx + a, cy), (cx + b, cy), c_)
        pygame.draw.line(window, (255, 240, 210), (cx, cy - b), (cx, cy - a), c_)
        pygame.draw.line(window, (255, 240, 210), (cx, cy + a), (cx, cy + b), c_)
        draw_weapon()
    in_menu = game_state in ("menu", "settings")
    if not in_menu:
        draw_hud()
        if show_map and game_state != "layout":
            draw_minimap()
    if game_state in ("play", "levelclear", "lose", "win", "layout"):
        draw_stick()
        draw_button(btn_fire, "FIRE", is_firing(), (110, 36, 30))
        draw_button(btn_map, "MAP", show_map, (60, 40, 36))
        draw_button(btn_gun, WEAPON_DEFS[cur_weapon]["name"], False, (60, 40, 36))
    if game_state in ("play", "layout"):
        draw_button(btn_pause, "MENU", False, (60, 40, 36))

    if game_state == "menu":
        draw_menu()
    elif game_state == "settings":
        draw_settings()
    elif game_state == "layout":
        draw_layout()
    elif game_state == "levelclear":
        ui.text(large, "LEVEL CLEARED", (255, 214, 120), (W // 2, H // 2 - 40))
        ui.text(big, LEVELS[level_idx]["name"], (234, 174, 84), (W // 2, H // 2 - 8))
        ui.text(font, f"NEXT: {LEVELS[level_idx + 1]['name']}", (244, 234, 214), (W // 2, H // 2 + 20))
        draw_button(btn_restart, "NEXT LEVEL", False, (90, 40, 34))
    elif game_state == "story":
        draw_story()
    elif game_state == "win":
        ui.text(large, "HELL IS CONQUERED!", (255, 214, 120), (W // 2, 52))
        if FA_OK:
            for i, ln in enumerate(EPILOGUE_FA):
                ui.text(FA_FONT, fa(ln), (240, 228, 208), (W // 2, 84 + i * 18))
        else:
            for i, ln in enumerate(EPILOGUE):
                ui.text(font, ln, (240, 228, 208), (W // 2, 84 + i * 16))
        ui.text(big, f"FINAL SCORE {score:05d}", (234, 174, 84), (W // 2, 182))
        draw_button(btn_restart, "PLAY AGAIN", False, (90, 40, 34))
    elif game_state == "lose":
        t = title_font.render("YOU DIED", True, (228, 32, 26))
        window.blit(t, t.get_rect(center=((W // 2) * U, (H // 2 - 30) * U)))
        draw_button(btn_restart, "RESTART", False, (90, 40, 34))


# ---------------------------------------------------------------- input
def window_to_internal(x, y):
    """Screen pixels -> logical UI units (accounts for the centered, scaled game area)."""
    return ((x - OUT_X) * W / OUT_W, (y - OUT_Y) * H / OUT_H)


def on_press(pos):
    global show_map, game_state
    if game_state == "menu":
        menu_press(pos)
        return
    if game_state == "settings":
        settings_press(pos)
        return
    if game_state == "layout":
        layout_press(pos)
        return
    if game_state == "story":
        game_state = "play"
        save_progress()
        return
    if game_state == "play" and point_in(btn_pause, pos):
        play(click_sound)
        go_menu()
        return
    if point_in(btn_map, pos):
        show_map = not show_map
    elif game_state == "play" and point_in(btn_gun, pos):
        cycle_weapon()
    if point_in(btn_restart, pos):
        if game_state == "levelclear":
            next_level()
        elif game_state == "lose":
            restart_level()
        elif game_state == "win":
            reset()
            game_state = "story"


# ---------------------------------------------------------------- main loop
FIXED_SCALE = os.environ.get("DOOM_FIXED_SCALE")
apply_layout()
apply_gfx()
reset()
game_state = "menu"
if os.environ.get("DOOM_LEVEL"):  # test hook: start on level N (1-based)
    load_level(int(os.environ["DOOM_LEVEL"]) - 1)
if os.environ.get("DOOM_START"):  # test hook: "x,y,angle"
    px, py, pa = (float(v) for v in os.environ["DOOM_START"].split(","))
if os.environ.get("DOOM_SKIP_TITLE"):
    game_state = "play"
if os.environ.get("DOOM_STATE"):   # test hook: menu / settings / story ...
    game_state = os.environ["DOOM_STATE"]
set_page = int(os.environ.get("DOOM_PAGE", "0"))
BACK_KEYS = {pygame.K_ESCAPE, getattr(pygame, "K_AC_BACK", pygame.K_ESCAPE)}
TEST_FRAMES = int(os.environ.get("DOOM_TEST_FRAMES", "0"))  # 0 = run normally
SHOT = os.environ.get("DOOM_SHOT")
running = True
frame = 0
render_ms = 25.0
cooldown = 0

while running:
    dt = min(clock.tick(30 if game_state in ("menu", "settings", "story", "layout") else GFX_FPS) / 1000, .05)
    t_game += dt
    fire_cd = max(0.0, fire_cd - dt)
    hurt_flash = max(0.0, hurt_flash - dt * 2)
    muzzle = max(0.0, muzzle - dt)
    flame_t = max(0.0, flame_t - dt)
    msg_t = max(0.0, msg_t - dt)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif event.type == pygame.KEYDOWN and event.key in BACK_KEYS:
            back_pressed()
        elif event.type == pygame.FINGERDOWN:
            finger_down(event.finger_id, window_to_internal(event.x * SW, event.y * SH))
        elif event.type == pygame.FINGERMOTION:
            finger_move(event.finger_id, window_to_internal(event.x * SW, event.y * SH))
        elif event.type == pygame.FINGERUP:
            finger_up(event.finger_id)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 \
                and not getattr(event, "touch", False):
            finger_down("mouse", window_to_internal(*event.pos))
        elif event.type == pygame.MOUSEMOTION and "mouse" in fingers \
                and not getattr(event, "touch", False):
            finger_move("mouse", window_to_internal(*event.pos))
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1 \
                and not getattr(event, "touch", False):
            finger_up("mouse")

    update_particles(dt)
    set_music("menu" if game_state in ("menu", "settings") else "ambient")
    if game_state in ("menu", "settings") and not resume_ok:
        pa += dt * 0.12                    # slow camera sweep behind the menu
    if game_state == "play":
        if not any(f["role"] in ("look", "fire") for f in fingers.values()):
            pitch *= max(0.0, 1.0 - dt * 1.3)        # view slowly returns to level
        sxv, syv = stick_vector()
        fwd = -syv * MOVE * dt                 # push up = forward, down = backward
        strafe = sxv * MOVE * 0.8 * dt         # push sideways = strafe
        if fwd or strafe:
            move(math.cos(pa) * fwd - math.sin(pa) * strafe,
                 math.sin(pa) * fwd + math.cos(pa) * strafe)
            bob += dt * 9 * min(1.0, math.hypot(sxv, syv))

        wdef = WEAPON_DEFS[cur_weapon]
        if cur_weapon == 2:                 # minigun: barrels must spin up first
            if is_firing() and ammo >= 1:
                mini_spin = min(1.0, mini_spin + dt * 2.2)
            else:
                mini_spin = max(0.0, mini_spin - dt * 1.6)
            ready = mini_spin > 0.55
        else:
            mini_spin = max(0.0, mini_spin - dt * 3.0)
            ready = True
        mini_phase += mini_spin * dt * 32
        if is_firing() and ready and fire_cd <= 0:
            if ammo >= wdef["need"]:
                shoot()
                fire_cd = wdef["cd"]
            elif ammo > 0 and cur_weapon != 0:
                cur_weapon = 0              # not enough ammo for this gun: back to the blaster

        for p in pickups:
            if p["taken"] or math.hypot(p["x"] - px, p["y"] - py) >= 0.6:
                continue
            if p["kind"] == "health" and health < 100:
                health = min(100, health + 25)
                p["taken"] = True
            elif p["kind"] == "ammo":
                ammo += 12
                p["taken"] = True
            elif p["kind"] in PK_WEAPON:
                wi = PK_WEAPON[p["kind"]]
                owned[wi] = True
                cur_weapon = wi
                fire_cd = 0.3
                mini_spin = 0.0
                ammo += 10
                set_msg("YOU GOT THE " + WEAPON_DEFS[wi]["name"] + "!  +10 AMMO", 3.5)
                p["taken"] = True
            if p["taken"]:
                play(pickup_sound)

        update_puzzle(dt)
        update_enemies(dt)
        update_fireballs(dt)

        has_ammo_source = ammo > 0 or any(not p["taken"] and p["kind"] == "ammo" for p in pickups)
        if health <= 0:
            game_state = "lose"
        elif all(e["state"] == "dead" for e in enemies):
            score += 500   # level clear bonus
            game_state = "win" if level_idx >= len(LEVELS) - 1 else "levelclear"
            if game_state == "win":
                clear_progress()
        elif not has_ammo_source and any(e["state"] == "alive" for e in enemies) \
                and not any(e["kind"] in BOSSES and e["state"] == "alive" for e in enemies):
            game_state = "lose"  # out of ammo with demons still alive: unwinnable
            # (fix: a demon that is still "dying" no longer causes a false loss)

    t0 = time.perf_counter()
    render_view()
    # 3D view: smooth (bilinear) upscale to half screen size, then an exact, cheap 2x blow-up.
    # This removes the blocky pixel look without raising the expensive render resolution.
    if (VW, VH) == mid_buf.get_size():
        src = view
    else:
        pygame.transform.smoothscale(view, mid_buf.get_size(), mid_buf)
        src = mid_buf
    if hurt_flash > 0.4:  # screen shake when hit
        if big_buf is None:
            big_buf = pygame.Surface((OUT_W, OUT_H))
        pygame.transform.scale(src, (OUT_W, OUT_H), big_buf)
        window.fill((0, 0, 0))
        window.blit(big_buf, (random.randint(-int(3 * U), int(3 * U)), random.randint(-int(3 * U), int(3 * U))))
    else:
        pygame.transform.scale(src, (OUT_W, OUT_H), window)
    draw_ui()
    draw_fps()
    screen.blit(window, (OUT_X, OUT_Y))
    pygame.display.flip()
    render_ms = render_ms * 0.92 + (time.perf_counter() - t0) * 1000 * 0.08

    # adaptive resolution: stay smooth on slower devices, sharpen on fast ones
    frame += 1
    cooldown = max(0, cooldown - 1)
    if GFX_ADAPT and not FIXED_SCALE and frame % 40 == 0 and cooldown == 0 \
            and game_state in ("play", "levelclear", "lose"):
        if render_ms > 22 and SCALE > GFX_LO + 0.01:
            setup_view(max(GFX_LO, round(SCALE - 0.1, 2)))
            cooldown = 100
        elif render_ms < 9 and SCALE < GFX_HI - 0.01:
            setup_view(min(GFX_HI, round(SCALE + 0.1, 2)))
            cooldown = 100

    if TEST_FRAMES and frame >= TEST_FRAMES:
        if SHOT:
            pygame.image.save(window, SHOT)
        running = False

pygame.quit()
if not TEST_FRAMES:
    sys.exit()
