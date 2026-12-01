"""Путь к Солнцу (Jumper) — аркадный вертикальный платформер на Pygame.

Управление: A/D или стрелки — движение, W/Вверх/Пробел — прыжок (в воздухе — двойной).
Подробности — в меню игры и в файле README.md.
"""
import math
import os
import random

import pygame

pygame.init()
AUDIO_OK = True
try:
    pygame.mixer.init(frequency=22050, size=-16, channels=2)
    pygame.mixer.set_num_channels(16)
    pygame.mixer.set_reserved(2)  # каналы 0 и 1 — только для музыки
except pygame.error:
    AUDIO_OK = False

# ----------------------------------------------------------------------------
# НАСТРОЙКИ
# ----------------------------------------------------------------------------
WIDTH, HEIGHT = 480, 720
FPS = 60
GOAL_METERS = 7500
PIXELS_PER_METER = 10

# Отладка (задания 2 и 3). Скрыта с экрана; включается горячими клавишами: F3 — надпись, F4 — print в консоль.
DEBUG_OVERLAY_DEFAULT = False
DEBUG_PRINT_DEFAULT = False

# Физика
GRAVITY = 1280.0
MAX_FALL = 950.0
JUMP_V = -720.0
DOUBLE_JUMP_V = -640.0
MOVE_SPEED = 360.0
JETPACK_TIME = 3.0          # сколько секунд длится полёт на ракете
JETPACK_AFTER_INVULN = 3.0  # неуязвимость ПОСЛЕ конца полёта (во время полёта она тоже есть)
STAR_TIME = 6.0             # звезда: неуязвимость + сбивает врагов
START_HEARTS = 3
MAX_HEARTS = 6
COYOTE_TIME = 0.10
JUMP_BUFFER = 0.12

# Цвета
WHITE = (255, 255, 255)
BLACK = (18, 20, 28)
YELLOW = (255, 220, 65)
RED = (235, 70, 70)
CYAN = (100, 225, 255)
GOLD = (255, 195, 45)
GREEN = (110, 230, 130)
GREY = (150, 160, 185)
DARK_PANEL = (18, 22, 34, 205)

# Зоны: (с какого метра, название, файл музыки)
ZONES = [
    (0, "1. ЗЕЛЁНЫЕ ЛУГА", "zone_1"),
    (1200, "2. ВЫСОКИЕ ГОРЫ", "zone_2"),
    (2600, "3. ОБЛАЧНОЕ НЕБО", "zone_3"),
    (4000, "4. ОТКРЫТЫЙ КОСМОС", "zone_4"),
    (6400, "5. ОРБИТА СОЛНЦА", "zone_5"),
]

# Звания по очкам (очки = метры + бонусы за монеты, кристаллы, прыжки на врагов)
RANKS = [
    (0, "Новичок"),
    (400, "Прыгун"),
    (1200, "Скалолаз"),
    (2500, "Облачный странник"),
    (4500, "Космонавт"),
    (7000, "Звёздный капитан"),
    (9500, "Покоритель Солнца"),
]

HAZARD_NAMES = {
    "bat": "Тебя сбила летучая мышь",
    "spike": "Ты наткнулся на шипы",
    "saw": "Тебя разрезала пила",
    "ghost": "Тебя настиг призрак",
    "bee": "Тебя ужалила пчела",
    "ufo": "Тебя сжёг луч НЛО",
    "meteor": "В тебя попал метеорит",
    "fall": "Ты упал в бездну",
}

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(BASE_DIR, "assets", "images")
SND_DIR = os.path.join(BASE_DIR, "assets", "sounds")
SAVE_PATH = os.path.join(BASE_DIR, "save.txt")

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Путь к Солнцу — Аркадный платформер")
clock = pygame.time.Clock()


# ----------------------------------------------------------------------------
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ----------------------------------------------------------------------------
def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))


def zone_index(meters):
    idx = 0
    for i, z in enumerate(ZONES):
        if meters >= z[0]:
            idx = i
    return idx


def rank_index(score, won=False):
    if won:
        return len(RANKS) - 1
    idx = 0
    for i, (need, _name) in enumerate(RANKS):
        if score >= need:
            idx = i
    return idx


def load_image(name, size=None):
    img = pygame.image.load(os.path.join(IMG_DIR, name)).convert_alpha()
    if size:
        img = pygame.transform.scale(img, size)
    return img


def load_sheet(name, frames, size):
    sheet = load_image(name)
    fw, fh = sheet.get_width() // frames, sheet.get_height()
    return [pygame.transform.scale(sheet.subsurface((i * fw, 0, fw, fh)), size) for i in range(frames)]


def load_sound(name):
    path = os.path.join(SND_DIR, name)
    if AUDIO_OK and os.path.exists(path):
        try:
            return pygame.mixer.Sound(path)
        except pygame.error:
            return None
    return None


def load_save():
    data = {
        "best_meters": 0, "best_score": 0, "coins": 0, "wins": 0,
        "up_jumps": 0, "up_hearts": 0, "up_jetpack": 0, "up_magnet": 0, "up_star": 0, "up_shield": 0,
        "music_vol": 5, "sfx_vol": 8, "auto_jump": 0,
    }
    if os.path.exists(SAVE_PATH):
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        if k in data:
                            data[k] = int(v)
        except (OSError, ValueError):
            pass
    return data


def write_save(data):
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as f:
            for k, v in data.items():
                f.write(f"{k}={v}\n")
    except OSError:
        pass


# ----------------------------------------------------------------------------
# РЕСУРСЫ
# ----------------------------------------------------------------------------
font_title = pygame.font.SysFont("arial", 38, bold=True)
font_big = pygame.font.SysFont("arial", 28, bold=True)
font_med = pygame.font.SysFont("arial", 21, bold=True)
font_small = pygame.font.SysFont("arial", 16, bold=True)
font_tiny = pygame.font.SysFont("consolas,couriernew,monospace", 14, bold=True)

SPRITE_SIZE = (46, 52)
idle_sheet = load_image("idle.png")
_iw, _ih = idle_sheet.get_width() // 2, idle_sheet.get_height()
img_idle = pygame.transform.scale(idle_sheet.subsurface((0, 0, _iw, _ih)), SPRITE_SIZE)
img_jump = load_image("jump.png", SPRITE_SIZE)
img_fall = load_image("fall.png", SPRITE_SIZE)
img_hurt = load_image("hit.png", SPRITE_SIZE)
img_run = load_sheet("run.png", 4, SPRITE_SIZE)

PLAT_W, PLAT_H = 110, 22
_plat_src = {n: load_image(f"plat_{n}.png") for n in ("normal", "space", "moving", "crumble", "spring", "boost", "ice", "cloud")}
_plat_cache = {}


def plat_sprite(ptype, is_space, width):
    key = ("space" if (ptype == "normal" and is_space) else ptype, width)
    if key not in _plat_cache:
        _plat_cache[key] = pygame.transform.scale(_plat_src[key[0]], (width, PLAT_H))
    return _plat_cache[key]


coin_frames = load_sheet("coin.png", 4, (26, 26))
gem_frames = load_sheet("gem.png", 4, (28, 28))
bat_frames = load_sheet("enemy.png", 2, (46, 30))
bee_frames = load_sheet("bee.png", 2, (44, 34))
ufo_frames = load_sheet("ufo.png", 2, (66, 30))
ghost_frames = load_sheet("ghost.png", 2, (40, 46))
spike_img = load_image("trap.png", (44, 22))
shield_img = load_image("shield.png", (30, 30))
jetpack_img = load_image("rocket.png", (34, 42))
_mg = load_image("magnet.png")
magnet_img = pygame.transform.scale(_mg, (_mg.get_width() * 3, _mg.get_height() * 3))
star_img = load_image("star.png", (30, 30))
heart_img = load_image("heart.png", (30, 26))
heart_small = load_image("heart.png", (22, 19))
saw_base = load_image("saw.png", (36, 36))
saw_frames = [pygame.transform.rotate(saw_base, i * 30) for i in range(12)]
meteor_img = load_image("meteor.png", (28, 52))

planet_sprites = {
    "moon": load_image("planet_moon.png", (85, 85)),
    "mars": load_image("planet_mars.png", (76, 76)),
    "saturn": load_image("planet_saturn.png", (135, 86)),
    "neptune": load_image("planet_neptune.png", (96, 96)),
}
sun_goal_img = load_image("sun_goal.png", (280, 280))


# ----------------------------------------------------------------------------
# ЗВУК И МУЗЫКА
# ----------------------------------------------------------------------------
class Audio:
    SFX = {
        "jump": "jump.wav", "djump": "djump.wav", "spring": "spring.wav", "coin": "coin.wav",
        "gem": "gem.wav", "hit": "hit.wav", "power": "power.wav", "stomp": "stomp.wav",
        "magnet": "magnet.wav", "laser": "laser.wav", "warn": "warn.wav", "meteor": "meteor.wav",
        "rank": "rank.wav", "star": "star.wav", "heart": "heart.wav", "win": "win.wav", "gameover": "gameover.wav", "pause": "pause.wav",
    }
    TRACK_FALLBACKS = ["bg_theme.wav"]

    def __init__(self, music_level=5, sfx_level=8):
        self.muted = False
        self.sfx = {k: load_sound(v) for k, v in self.SFX.items()}
        self.tracks = {}
        for name in [z[2] for z in ZONES] + ["menu"]:
            snd = load_sound(name + ".wav")
            if snd is None:
                for fb in self.TRACK_FALLBACKS:
                    snd = load_sound(fb)
                    if snd:
                        break
            self.tracks[name] = snd
        self.channels = [pygame.mixer.Channel(0), pygame.mixer.Channel(1)] if AUDIO_OK else []
        self.cur = 0
        self.current_track = None
        self.set_levels(music_level, sfx_level)

    def play(self, name):
        snd = self.sfx.get(name)
        if snd and not self.muted:
            snd.play()

    def play_music(self, name, fade_ms=1000, volume=None):
        if not AUDIO_OK or name == self.current_track:
            return
        self.current_track = name
        old = self.channels[self.cur]
        old.fadeout(fade_ms)
        snd = self.tracks.get(name)
        if snd is None:
            return
        self.cur = 1 - self.cur
        ch = self.channels[self.cur]
        snd.set_volume(self._vol(volume))
        ch.play(snd, loops=-1, fade_ms=fade_ms)

    def stop_music(self, fade_ms=600):
        if not AUDIO_OK:
            return
        self.current_track = None
        for ch in self.channels:
            ch.fadeout(fade_ms)

    def _vol(self, volume=None):
        return 0.0 if self.muted else (self.music_volume if volume is None else volume)

    def set_music_volume(self, volume=None):
        if not AUDIO_OK:
            return
        snd = self.tracks.get(self.current_track)
        if snd:
            snd.set_volume(self._vol(volume))

    def set_levels(self, music, sfx):
        """Уровни громкости 0..10 (из настроек)."""
        self.music_level, self.sfx_level = music, sfx
        self.music_volume = music / 10.0 * 0.8
        for snd in self.sfx.values():
            if snd:
                snd.set_volume(sfx / 10.0)
        self.set_music_volume()

    def toggle_mute(self):
        self.muted = not self.muted
        self.set_music_volume()


# ----------------------------------------------------------------------------
# ФОН
# ----------------------------------------------------------------------------
class Background:
    """Параллакс-фон. Для каждой зоны — свои слои: луга, горы, облака, космос, солнце."""

    SKY_STOPS = [
        (0, (110, 198, 255), (210, 244, 255)),
        (1200, (82, 162, 240), (180, 224, 250)),
        (2600, (42, 102, 200), (125, 185, 245)),
        (3900, (14, 20, 52), (38, 58, 120)),
        (5500, (6, 8, 22), (16, 20, 48)),
        (7500, (60, 18, 12), (200, 84, 20)),
    ]

    def __init__(self):
        r = random.Random(5)
        self.stars = []
        for layer, count in enumerate((45, 35, 22)):
            for _ in range(count):
                self.stars.append((r.randint(0, WIDTH), r.randint(0, HEIGHT), layer, r.uniform(0, 6.28)))
        self.clouds_far = [{"x": r.uniform(0, WIDTH), "y": r.uniform(60, 600), "w": r.randint(50, 90), "spd": r.uniform(6, 12)} for _ in range(6)]
        self.clouds_near = [{"x": r.uniform(0, WIDTH), "y": r.uniform(40, 560), "w": r.randint(90, 150), "spd": r.uniform(14, 28)} for _ in range(6)]
        self.birds = [{"x": r.uniform(0, WIDTH), "y": r.uniform(120, 360), "spd": r.uniform(40, 70), "ph": r.uniform(0, 6)} for _ in range(5)]
        self.balloons = [{"x": 90, "meter": 2750, "col": (230, 70, 70)}, {"x": 360, "meter": 3300, "col": (250, 190, 50)}]
        self.asteroids = [{"x": r.randint(10, WIDTH - 40), "meter": 4300 + i * 190, "s": r.randint(14, 30)} for i in range(10)]
        self.planets = [
            {"type": "moon", "x": 340, "meter": 3400, "parallax": 0.35},
            {"type": "mars", "x": 65, "meter": 4400, "parallax": 0.40},
            {"type": "saturn", "x": 285, "meter": 5400, "parallax": 0.45},
            {"type": "neptune", "x": 70, "meter": 6400, "parallax": 0.50},
        ]
        self.embers = []
        self.nebula = self._make_nebula(r)
        self.glow = self._make_glow()
        self.shooting = None
        self.shoot_timer = 3.0

    @staticmethod
    def _make_nebula(r):
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        palette = [(120, 60, 200), (50, 110, 220), (200, 70, 150), (60, 170, 190)]
        for i in range(6):
            cx, cy = r.randint(60, WIDTH - 60), r.randint(110, HEIGHT - 110)
            col = palette[i % len(palette)]
            for rad in range(110, 10, -10):
                a = int(4 + (110 - rad) * 0.55)
                pygame.draw.circle(surf, (col[0], col[1], col[2], a), (cx, cy), rad)
        return surf

    @staticmethod
    def _make_glow():
        surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        for rad in range(520, 20, -20):
            a = int(8 + (520 - rad) * 0.18)
            pygame.draw.circle(surf, (255, 170, 50, min(a, 110)), (WIDTH // 2, -40), rad)
        return surf

    def sky_colors(self, meters):
        stops = self.SKY_STOPS
        for i in range(len(stops) - 1):
            m1, t1, b1 = stops[i]
            m2, t2, b2 = stops[i + 1]
            if m1 <= meters <= m2:
                t = (meters - m1) / (m2 - m1)
                return lerp_color(t1, t2, t), lerp_color(b1, b2, t)
        return stops[-1][1], stops[-1][2]

    def update(self, dt, meters=0):
        for lst in (self.clouds_far, self.clouds_near):
            for c in lst:
                c["x"] += c["spd"] * dt
                if c["x"] > WIDTH + 160:
                    c["x"] = -160
        for b in self.birds:
            b["x"] += b["spd"] * dt
            b["ph"] += dt * 9
            if b["x"] > WIDTH + 30:
                b["x"] = -30
        if meters > 6000 and len(self.embers) < 40 and random.random() < 0.5:
            self.embers.append([random.uniform(0, WIDTH), HEIGHT + 6, random.uniform(20, 60), random.uniform(-15, 15), random.uniform(1, 3)])
        for e in self.embers[:]:
            e[1] -= e[2] * dt
            e[0] += e[3] * dt
            if e[1] < -10:
                self.embers.remove(e)
        # падающая звезда
        if 3200 < meters < 6400:
            self.shoot_timer -= dt
            if self.shoot_timer <= 0 and self.shooting is None:
                self.shooting = [random.randint(100, WIDTH), random.randint(40, 300), 0.0]
                self.shoot_timer = random.uniform(3, 7)
        if self.shooting:
            self.shooting[2] += dt
            if self.shooting[2] > 0.7:
                self.shooting = None

    def _gradient(self, surf, top, bot):
        step = 8
        for y in range(0, HEIGHT, step):
            pygame.draw.rect(surf, lerp_color(top, bot, y / HEIGHT), (0, y, WIDTH, step))

    def draw(self, surf, meters, t, climbed=None):
        if climbed is None:
            climbed = meters * PIXELS_PER_METER
        top, bot = self.sky_colors(meters)
        self._gradient(surf, top, bot)

        # звёзды (3 слоя с разной скоростью)
        if meters > 2800:
            alpha = min(1.0, (meters - 2800) / 1200)
            for sx, sy, layer, ph in self.stars:
                f = (0.015, 0.04, 0.09)[layer]
                y = int((sy + climbed * f) % HEIGHT)
                tw = 0.65 + 0.35 * math.sin(t * 3 + ph)
                b = int(255 * alpha * tw * (0.55 + 0.2 * layer))
                pygame.draw.circle(surf, (b, b, min(255, b + 15)), (sx, y), 1 + (layer == 2))

        # туманность
        if meters > 3300:
            a = int(min(1.0, (meters - 3300) / 800) * 190)
            self.nebula.set_alpha(a)
            ny = int(climbed * 0.03) % HEIGHT
            surf.blit(self.nebula, (0, ny))
            surf.blit(self.nebula, (0, ny - HEIGHT))

        # сияние Солнца и лучи
        if meters > 5800:
            g = min(1.0, (meters - 5800) / 1700)
            self.glow.set_alpha(int(255 * g))
            surf.blit(self.glow, (0, 0))
            rays = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            for i in range(9):
                ang = t * 0.15 + i * (math.pi * 2 / 9)
                p1 = (WIDTH // 2, -40)
                p2 = (WIDTH // 2 + math.cos(ang) * 900, -40 + math.sin(ang) * 900)
                p3 = (WIDTH // 2 + math.cos(ang + 0.13) * 900, -40 + math.sin(ang + 0.13) * 900)
                pygame.draw.polygon(rays, (255, 210, 90, int(34 * g)), [p1, p2, p3])
            surf.blit(rays, (0, 0))

        # планеты
        for p in self.planets:
            sy = HEIGHT * 0.45 - (p["meter"] - meters) * PIXELS_PER_METER * p["parallax"]
            if -160 < sy < HEIGHT + 160:
                surf.blit(planet_sprites[p["type"]], (p["x"], int(sy)))

        # астероиды
        if 4000 < meters < 6600:
            for a in self.asteroids:
                sy = HEIGHT * 0.5 - (a["meter"] - meters) * PIXELS_PER_METER * 0.3
                if -40 < sy < HEIGHT + 40:
                    s = a["s"]
                    pygame.draw.ellipse(surf, (96, 92, 104), (a["x"], int(sy), s, int(s * 0.8)))
                    pygame.draw.ellipse(surf, (70, 66, 78), (a["x"] + s // 4, int(sy) + s // 5, s // 3, s // 4))

        if self.shooting:
            x, y, tm = self.shooting
            k = tm / 0.7
            hx, hy = x - k * 160, y + k * 90
            pygame.draw.line(surf, (255, 255, 255), (hx, hy), (hx + 40, hy - 22), 2)
            pygame.draw.circle(surf, (255, 255, 255), (int(hx), int(hy)), 2)

        # воздушные шары
        if 2300 < meters < 4300:
            for b in self.balloons:
                sy = HEIGHT * 0.45 - (b["meter"] - meters) * PIXELS_PER_METER * 0.28
                if -120 < sy < HEIGHT + 60:
                    bx = int(b["x"] + math.sin(t * 0.6 + b["meter"]) * 10)
                    by = int(sy)
                    pygame.draw.ellipse(surf, b["col"], (bx - 22, by - 30, 44, 54))
                    pygame.draw.ellipse(surf, WHITE, (bx - 7, by - 30, 14, 54), 3)
                    pygame.draw.line(surf, (60, 40, 30), (bx - 12, by + 20), (bx - 7, by + 34), 2)
                    pygame.draw.line(surf, (60, 40, 30), (bx + 12, by + 20), (bx + 7, by + 34), 2)
                    pygame.draw.rect(surf, (140, 90, 50), (bx - 9, by + 34, 18, 12))

        # облака: дальний и ближний слой
        if 350 < meters < 4000:
            if meters < 800:
                ca = int(210 * (meters - 350) / 450)
            elif meters > 3200:
                ca = int(210 * (4000 - meters) / 800)
            else:
                ca = 210
            if ca > 10:
                cs = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                for lst, a_mul, h in ((self.clouds_far, 0.55, 22), (self.clouds_near, 1.0, 34)):
                    for c in lst:
                        cx, cy, cw = int(c["x"]), int(c["y"]), c["w"]
                        col = (255, 255, 255, int(ca * a_mul))
                        pygame.draw.ellipse(cs, col, (cx, cy, cw, h))
                        pygame.draw.ellipse(cs, col, (cx + cw // 6, cy - h // 2, int(cw * 0.62), h))
                        pygame.draw.ellipse(cs, col, (cx + cw // 2, cy - h // 3, int(cw * 0.4), h))
                surf.blit(cs, (0, 0))

        # горы
        if meters < 2600:
            m_off = max(0, (meters - 1100) * 0.5)
            if meters < 800:
                m_off += (800 - meters) * 0.6
            base_y = HEIGHT - 50 + m_off
            if base_y < HEIGHT + 260:
                far = [(0, base_y - 60), (80, base_y - 240), (190, base_y - 120), (300, base_y - 270), (410, base_y - 140), (480, base_y - 210), (480, HEIGHT + 300), (0, HEIGHT + 300)]
                pygame.draw.polygon(surf, (128, 148, 186), far)
                back = [(0, base_y), (70, base_y - 190), (165, base_y - 75), (275, base_y - 230), (390, base_y - 95), (480, base_y - 180), (480, HEIGHT + 300), (0, HEIGHT + 300)]
                pygame.draw.polygon(surf, (92, 114, 148), back)
                front = [(0, base_y + 30), (110, base_y - 150), (220, base_y - 40), (340, base_y - 175), (480, base_y - 30), (480, HEIGHT + 300), (0, HEIGHT + 300)]
                pygame.draw.polygon(surf, (66, 86, 118), front)
                for px, py in ((110, base_y - 150), (340, base_y - 175)):
                    pygame.draw.polygon(surf, (240, 248, 255), [(px, py), (px - 24, py + 42), (px + 2, py + 50), (px + 22, py + 42)])
                fog = pygame.Surface((WIDTH, 50), pygame.SRCALPHA)
                fog.fill((235, 245, 255, 70))
                surf.blit(fog, (0, int(base_y - 30)))

        # луга, деревья, птицы
        if meters < 1100:
            hill_y = HEIGHT - 75 + meters * 0.75
            if hill_y < HEIGHT + 200:
                pygame.draw.ellipse(surf, (82, 184, 86), (-70, int(hill_y), 340, 170))
                pygame.draw.ellipse(surf, (64, 166, 72), (190, int(hill_y + 15), 360, 170))
                pygame.draw.rect(surf, (52, 146, 62), (0, int(hill_y + 65), WIDTH, 250))
                for tx, ty in ((38, 28), (92, 42), (352, 36), (420, 26), (452, 48)):
                    y0 = int(hill_y + ty)
                    pygame.draw.rect(surf, (96, 64, 40), (tx - 3, y0 + 18, 6, 12))
                    pygame.draw.polygon(surf, (30, 110, 56), [(tx, y0 - 8), (tx - 15, y0 + 20), (tx + 15, y0 + 20)])
                    pygame.draw.polygon(surf, (40, 130, 66), [(tx, y0 - 20), (tx - 11, y0 + 4), (tx + 11, y0 + 4)])
            if meters < 900:
                for b in self.birds:
                    by = b["y"] + meters * 0.4
                    wing = math.sin(b["ph"]) * 5
                    pygame.draw.lines(surf, (40, 50, 70), False, [(b["x"] - 8, by - wing), (b["x"], by), (b["x"] + 8, by - wing)], 2)

        # искры у Солнца
        for e in self.embers:
            pygame.draw.circle(surf, (255, 190, 80), (int(e[0]), int(e[1])), int(e[4]))


# ----------------------------------------------------------------------------
# ЧАСТИЦЫ И ВСПЛЫВАЮЩИЙ ТЕКСТ
# ----------------------------------------------------------------------------
class Particles:
    def __init__(self):
        self.items = []  # [x, y, vx, vy, life, maxlife, color, size, gravity]

    def burst(self, x, y, color, n=10, speed=200, life=0.5, size=3, gravity=500, up=False):
        for _ in range(n):
            ang = random.uniform(0, math.tau) if not up else random.uniform(math.pi * 1.1, math.pi * 1.9)
            sp = random.uniform(speed * 0.35, speed)
            lf = random.uniform(life * 0.6, life)
            self.items.append([x, y, math.cos(ang) * sp, math.sin(ang) * sp, lf, lf, color, size, gravity])

    def trail(self, x, y, color, size=3, life=0.3):
        self.items.append([x + random.uniform(-4, 4), y, random.uniform(-30, 30), random.uniform(40, 120), life, life, color, size, 0])

    def scroll(self, s):
        for p in self.items:
            p[1] += s

    def update(self, dt):
        for p in self.items[:]:
            p[4] -= dt
            if p[4] <= 0:
                self.items.remove(p)
                continue
            p[3] += p[8] * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt

    def draw(self, surf):
        for x, y, _vx, _vy, life, maxlife, col, size, _g in self.items:
            s = max(1, int(size * life / maxlife + 0.5))
            pygame.draw.rect(surf, col, (int(x), int(y), s, s))


class FloatTexts:
    def __init__(self):
        self.items = []  # [surface, x, y, life]

    def add(self, text, x, y, color=YELLOW):
        surf = font_small.render(text, True, color)
        self.items.append([surf, x - surf.get_width() / 2, y, 1.0])

    def scroll(self, s):
        for it in self.items:
            it[2] += s

    def update(self, dt):
        for it in self.items[:]:
            it[3] -= dt
            it[2] -= 40 * dt
            if it[3] <= 0:
                self.items.remove(it)

    def draw(self, surf):
        for s, x, y, life in self.items:
            s.set_alpha(int(255 * min(1.0, life * 2)))
            surf.blit(s, (int(x), int(y)))


# ----------------------------------------------------------------------------
# ИГРОВЫЕ ОБЪЕКТЫ
# ----------------------------------------------------------------------------
class Platform:
    def __init__(self, x, y, ptype="normal", is_space=False, width=PLAT_W):
        self.rect = pygame.Rect(int(x), int(y), width, PLAT_H)
        self.fx = float(x)
        self.type = ptype
        self.is_space = is_space
        self.vx = random.choice([-115.0, 115.0]) if ptype == "moving" else 0.0
        self.dx = 0
        self.crumble_t = None   # таймер до разрушения
        self.fall = False
        self.fade_t = None      # таймер исчезновения облака
        self.gone = False

    def solid(self):
        return not (self.gone or self.fall)

    def on_land(self):
        if self.type == "crumble" and self.crumble_t is None:
            self.crumble_t = 0.32
        if self.type == "cloud" and self.fade_t is None:
            self.fade_t = 1.0

    def update(self, dt):
        self.dx = 0
        if self.type == "moving":
            old = self.rect.x
            self.fx += self.vx * dt
            if self.fx <= 10:
                self.fx = 10.0
                self.vx = abs(self.vx)
            elif self.fx + self.rect.width >= WIDTH - 10:
                self.fx = WIDTH - 10.0 - self.rect.width
                self.vx = -abs(self.vx)
            self.rect.x = int(self.fx)
            self.dx = self.rect.x - old
        if self.crumble_t is not None and not self.fall:
            self.crumble_t -= dt
            if self.crumble_t <= 0:
                self.fall = True
        if self.fall:
            self.rect.y += int(300 * dt) + 1
        if self.fade_t is not None and not self.gone:
            self.fade_t -= dt
            if self.fade_t <= 0:
                self.gone = True

    def scroll(self, s):
        self.rect.y += s

    def draw(self, surf):
        if self.gone:
            return
        spr = plat_sprite(self.type, self.is_space, self.rect.width)
        pos = self.rect.topleft
        if self.crumble_t is not None and not self.fall:
            pos = (pos[0] + random.randint(-2, 2), pos[1])
        if self.type == "cloud" and self.fade_t is not None:
            spr = spr.copy()
            spr.set_alpha(int(255 * max(0.0, self.fade_t)))
        surf.blit(spr, pos)


class Pickup:
    """Монета (1) или кристалл (5 монет + 25 очков)."""

    def __init__(self, x, y, kind="coin"):
        self.kind = kind
        size = 26 if kind == "coin" else 28
        self.rect = pygame.Rect(int(x), int(y), size, size)
        self.fx, self.fy = float(x), float(y)
        self.anim = random.uniform(0, 4)

    def update(self, dt):
        self.anim = (self.anim + dt * 9) % 4

    def scroll(self, s):
        self.fy += s
        self.rect.y = int(self.fy)

    def pull_to(self, tx, ty, dt, speed=560.0):
        dx, dy = tx - self.rect.centerx, ty - self.rect.centery
        d = math.hypot(dx, dy) or 1.0
        self.fx += dx / d * speed * dt
        self.fy += dy / d * speed * dt
        self.rect.topleft = (int(self.fx), int(self.fy))

    def draw(self, surf):
        frames = coin_frames if self.kind == "coin" else gem_frames
        surf.blit(frames[int(self.anim) % 4], self.rect.topleft)


class Powerup:
    SIZES = {"shield": (30, 30), "jetpack": (34, 42), "magnet": None, "star": (30, 30), "heart": (30, 26)}

    def __init__(self, x, y, kind):
        self.kind = kind
        if kind == "magnet":
            w, h = magnet_img.get_size()
        else:
            w, h = self.SIZES[kind]
        self.rect = pygame.Rect(int(x), int(y), w, h)
        self.bob = random.uniform(0, 6.28)

    def update(self, dt):
        self.bob += dt * 4

    def scroll(self, s):
        self.rect.y += s

    def draw(self, surf):
        dy = int(math.sin(self.bob) * 4)
        img = {"shield": shield_img, "jetpack": jetpack_img, "magnet": magnet_img, "star": star_img, "heart": heart_img}[self.kind]
        surf.blit(img, (self.rect.x, self.rect.y + dy))


class Hazard:
    """Базовый класс опасностей. hit_rects() возвращает смертельные прямоугольники."""

    kind = "hazard"
    stompable = False        # можно ли убить прыжком сверху
    pops_on_shield = True    # исчезает ли, когда щит принял удар
    screen_space = False     # не двигается вместе с камерой (метеоры)

    def __init__(self, x, y, w, h):
        self.rect = pygame.Rect(int(x), int(y), w, h)
        self.fy = float(y)
        self.fx = float(x)

    def scroll(self, s):
        self.fy += s
        self.rect.y = int(self.fy)

    def hit_rects(self):
        return [self.rect.inflate(-10, -8)]

    def update(self, dt, game):
        pass

    def draw(self, surf, t):
        pass

    def offscreen(self):
        return self.rect.top > HEIGHT + 80


class Bat(Hazard):
    kind = "bat"
    stompable = True

    def __init__(self, x, y):
        super().__init__(x, y, 46, 30)
        self.vx = random.choice([-140.0, 140.0])
        self.anim = random.uniform(0, 2)
        self.ph = random.uniform(0, 6.28)

    def update(self, dt, game):
        self.anim = (self.anim + dt * 8) % 2
        self.ph += dt * 3
        self.fx += self.vx * dt
        if self.fx <= 8:
            self.fx, self.vx = 8.0, abs(self.vx)
        elif self.fx + self.rect.width >= WIDTH - 8:
            self.fx, self.vx = WIDTH - 8.0 - self.rect.width, -abs(self.vx)
        self.rect.x = int(self.fx)
        self.rect.y = int(self.fy + math.sin(self.ph) * 9)

    def draw(self, surf, t):
        frame = bat_frames[int(self.anim) % 2]
        if self.vx < 0:
            frame = pygame.transform.flip(frame, True, False)
        surf.blit(frame, self.rect.topleft)


class Bee(Hazard):
    """Пчела: летит волной. Её можно сбить прыжком сверху или рывком."""

    kind = "bee"
    stompable = True

    def __init__(self, x, y):
        super().__init__(x, y, 40, 30)
        self.vx = random.choice([-95.0, 95.0])
        self.anim = random.uniform(0, 2)
        self.ph = random.uniform(0, 6.28)

    def update(self, dt, game):
        self.anim = (self.anim + dt * 14) % 2
        self.ph += dt * 2.6
        self.fx += self.vx * dt
        if self.fx <= 6:
            self.fx, self.vx = 6.0, abs(self.vx)
        elif self.fx + self.rect.width >= WIDTH - 6:
            self.fx, self.vx = WIDTH - 6.0 - self.rect.width, -abs(self.vx)
        self.rect.x = int(self.fx)
        self.rect.y = int(self.fy + math.sin(self.ph) * 38)

    def draw(self, surf, t):
        frame = bee_frames[int(self.anim) % 2]
        if self.vx < 0:
            frame = pygame.transform.flip(frame, True, False)
        surf.blit(frame, frame.get_rect(center=self.rect.center))


class Spike(Hazard):
    kind = "spike"

    def __init__(self, x, y):
        super().__init__(x, y, 44, 22)

    def hit_rects(self):
        return [self.rect.inflate(-12, -8)]

    def draw(self, surf, t):
        surf.blit(spike_img, self.rect.topleft)


class Saw(Hazard):
    """Пила на рельсе: ездит поперёк всего экрана. Прыгать на неё нельзя."""

    kind = "saw"
    pops_on_shield = False

    def __init__(self, y, speed):
        super().__init__(random.randint(20, WIDTH - 60), y, 34, 34)
        self.vx = random.choice([-1, 1]) * speed
        self.angle = 0.0

    def update(self, dt, game):
        self.angle += dt * 12
        self.fx += self.vx * dt
        if self.fx <= 6:
            self.fx, self.vx = 6.0, abs(self.vx)
        elif self.fx + 34 >= WIDTH - 6:
            self.fx, self.vx = WIDTH - 40.0, -abs(self.vx)
        self.rect.x = int(self.fx)

    def hit_rects(self):
        return [self.rect.inflate(-8, -8)]

    def draw(self, surf, t):
        cy = self.rect.centery
        pygame.draw.line(surf, (70, 78, 104), (0, cy), (WIDTH, cy), 3)
        for x in range(8, WIDTH, 40):
            pygame.draw.circle(surf, (110, 120, 150), (x, cy), 3)
        frame = saw_frames[int(self.angle * 2) % 12]
        surf.blit(frame, frame.get_rect(center=self.rect.center))


class Ghost(Hazard):
    """Призрак мерцает: опасен только когда становится плотным (почти непрозрачным)."""

    kind = "ghost"

    def __init__(self, x, y):
        super().__init__(x, y, 40, 46)
        self.ph = random.uniform(0, 6.28)
        self.anim = 0.0
        self.alpha_cache = {}

    def solid(self):
        return (math.sin(self.ph) * 0.5 + 0.5) > 0.5

    def update(self, dt, game):
        self.ph += dt * 2.4
        self.anim = (self.anim + dt * 3) % 2
        if abs(game.player.rect.centery - self.rect.centery) < 360:
            d = game.player.rect.centerx - self.rect.centerx
            self.fx += max(-1, min(1, d / 40.0)) * 40 * dt
        self.fx = max(4.0, min(WIDTH - 44.0, self.fx))
        self.rect.x = int(self.fx)
        self.rect.y = int(self.fy + math.sin(self.ph * 1.5) * 12)

    def hit_rects(self):
        return [self.rect.inflate(-14, -12)] if self.solid() else []

    def draw(self, surf, t):
        a = (math.sin(self.ph) * 0.5 + 0.5)
        level = int(60 + a * 195) // 20 * 20
        key = (int(self.anim) % 2, level)
        if key not in self.alpha_cache:
            spr = ghost_frames[key[0]].copy()
            spr.set_alpha(level)
            self.alpha_cache[key] = spr
        surf.blit(self.alpha_cache[key], self.rect.topleft)
        if self.solid():
            pygame.draw.circle(surf, (190, 120, 255), (self.rect.centerx, self.rect.top - 6), 3)


class Ufo(Hazard):
    """НЛО: летает, затем останавливается, мигает предупреждением и бьёт лучом вниз."""

    kind = "ufo"
    pops_on_shield = False
    IDLE, CHARGE, FIRE = 0, 1, 2

    def __init__(self, x, y):
        super().__init__(x, y, 66, 30)
        self.vx = random.choice([-70.0, 70.0])
        self.state = self.IDLE
        self.timer = random.uniform(1.4, 2.6)
        self.anim = 0.0

    def update(self, dt, game):
        self.anim = (self.anim + dt * 4) % 2
        self.timer -= dt
        on_screen = 20 < self.rect.top < HEIGHT - 260
        if self.state == self.IDLE:
            self.fx += self.vx * dt
            if self.fx <= 6:
                self.fx, self.vx = 6.0, abs(self.vx)
            elif self.fx + 66 >= WIDTH - 6:
                self.fx, self.vx = WIDTH - 72.0, -abs(self.vx)
            self.rect.x = int(self.fx)
            if self.timer <= 0 and on_screen:
                self.state, self.timer = self.CHARGE, 1.2
                game.audio.play("warn")
            elif self.timer <= 0:
                self.timer = 0.3
        elif self.state == self.CHARGE and self.timer <= 0:
            self.state, self.timer = self.FIRE, 0.45
            game.audio.play("laser")
            game.shake_time, game.shake_mag = 0.2, 3
        elif self.state == self.FIRE and self.timer <= 0:
            self.state, self.timer = self.IDLE, random.uniform(2.0, 3.2)

    def beam_rect(self):
        top = self.rect.bottom - 4
        return pygame.Rect(self.rect.centerx - 11, top, 22, max(0, HEIGHT - top))

    def hit_rects(self):
        rects = [self.rect.inflate(-16, -14)]
        if self.state == self.FIRE:
            rects.append(self.beam_rect())
        return rects

    def draw(self, surf, t):
        b = self.beam_rect()
        if self.state == self.CHARGE:
            if int(self.timer * 14) % 2 == 0:
                g = pygame.Surface((6, b.height), pygame.SRCALPHA)
                g.fill((255, 80, 90, 110))
                surf.blit(g, (self.rect.centerx - 3, b.top))
            pygame.draw.circle(surf, (255, 90, 90), (self.rect.centerx, self.rect.bottom), 6)
        elif self.state == self.FIRE:
            g = pygame.Surface((b.width, b.height), pygame.SRCALPHA)
            g.fill((255, 70, 90, 120))
            pygame.draw.rect(g, (255, 210, 220, 230), (b.width // 2 - 4, 0, 8, b.height))
            surf.blit(g, b.topleft)
        surf.blit(ufo_frames[int(self.anim) % 2], self.rect.topleft)


class Meteor(Hazard):
    """Метеорит: сначала на краю появляется предупреждение «!», потом он падает по диагонали."""

    kind = "meteor"
    screen_space = True

    def __init__(self, speed):
        x = random.randint(30, WIDTH - 30)
        super().__init__(x - 14, -60, 28, 40)
        self.warn = 1.2
        self.x = float(x)
        self.y = -40.0
        self.vx = random.uniform(-150, 150)
        self.vy = speed
        self.launched = False

    def update(self, dt, game):
        if self.warn > 0:
            self.warn -= dt
            if self.warn <= 0:
                self.launched = True
                game.audio.play("meteor")
            return
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.rect.center = (int(self.x), int(self.y))

    def hit_rects(self):
        return [self.rect.inflate(-6, -8)] if self.launched else []

    def offscreen(self):
        return self.launched and (self.y > HEIGHT + 80 or self.x < -80 or self.x > WIDTH + 80)

    def scroll(self, s):
        pass

    def draw(self, surf, t):
        if not self.launched:
            if int(self.warn * 10) % 2 == 0:
                pygame.draw.polygon(surf, RED, [(self.x, 14), (self.x - 14, 40), (self.x + 14, 40)])
                pygame.draw.polygon(surf, YELLOW, [(self.x, 20), (self.x - 9, 37), (self.x + 9, 37)])
                ex = font_small.render("!", True, BLACK)
                surf.blit(ex, (self.x - ex.get_width() // 2, 21))
            return
        ang = math.degrees(math.atan2(self.vx, self.vy))
        spr = pygame.transform.rotate(meteor_img, ang)
        surf.blit(spr, spr.get_rect(center=(int(self.x), int(self.y))))


class Player:
    def __init__(self):
        self.rect = pygame.Rect(WIDTH // 2 - 23, HEIGHT - 110, 46, 52)
        self.fx, self.fy = float(self.rect.x), float(self.rect.y)
        self.vx = 0.0
        self.vy = JUMP_V
        self.facing_right = True
        self.anim = 0.0
        self.shield = False
        self.jetpack_timer = 0.0
        self.magnet_timer = 0.0
        self.invuln = 0.0
        self.grounded = False
        self.platform = None
        self.coyote = 0.0
        self.jump_buffer = 0.0
        self.air_jumps = 1
        self.on_ice = False
        self.prev_bottom = self.rect.bottom
        self.combo = 0
        self.can_cut = False   # можно ли обрезать прыжок отпусканием клавиши
        self.hearts = START_HEARTS
        self.star_timer = 0.0
        self.max_air = 1   # сколько прыжков можно сделать в воздухе (растёт в магазине)

    def set_y(self, y):
        self.rect.y = int(y)
        self.fy = float(y)

    def jump(self):
        """Возвращает 'ground' / 'air' / None."""
        if self.jetpack_timer > 0:
            return None
        if self.grounded or self.coyote > 0:
            self.vy = JUMP_V
            self.grounded = False
            self.coyote = 0.0
            self.platform = None
            self.can_cut = True
            return "ground"
        if self.air_jumps > 0:
            self.vy = DOUBLE_JUMP_V
            self.air_jumps -= 1
            self.can_cut = True
            return "air"
        self.jump_buffer = JUMP_BUFFER
        return None

    def cut_jump(self):
        if self.can_cut and self.vy < -300 and self.jetpack_timer <= 0:
            self.vy *= 0.55
        self.can_cut = False

    def update(self, dt, keys):
        move = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            move -= 1
            self.facing_right = False
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            move += 1
            self.facing_right = True

        accel = 3.2 if (self.grounded and self.on_ice) else 16.0
        self.vx += (move * MOVE_SPEED - self.vx) * min(1.0, dt * accel)
        self.fx += self.vx * dt
        if self.fx + self.rect.width < 0:
            self.fx = float(WIDTH)
        elif self.fx > WIDTH:
            self.fx = float(-self.rect.width)
        self.rect.x = int(self.fx)

        self.invuln = max(0.0, self.invuln - dt)
        self.magnet_timer = max(0.0, self.magnet_timer - dt)
        self.star_timer = max(0.0, self.star_timer - dt)
        self.jump_buffer = max(0.0, self.jump_buffer - dt)
        self.prev_bottom = self.rect.bottom

        if self.jetpack_timer > 0:
            self.jetpack_timer -= dt
            self.vy = -1050.0
            self.grounded = False
            if self.jetpack_timer <= 0:
                # конец полёта: плавный выход + несколько секунд неуязвимости
                self.invuln = max(self.invuln, JETPACK_AFTER_INVULN)
                self.vy = -620.0
        else:
            self.vy = min(MAX_FALL, self.vy + GRAVITY * dt)

        self.fy += self.vy * dt
        self.rect.y = int(round(self.fy))

        if self.grounded:
            self.coyote = COYOTE_TIME
        else:
            self.coyote = max(0.0, self.coyote - dt)

        if abs(self.vx) > 30:
            self.anim = (self.anim + dt * 10) % 4
        else:
            self.anim = 0

    def draw(self, surf):
        if 0 < self.invuln < 0.8 and int(self.invuln * 16) % 2 == 0:
            return  # мигание перед концом неуязвимости
        if self.jetpack_timer > 0:
            img = img_jump
            fh = random.randint(18, 34)
            cx, bt = self.rect.centerx, self.rect.bottom
            pygame.draw.polygon(surf, (255, 140, 30), [(cx - 10, bt), (cx + 10, bt), (cx, bt + fh)])
            pygame.draw.polygon(surf, (255, 240, 110), [(cx - 5, bt), (cx + 5, bt), (cx, bt + fh // 2)])
        elif self.vy < -60:
            img = img_jump
        elif self.vy > 120:
            img = img_fall
        elif abs(self.vx) > 40:
            img = img_run[int(self.anim) % 4]
        else:
            img = img_idle
        if not self.facing_right:
            img = pygame.transform.flip(img, True, False)
        surf.blit(img, self.rect.topleft)
        if self.shield:
            pygame.draw.circle(surf, CYAN, self.rect.center, 34, 3)
        if self.invuln > 0.8 or (self.invuln > 0 and self.jetpack_timer > 0):
            pygame.draw.circle(surf, (190, 235, 255), self.rect.center, 31, 1)
        if self.star_timer > 0:
            hue = int(self.star_timer * 12) % 3
            col = ((255, 215, 60), (255, 120, 200), (120, 230, 255))[hue]
            pygame.draw.circle(surf, col, self.rect.center, 36, 3)
        if self.magnet_timer > 0:
            r = 40 + int(math.sin(self.magnet_timer * 8) * 4)
            pygame.draw.circle(surf, (255, 110, 110), self.rect.center, r, 1)


# ----------------------------------------------------------------------------
# ИНТЕРФЕЙС
# ----------------------------------------------------------------------------
def draw_panel(surf, rect, border_col=WHITE):
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, DARK_PANEL, (0, 0, rect.width, rect.height), border_radius=12)
    pygame.draw.rect(panel, border_col, (0, 0, rect.width, rect.height), width=2, border_radius=12)
    surf.blit(panel, rect.topleft)


def draw_text(surf, font, text, color, x, y, center=True):
    img = font.render(text, True, color)
    surf.blit(img, (x - img.get_width() // 2 if center else x, y))
    return img


# ----------------------------------------------------------------------------
# ИГРА
# ----------------------------------------------------------------------------
def wrap_text(font, text, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.size(test)[0] <= width:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_icon(img, size):
    w, h = img.get_size()
    k = min(size / w, size / h)
    return pygame.transform.scale(img, (max(1, int(w * k)), max(1, int(h * k))))


def draw_button(surf, rect, label, selected, font=None, color=WHITE):
    font = font or font_big
    fill = (62, 86, 142) if selected else (34, 44, 74)
    border = GOLD if selected else (96, 118, 170)
    pygame.draw.rect(surf, fill, rect, border_radius=12)
    pygame.draw.rect(surf, border, rect, width=3 if selected else 2, border_radius=12)
    img = font.render(label, True, color)
    surf.blit(img, (rect.centerx - img.get_width() // 2, rect.centery - img.get_height() // 2))


# Улучшения магазина: (ключ в save, название, значок, цены по уровням, как показать значение на уровне l)
SHOP_ITEMS = [
    ("up_jumps", "Прыжки в воздухе", fit_icon(img_jump, 40), [40, 120], lambda l: f"{1 + l} в воздухе"),
    ("up_hearts", "Запас сердец", fit_icon(heart_img, 40), [60, 160], lambda l: f"{START_HEARTS + l} в начале забега"),
    ("up_jetpack", "Ракета", fit_icon(jetpack_img, 40), [30, 70, 130], lambda l: f"полёт {JETPACK_TIME + 0.7 * l:.1f} с"),
    ("up_magnet", "Магнит", fit_icon(magnet_img, 40), [30, 70, 120], lambda l: f"работает {7 + 2.5 * l:.1f} с"),
    ("up_star", "Звезда", fit_icon(star_img, 40), [40, 90, 150], lambda l: f"работает {STAR_TIME + 1.5 * l:.1f} с"),
    ("up_shield", "Щит на старте", fit_icon(shield_img, 40), [100], lambda l: "есть" if l else "нет"),
]

HOW_TO_PLAY = [
    "Поднимайся по платформам к Солнцу — до 7500 м. По пути сменятся пять зон: луга, горы, небо, космос и орбита Солнца.",
    "Прыгай на мышей и пчёл сверху — так их можно сбить. Остальные враги опасны: шипы, пилы, призраки, НЛО (смотри на луч) и метеориты (смотри на «!»).",
    "Платформы: пружина и ускоритель подбрасывают высоко, лёд скользит, ломающаяся и облачная исчезают после шага.",
    "Бонусы: щит гасит один удар, ракета даёт полёт и неуязвимость ещё на 3 секунды после него, магнит тянет монеты, звезда сбивает врагов, сердце — это жизнь.",
    "Сердец несколько: удар или падение отнимает одно. Монеты и кристаллы копи и трать на улучшения в магазине.",
]

CONTROLS = [
    ("A / D или стрелки", "движение влево и вправо (за край экрана можно пройти насквозь)"),
    ("W / Вверх / Пробел", "прыжок; в воздухе — ещё прыжок. Отпусти раньше — прыжок ниже"),
    ("P или Esc", "пауза"),
    ("M", "звук вкл/выкл"),
    ("В меню", "стрелки вверх/вниз и Enter, Esc — назад; мышь тоже работает"),
]


class Game:
    def __init__(self):
        self.save = load_save()
        self.audio = Audio(self.save["music_vol"], self.save["sfx_vol"])
        self.state = "MENU"
        self.auto_jump = bool(self.save["auto_jump"])
        self.debug_overlay = DEBUG_OVERLAY_DEFAULT
        self.debug_print = DEBUG_PRINT_DEFAULT
        self.running = True
        self.time = 0.0
        self.world = pygame.Surface((WIDTH, HEIGHT))
        self.bg = Background()
        self.player = Player()
        self.shake_time = 0.0
        self.shake_mag = 0
        self.menu_sel = 0
        self.shop_sel = 0
        self.set_tab = 0
        self.set_sel = 0
        self.msg, self.msg_color, self.msg_timer = "", WHITE, 0.0
        self.buttons = []   # (прямоугольник, действие) — заполняется при отрисовке, нужен для мыши
        self._reset_run_vars()
        self.audio.play_music("menu", 300)

    # ---- запуск забега --------------------------------------------------
    def _reset_run_vars(self):
        self.platforms, self.pickups, self.powerups = [], [], []
        self.hazards = []
        self.particles = Particles()
        self.texts = FloatTexts()
        self.climbed = 0.0
        self.run_coins = 0
        self.run_gems = 0
        self.bonus = 0
        self.stomps = 0
        self.air_jumps_used = 0
        self.best_combo = 0
        self.highest_y = HEIGHT - 60
        self.big_cd = 600.0
        self.sun_rect = pygame.Rect(WIDTH // 2 - 140, -1000, 280, 280)
        self.sun_spawned = False
        self.zone_text, self.zone_timer, self.last_zone = "", 0.0, -1
        self.rank_text, self.rank_timer, self.last_rank = "", 0.0, 0
        self.meteor_timer = 3.0
        self.committed = False
        self.death_reason = ""
        self.new_record = False
        self.won = False

    def reset_game(self):
        self.bg = Background()
        self.player = Player()
        up = self.save   # улучшения из магазина
        self.player.hearts = START_HEARTS + up["up_hearts"]
        self.player.max_air = 1 + up["up_jumps"]
        self.player.air_jumps = self.player.max_air
        self.player.shield = up["up_shield"] > 0
        self._reset_run_vars()
        self.platforms.append(Platform(WIDTH // 2 - PLAT_W // 2, HEIGHT - 55, "normal"))
        y = HEIGHT - 140
        while y > -200:
            x = random.randint(20, WIDTH - 130)
            self.platforms.append(Platform(x, y, "normal"))
            if random.random() < 0.35:
                self.pickups.append(Pickup(x + 42, y - 34))
            y -= random.randint(78, 102)
        self.highest_y = y
        self.last_zone = 0
        self.zone_text, self.zone_timer = ZONES[0][1], 2.6
        self.audio.play_music(ZONES[0][2], 700)

    # ---- свойства -------------------------------------------------------
    @property
    def meters(self):
        return int(self.climbed / PIXELS_PER_METER)

    @property
    def run_total_coins(self):
        return self.run_coins + self.run_gems * 5

    @property
    def score(self):
        return self.meters + self.bonus

    def difficulty(self, meters=None):
        m = self.meters if meters is None else meters
        return min(1.0, m / GOAL_METERS)

    # ---- генерация уровня ----------------------------------------------
    def _platform_type(self, m):
        z = zone_index(m)
        if m < 150:
            table = [("normal", 0.86), ("spring", 0.14)]
        elif z == 0:
            table = [("normal", 0.74), ("spring", 0.12), ("moving", 0.14)]
        elif z == 1:
            table = [("normal", 0.42), ("ice", 0.20), ("moving", 0.15), ("spring", 0.08), ("crumble", 0.15)]
        elif z == 2:
            table = [("normal", 0.28), ("cloud", 0.28), ("moving", 0.16), ("spring", 0.09), ("crumble", 0.10), ("boost", 0.09)]
        elif z == 3:
            table = [("normal", 0.36), ("moving", 0.24), ("boost", 0.12), ("crumble", 0.12), ("spring", 0.08), ("ice", 0.08)]
        else:
            table = [("normal", 0.28), ("moving", 0.30), ("boost", 0.14), ("crumble", 0.16), ("spring", 0.12)]
        r, acc = random.random(), 0.0
        for name, w in table:
            acc += w
            if r < acc:
                return name
        return table[0][0]

    def spawn_above(self, target_y):
        while self.highest_y > target_y:
            px_from_start = self.climbed + (HEIGHT - self.highest_y)
            m = px_from_start / PIXELS_PER_METER
            d = self.difficulty(m)

            if m >= GOAL_METERS:
                if not self.sun_spawned:
                    self.sun_spawned = True
                    self.sun_rect = pygame.Rect(WIDTH // 2 - 140, int(self.highest_y - 230), 280, 280)
                self.highest_y -= 200
                break

            gap = random.randint(78 + int(d * 12), 98 + int(d * 24))
            self.highest_y -= gap
            self.big_cd -= gap
            width = PLAT_W - int(d * 14)
            x = random.randint(16, WIDTH - width - 16)
            ptype = self._platform_type(m)
            plat = Platform(x, self.highest_y, ptype, m >= 3900, width)
            self.platforms.append(plat)
            py = self.highest_y

            if ptype in ("normal", "moving", "ice", "spring", "boost"):
                r = random.random()
                if r < 0.30:
                    self.pickups.append(Pickup(x + width // 2 - 13, py - 34))
                elif r < 0.34:
                    self.pickups.append(Pickup(x + width // 2 - 14, py - 38, "gem"))
                elif r < 0.43:
                    kind = random.choices(["shield", "jetpack", "magnet", "star", "heart"], [0.28, 0.22, 0.22, 0.13, 0.15])[0]
                    ph = self.powerup_height(kind)
                    self.powerups.append(Powerup(x + width // 2 - 15, py - ph - 8, kind))
                elif m > 200 and r < 0.48 + 0.05 * d and ptype == "normal":
                    sx = x + 8 if random.random() < 0.5 else x + width - 52
                    self.hazards.append(Spike(sx, py - 20))
            elif ptype == "crumble" and random.random() < 0.35:
                self.pickups.append(Pickup(x + width // 2 - 13, py - 34))

            # обычные враги (на лугах и в горах чаще летают пчёлы — они проще)
            if m > 150 and random.random() < 0.12 + 0.06 * d:
                if m < 1800 and random.random() < 0.55:
                    self.hazards.append(Bee(random.randint(30, WIDTH - 80), py - 70))
                else:
                    self.hazards.append(Bat(random.randint(30, WIDTH - 80), py - 45))

            # тяжёлые опасности — не чаще, чем раз в ~400 пикселей
            if self.big_cd <= 0:
                choice = None
                if m > 3000 and random.random() < 0.5:
                    choice = "ufo"
                elif m > 1800 and random.random() < 0.5:
                    choice = "ghost"
                elif m > 900:
                    choice = "saw"
                if choice == "saw":
                    self.hazards.append(Saw(py + gap // 2, 130 + d * 70))
                elif choice == "ghost":
                    self.hazards.append(Ghost(random.randint(20, WIDTH - 60), py - 70))
                elif choice == "ufo":
                    self.hazards.append(Ufo(random.randint(20, WIDTH - 90), py - 90))
                if choice:
                    self.big_cd = random.uniform(520, 760) - d * 120

    @staticmethod
    def powerup_height(kind):
        if kind == "magnet":
            return magnet_img.get_height()
        return Powerup.SIZES[kind][1]

    # ---- события --------------------------------------------------------
    JUMP_KEYS = (pygame.K_SPACE, pygame.K_w, pygame.K_UP)

    MENU_ITEMS = [("play", "ИГРАТЬ"), ("shop", "МАГАЗИН"), ("settings", "НАСТРОЙКИ"), ("quit", "ВЫХОД")]
    SET_TABS = ["ОБЩИЕ", "КАК ИГРАТЬ", "УПРАВЛЕНИЕ", "ЗВАНИЯ"]
    UP_KEYS = (pygame.K_UP, pygame.K_w)
    DOWN_KEYS = (pygame.K_DOWN, pygame.K_s)
    LEFT_KEYS = (pygame.K_LEFT, pygame.K_a)
    RIGHT_KEYS = (pygame.K_RIGHT, pygame.K_d)
    OK_KEYS = (pygame.K_RETURN, pygame.K_SPACE)

    def handle_event(self, event):
        t = event.type
        if t == pygame.QUIT:
            self.quit()
            return
        if t == pygame.KEYUP:
            if self.state == "PLAY" and event.key in self.JUMP_KEYS:
                self.player.cut_jump()
            return
        if t == pygame.MOUSEMOTION:
            self.mouse_move(event.pos)
            return
        if t == pygame.MOUSEBUTTONDOWN:
            if getattr(event, "button", 1) == 1:
                self.mouse_click(event.pos)
            return
        if t != pygame.KEYDOWN:
            return
        key = event.key
        if key == pygame.K_m:
            self.audio.toggle_mute()
        elif key == pygame.K_F3:
            self.debug_overlay = not self.debug_overlay
        elif key == pygame.K_F4:
            self.debug_print = not self.debug_print

        st = self.state
        if st == "MENU":
            self.key_menu(key)
        elif st == "SHOP":
            self.key_shop(key)
        elif st == "SETTINGS":
            self.key_settings(key)
        elif st in ("GAMEOVER", "WIN"):
            if key in self.OK_KEYS:
                self.start_game()
            elif key == pygame.K_ESCAPE:
                self.go_menu()
        elif st == "PLAY":
            if key in self.JUMP_KEYS:
                self._after_jump(self.player.jump())
            elif key in (pygame.K_p, pygame.K_ESCAPE):
                self.state = "PAUSE"
                self.audio.play("pause")
                self.audio.set_music_volume(self.audio.music_volume * 0.3)
        elif st == "PAUSE":
            if key in (pygame.K_p, pygame.K_ESCAPE, pygame.K_SPACE, pygame.K_RETURN):
                self.state = "PLAY"
                self.audio.play("pause")
                self.audio.set_music_volume()
            elif key == pygame.K_q:
                self.commit_run()
                self.go_menu()

    # ---- переходы между экранами ---------------------------------------
    def start_game(self):
        self.reset_game()
        self.state = "PLAY"

    def go_menu(self):
        self.state = "MENU"
        self.buttons = []
        self.audio.set_music_volume()
        self.audio.play_music("menu", 600)

    def activate_menu(self, name):
        if name == "play":
            self.start_game()
        elif name == "shop":
            self.state, self.shop_sel, self.msg_timer = "SHOP", 0, 0.0
        elif name == "settings":
            self.state, self.set_tab, self.set_sel = "SETTINGS", 0, 0
        elif name == "quit":
            self.quit()

    # ---- клавиатура ------------------------------------------------------
    def key_menu(self, key):
        n = len(self.MENU_ITEMS)
        if key in self.UP_KEYS:
            self.menu_sel = (self.menu_sel - 1) % n
        elif key in self.DOWN_KEYS:
            self.menu_sel = (self.menu_sel + 1) % n
        elif key in self.OK_KEYS:
            self.activate_menu(self.MENU_ITEMS[self.menu_sel][0])

    def key_shop(self, key):
        n = len(SHOP_ITEMS)
        if key in self.UP_KEYS:
            self.shop_sel = (self.shop_sel - 1) % n
        elif key in self.DOWN_KEYS:
            self.shop_sel = (self.shop_sel + 1) % n
        elif key in self.OK_KEYS:
            self.buy(self.shop_sel)
        elif key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.state = "MENU"

    def key_settings(self, key):
        if key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.state = "MENU"
            return
        if key in (pygame.K_TAB, pygame.K_e):
            self.set_tab, self.set_sel = (self.set_tab + 1) % len(self.SET_TABS), 0
            return
        if key == pygame.K_q:
            self.set_tab, self.set_sel = (self.set_tab - 1) % len(self.SET_TABS), 0
            return
        if self.set_tab == 0:
            if key in self.UP_KEYS:
                self.set_sel = (self.set_sel - 1) % 4
            elif key in self.DOWN_KEYS:
                self.set_sel = (self.set_sel + 1) % 4
            elif key in self.LEFT_KEYS:
                self.adjust(self.set_sel, -1)
            elif key in self.RIGHT_KEYS:
                self.adjust(self.set_sel, 1)
            elif key in self.OK_KEYS:
                self.adjust(self.set_sel, 1)
        else:
            if key in self.LEFT_KEYS:
                self.set_tab = (self.set_tab - 1) % len(self.SET_TABS)
            elif key in self.RIGHT_KEYS:
                self.set_tab = (self.set_tab + 1) % len(self.SET_TABS)

    # ---- мышь --------------------------------------------------------------
    def mouse_move(self, pos):
        if self.state not in ("MENU", "SHOP", "SETTINGS"):
            return
        for rect, act in self.buttons:
            if rect.collidepoint(pos):
                if act[0] == "menu":
                    self.menu_sel = act[1]
                elif act[0] == "shop":
                    self.shop_sel = act[1]
                elif act[0] in ("adj", "toggle"):
                    self.set_sel = act[1]
                break

    def mouse_click(self, pos):
        if self.state not in ("MENU", "SHOP", "SETTINGS"):
            return
        for rect, act in self.buttons:
            if rect.collidepoint(pos):
                self.do_action(act)
                break

    def do_action(self, act):
        kind = act[0]
        if kind == "menu":
            self.menu_sel = act[1]
            self.activate_menu(self.MENU_ITEMS[act[1]][0])
        elif kind == "shop":
            self.shop_sel = act[1]
            self.buy(act[1])
        elif kind == "back":
            self.state = "MENU"
        elif kind == "tab":
            self.set_tab, self.set_sel = act[1], 0
        elif kind == "adj":
            self.set_sel = act[1]
            self.adjust(act[1], act[2])
        elif kind == "toggle":
            self.set_sel = act[1]
            self.adjust(act[1], 1)

    # ---- магазин и настройки -------------------------------------------
    def buy(self, i):
        key, name, _icon, prices, _val = SHOP_ITEMS[i]
        lvl = self.save[key]
        if lvl >= len(prices):
            self.msg, self.msg_color = "Это улучшение уже на максимуме", GREY
        elif self.save["coins"] < prices[lvl]:
            self.msg, self.msg_color = f"Не хватает монет (нужно {prices[lvl]})", RED
        else:
            self.save["coins"] -= prices[lvl]
            self.save[key] = lvl + 1
            write_save(self.save)
            self.msg, self.msg_color = f"Куплено: {name}!", GREEN
            self.audio.play("power")
        self.msg_timer = 2.0

    def adjust(self, row, delta):
        sv = self.save
        if row == 0:
            sv["music_vol"] = max(0, min(10, sv["music_vol"] + delta))
            self.audio.set_levels(sv["music_vol"], sv["sfx_vol"])
        elif row == 1:
            sv["sfx_vol"] = max(0, min(10, sv["sfx_vol"] + delta))
            self.audio.set_levels(sv["music_vol"], sv["sfx_vol"])
            self.audio.play("coin")
        elif row == 2:
            self.auto_jump = not self.auto_jump
            sv["auto_jump"] = int(self.auto_jump)
        elif row == 3:
            self.audio.toggle_mute()
        write_save(sv)

    def _after_jump(self, res):
        p = self.player
        if res == "ground":
            self.audio.play("jump")
            self.particles.burst(p.rect.centerx, p.rect.bottom, (230, 230, 240), 6, 120, 0.3, 3, 200, up=True)
        elif res == "air":
            self.audio.play("djump")
            self.air_jumps_used += 1
            self.particles.burst(p.rect.centerx, p.rect.bottom, CYAN, 10, 160, 0.35, 3, 100)

    def quit(self):
        self.commit_run()
        self.running = False

    # ---- итоги забега ---------------------------------------------------
    def commit_run(self):
        if self.committed or not self.platforms:
            return
        self.committed = True
        s = self.save
        if self.meters > s["best_meters"]:
            s["best_meters"] = self.meters
        if self.score > s["best_score"]:
            s["best_score"] = self.score
            self.new_record = True
        s["coins"] += self.run_total_coins
        if self.won:
            s["wins"] += 1
            s["best_meters"] = max(s["best_meters"], GOAL_METERS)
        write_save(s)

    def die(self, reason):
        if self.state != "PLAY":
            return
        self.death_reason = HAZARD_NAMES.get(reason, "Игра окончена")
        self.state = "GAMEOVER"
        p = self.player
        self.particles.burst(p.rect.centerx, p.rect.centery, WHITE, 24, 320, 0.8, 4, 600)
        self.shake_time, self.shake_mag = 0.4, 7
        self.audio.stop_music(500)
        self.audio.play("hit")
        self.audio.play("gameover")
        self.commit_run()

    def win(self):
        if self.state != "PLAY":
            return
        self.won = True
        self.state = "WIN"
        self.audio.stop_music(500)
        self.audio.play("win")
        self.commit_run()

    def goals(self):
        """Цели забега для экрана итогов: (описание, выполнено)."""
        return [
            ("Подняться на 1000 м", self.meters >= 1000),
            ("Собрать 25 монет за забег", self.run_coins >= 25),
            ("Сбить 5 врагов", self.stomps >= 5),
            ("Сделать 20 двойных прыжков", self.air_jumps_used >= 20),
            ("Достичь Солнца", self.won),
        ]

    # ---- обновление -----------------------------------------------------
    def update(self, dt, keys):
        self.time += dt
        if self.msg_timer > 0:
            self.msg_timer -= dt
        if self.state in ("MENU", "SHOP", "SETTINGS", "GAMEOVER", "WIN"):
            demo = (math.sin(self.time * 0.2) * 0.5 + 0.5) * 7000
            self.bg.update(dt, demo)
            self.particles.update(dt)
        if self.state == "PLAY":
            self.update_play(dt, keys)
        if self.shake_time > 0:
            self.shake_time -= dt

    def update_play(self, dt, keys):
        p = self.player
        self.bg.update(dt, self.meters)

        for pl in self.platforms:
            pl.update(dt)
        if p.grounded and p.platform is not None and p.platform.dx:
            p.fx += p.platform.dx
            p.rect.x = int(p.fx)
        if p.platform is not None and not p.platform.solid():
            p.platform = None

        p.update(dt, keys)

        # удержание прыжка = прыжок сразу после приземления
        if (keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]) and p.grounded:
            self._after_jump(p.jump())

        self.collide_platforms()

        # камера
        camera_line = int(HEIGHT * 0.38)
        if p.rect.y < camera_line:
            shift = camera_line - p.rect.y
            p.set_y(camera_line)
            self.climbed += shift
            self.highest_y += shift
            if self.sun_spawned:
                self.sun_rect.y += shift
            for group in (self.platforms, self.pickups, self.powerups, self.hazards):
                for obj in group:
                    obj.scroll(shift)
            self.particles.scroll(shift)
            self.texts.scroll(shift)

        m = self.meters
        zi = zone_index(m)
        if zi != self.last_zone:
            self.last_zone = zi
            self.zone_text, self.zone_timer = ZONES[zi][1], 2.6
            self.audio.play_music(ZONES[zi][2], 1400)
        self.zone_timer = max(0.0, self.zone_timer - dt)
        self.rank_timer = max(0.0, self.rank_timer - dt)
        ri = rank_index(self.score)
        if ri > self.last_rank:
            self.last_rank = ri
            self.rank_text, self.rank_timer = RANKS[ri][1], 2.8
            self.audio.play("rank")

        self.spawn_above(-150)
        self.spawn_meteors(dt, m)

        self.platforms = [pl for pl in self.platforms if pl.rect.top < HEIGHT + 60 and not pl.gone]
        self.update_items(dt)
        self.update_hazards(dt)

        if p.jetpack_timer > 0:
            self.particles.trail(p.rect.centerx, p.rect.bottom, (255, 170, 60))
        if p.star_timer > 0:
            self.particles.trail(p.rect.centerx, p.rect.centery, random.choice([(255, 215, 60), (255, 120, 200), (120, 230, 255)]), 4, 0.35)
        self.particles.update(dt)
        self.texts.update(dt)

        if self.sun_spawned and p.rect.colliderect(self.sun_rect.inflate(-55, -55)):
            self.win()
            return

        if p.rect.top > HEIGHT:
            if p.shield:
                p.shield = False
                p.rect.bottom = HEIGHT - 6
                p.set_y(p.rect.y)
                p.vy = -980.0
                p.invuln = 1.2
                p.grounded, p.can_cut, p.coyote = False, False, 0.0
                self.audio.play("spring")
                self.particles.burst(p.rect.centerx, HEIGHT - 10, CYAN, 16, 260, 0.5, 3, 200, up=True)
            elif p.hearts > 1:
                p.hearts -= 1
                p.rect.bottom = HEIGHT - 6
                p.set_y(p.rect.y)
                p.vy = -1150.0
                p.invuln = 2.0
                p.grounded, p.can_cut, p.coyote = False, False, 0.0
                self.audio.play("hit")
                self.shake_time, self.shake_mag = 0.2, 4
                self.texts.add("-1 сердце", p.rect.centerx, HEIGHT - 80, RED)
                self.particles.burst(p.rect.centerx, HEIGHT - 10, RED, 16, 260, 0.5, 3, 200, up=True)
            else:
                self.die("fall")

        if self.debug_print:
            print("x =", p.rect.x, "y =", p.rect.y, "vx =", int(p.vx), "vy =", int(p.vy))

    def collide_platforms(self):
        p = self.player
        p.grounded = False
        p.on_ice = False
        p.platform = None if p.vy < 0 else p.platform
        if p.vy < 0 or p.jetpack_timer > 0:
            return
        for pl in self.platforms:
            if not pl.solid():
                continue
            if (
                p.prev_bottom <= pl.rect.top + 12
                and p.rect.bottom >= pl.rect.top
                and p.rect.right > pl.rect.left + 10
                and p.rect.left < pl.rect.right - 10
            ):
                p.rect.bottom = pl.rect.top
                p.set_y(p.rect.y)
                p.grounded = True
                p.platform = pl
                p.air_jumps = p.max_air
                p.combo = 0
                pl.on_land()
                if pl.type == "spring":
                    p.vy, p.grounded, p.can_cut, p.coyote = -1060.0, False, False, 0.0
                    self.audio.play("spring")
                    self.particles.burst(p.rect.centerx, p.rect.bottom, (120, 255, 150), 10, 200, 0.4, 3, 300, up=True)
                elif pl.type == "boost":
                    p.vy, p.grounded, p.can_cut, p.coyote = -1320.0, False, False, 0.0
                    self.audio.play("power")
                    self.particles.burst(p.rect.centerx, p.rect.bottom, (255, 190, 60), 14, 260, 0.5, 3, 200, up=True)
                elif self.auto_jump:
                    p.vy, p.grounded, p.can_cut, p.coyote = -670.0, False, False, 0.0
                    self.audio.play("jump")
                else:
                    p.vy = 0.0
                    p.on_ice = pl.type == "ice"
                if p.jump_buffer > 0 and p.grounded:
                    p.jump_buffer = 0.0
                    self._after_jump(p.jump())
                break

    def update_items(self, dt):
        p = self.player
        for c in self.pickups[:]:
            c.update(dt)
            if p.magnet_timer > 0 and math.hypot(c.rect.centerx - p.rect.centerx, c.rect.centery - p.rect.centery) < 190:
                c.pull_to(p.rect.centerx, p.rect.centery, dt)
            if p.rect.colliderect(c.rect):
                self.pickups.remove(c)
                if c.kind == "coin":
                    self.run_coins += 1
                    self.bonus += 5
                    self.audio.play("coin")
                    self.particles.burst(c.rect.centerx, c.rect.centery, YELLOW, 6, 140, 0.35, 2, 0)
                else:
                    self.run_gems += 1
                    self.bonus += 25
                    self.audio.play("gem")
                    self.texts.add("+25", c.rect.centerx, c.rect.y, CYAN)
                    self.particles.burst(c.rect.centerx, c.rect.centery, CYAN, 12, 200, 0.5, 3, 0)
            elif c.rect.top > HEIGHT + 50:
                self.pickups.remove(c)

        for pw in self.powerups[:]:
            pw.update(dt)
            if p.rect.colliderect(pw.rect):
                self.powerups.remove(pw)
                if pw.kind == "shield":
                    p.shield = True
                elif pw.kind == "jetpack":
                    p.jetpack_timer = JETPACK_TIME + 0.7 * self.save["up_jetpack"]
                    p.invuln = max(p.invuln, 0.3)
                elif pw.kind == "star":
                    p.star_timer = STAR_TIME + 1.5 * self.save["up_star"]
                elif pw.kind == "heart":
                    if p.hearts < MAX_HEARTS:
                        p.hearts += 1
                        self.texts.add("+1 сердце", pw.rect.centerx, pw.rect.y, RED)
                    else:
                        self.bonus += 50
                        self.texts.add("+50", pw.rect.centerx, pw.rect.y, YELLOW)
                else:
                    p.magnet_timer = 7.0 + 2.5 * self.save["up_magnet"]
                self.audio.play({"magnet": "magnet", "star": "star", "heart": "heart"}.get(pw.kind, "power"))
                self.particles.burst(pw.rect.centerx, pw.rect.centery, WHITE, 12, 220, 0.5, 3, 0)
            elif pw.rect.top > HEIGHT + 50:
                self.powerups.remove(pw)

    def spawn_meteors(self, dt, m):
        if m < 4000:
            return
        self.meteor_timer -= dt
        if self.meteor_timer <= 0:
            d = self.difficulty(m)
            self.hazards.append(Meteor(440 + d * 200))
            self.audio.play("warn")
            self.meteor_timer = random.uniform(3.0, 5.0) - d * 1.2

    def update_hazards(self, dt):
        p = self.player
        for h in self.hazards[:]:
            h.update(dt, self)
            if h.offscreen():
                self.hazards.remove(h)
                continue
            hit = False
            hb = p.rect.inflate(-6, -4)
            for r in h.hit_rects():
                if hb.colliderect(r):
                    hit = True
                    break
            if not hit:
                continue
            # звезда сносит врагов
            if p.star_timer > 0 and h.pops_on_shield:
                self.smash(h)
                continue
            stomp_ok = h.stompable and p.vy > 0 and p.rect.bottom <= h.rect.centery + 8 and p.jetpack_timer <= 0
            if stomp_ok:
                self.hazards.remove(h)
                p.vy, p.can_cut, p.coyote = JUMP_V, False, 0.0
                p.air_jumps = p.max_air
                p.combo += 1
                self.stomps += 1
                self.best_combo = max(self.best_combo, p.combo)
                pts = 30 * p.combo
                self.bonus += pts
                self.texts.add(f"+{pts}" + (f" x{p.combo}" if p.combo > 1 else ""), h.rect.centerx, h.rect.y, YELLOW)
                self.particles.burst(h.rect.centerx, h.rect.centery, (170, 90, 210), 14, 240, 0.5, 3, 300)
                self.audio.play("stomp")
            elif p.jetpack_timer > 0 or p.invuln > 0 or p.star_timer > 0:
                continue   # неуязвимость: во время полёта на ракете, после него и со звездой
            elif p.shield:
                p.shield = False
                p.invuln = 1.4
                if h.pops_on_shield:
                    self.hazards.remove(h)
                self.particles.burst(p.rect.centerx, p.rect.centery, CYAN, 18, 280, 0.5, 3, 100)
                self.shake_time, self.shake_mag = 0.15, 3
                self.audio.play("hit")
            elif p.hearts > 1:
                p.hearts -= 1
                p.invuln = 2.2
                p.vy, p.can_cut, p.coyote = -560.0, False, 0.0
                p.grounded = False
                if h.pops_on_shield:
                    self.hazards.remove(h)
                self.texts.add("-1 сердце", p.rect.centerx, p.rect.y - 10, RED)
                self.particles.burst(p.rect.centerx, p.rect.centery, RED, 16, 260, 0.5, 3, 200)
                self.shake_time, self.shake_mag = 0.2, 4
                self.audio.play("hit")
            else:
                self.die(h.kind)
                return

    def smash(self, h):
        """Враг сбит рывком или звездой."""
        self.hazards.remove(h)
        self.stomps += 1
        self.bonus += 20
        self.texts.add("+20", h.rect.centerx, h.rect.y, YELLOW)
        self.particles.burst(h.rect.centerx, h.rect.centery, (255, 200, 90), 14, 260, 0.5, 3, 300)
        self.audio.play("stomp")

    # ---- отрисовка ------------------------------------------------------
    def draw(self):
        if self.state == "MENU":
            self.draw_menu()
        elif self.state == "SHOP":
            self.draw_shop()
        elif self.state == "SETTINGS":
            self.draw_settings()
        elif self.state in ("PLAY", "PAUSE"):
            self.draw_world()
            self.draw_hud()
            if self.state == "PAUSE":
                self.draw_pause()
        elif self.state == "GAMEOVER":
            self.draw_world(show_player=False)
            self.draw_results(False)
        elif self.state == "WIN":
            self.draw_world(show_player=False)
            self.draw_results(True)
        if self.debug_overlay and self.state in ("PLAY", "PAUSE"):
            self.draw_debug()
        pygame.display.flip()

    def draw_world(self, show_player=True):
        w = self.world
        meters = self.meters
        if self.state == "WIN":
            meters = GOAL_METERS
        self.bg.draw(w, meters, self.time, self.climbed)
        if self.sun_spawned:
            glow_r = 148 + int(math.sin(self.time * 4) * 8)
            pygame.draw.circle(w, (255, 210, 60), self.sun_rect.center, glow_r, 4)
            w.blit(sun_goal_img, self.sun_rect.topleft)
            draw_text(w, font_small, "СОЛНЦЕ — ФИНИШ!", BLACK, self.sun_rect.centerx, self.sun_rect.centery - 10)
        for pl in self.platforms:
            pl.draw(w)
        for c in self.pickups:
            c.draw(w)
        for pw in self.powerups:
            pw.draw(w)
        for h in self.hazards:
            h.draw(w, self.time)
        p = self.player
        if self.state == "PLAY" and (p.vy < -900 or p.jetpack_timer > 0):
            for _ in range(16):
                lx, ly = random.randint(0, WIDTH), random.randint(0, HEIGHT)
                pygame.draw.line(w, (235, 245, 255), (lx, ly), (lx, ly + random.randint(30, 80)), 1)
        if show_player:
            self.player.draw(w)
        self.particles.draw(w)
        self.texts.draw(w)
        off = (0, 0)
        if self.shake_time > 0:
            mag = self.shake_mag
            off = (random.randint(-mag, mag), random.randint(-mag, mag))
        screen.fill(BLACK)
        screen.blit(w, off)

    def draw_hud(self):
        m = self.meters
        p = self.player
        draw_panel(screen, pygame.Rect(10, 10, WIDTH - 20, 66), (120, 180, 255))
        draw_text(screen, font_med, f"Высота: {m} / {GOAL_METERS} м", WHITE, 22, 14, False)
        c = font_med.render(f"Монеты: {self.run_total_coins}", True, YELLOW)
        screen.blit(c, (WIDTH - c.get_width() - 22, 14))
        draw_text(screen, font_small, f"Очки: {self.score}", GREEN, 22, 40, False)
        bar_x, bar_y, bar_w, bar_h = 22, 64, WIDTH - 44, 6
        pygame.draw.rect(screen, (40, 48, 72), (bar_x, bar_y, bar_w, bar_h), border_radius=3)
        pygame.draw.rect(screen, GOLD, (bar_x, bar_y, int(bar_w * min(1.0, m / GOAL_METERS)), bar_h), border_radius=3)

        # сердца слева
        for i in range(p.hearts):
            screen.blit(heart_small, (22 + i * 25, 84))
        # активные бонусы справа
        y = 84
        for ok, img, txt, col in (
            (p.shield, shield_img, "ЩИТ", CYAN),
            (p.star_timer > 0, star_img, f"{p.star_timer:.1f}с", GOLD),
            (p.invuln > 0.05 and p.star_timer <= 0, shield_img, f"неуязвим {p.invuln:.1f}с", (190, 235, 255)),
            (p.jetpack_timer > 0, jetpack_img, f"{p.jetpack_timer:.1f}с", YELLOW),
            (p.magnet_timer > 0, magnet_img, f"{p.magnet_timer:.1f}с", (255, 130, 130)),
        ):
            if ok:
                small = pygame.transform.scale(img, (22, 22))
                t = font_small.render(txt, True, col)
                screen.blit(small, (WIDTH - 24 - t.get_width() - 28, y))
                screen.blit(t, (WIDTH - 20 - t.get_width(), y + 2))
                y += 26

        if self.zone_timer > 0:
            draw_panel(screen, pygame.Rect(WIDTH // 2 - 155, 236, 310, 38), GOLD)
            draw_text(screen, font_med, self.zone_text, GOLD, WIDTH // 2, 243)
        if self.rank_timer > 0:
            draw_panel(screen, pygame.Rect(WIDTH // 2 - 165, 284, 330, 44), GREEN)
            draw_text(screen, font_small, "НОВОЕ ЗВАНИЕ!", GREEN, WIDTH // 2, 288)
            draw_text(screen, font_med, self.rank_text, WHITE, WIDTH // 2, 304)

    def draw_pause(self):
        shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        shade.fill((8, 10, 20, 150))
        screen.blit(shade, (0, 0))
        draw_panel(screen, pygame.Rect(60, 250, WIDTH - 120, 170), CYAN)
        draw_text(screen, font_title, "ПАУЗА", CYAN, WIDTH // 2, 266)
        draw_text(screen, font_med, "P / Esc — продолжить", WHITE, WIDTH // 2, 330)
        draw_text(screen, font_med, "Q — выйти в меню", WHITE, WIDTH // 2, 366)

    def draw_debug(self):
        """Задание 3: отладочная информация в левом верхнем углу."""
        p = self.player
        lines = [
            f"x={p.rect.x}  y={p.rect.y}",
            f"vx={p.vx:.0f}  vy={p.vy:.0f}",
            f"FPS: {clock.get_fps():.0f}",
            f"на земле: {int(p.grounded)}  возд.прыжков: {p.air_jumps}",
            f"платформ: {len(self.platforms)}  врагов: {len(self.hazards)}",
            f"метры: {self.meters}  очки: {self.score}",
        ]
        w = max(font_tiny.size(s)[0] for s in lines) + 14
        panel = pygame.Surface((w, 8 + 17 * len(lines)), pygame.SRCALPHA)
        panel.fill((0, 0, 0, 150))
        screen.blit(panel, (8, 110))
        for i, s in enumerate(lines):
            screen.blit(font_tiny.render(s, True, (255, 255, 255)), (14, 114 + i * 17))

    def _demo_bg(self):
        demo = (math.sin(self.time * 0.2) * 0.5 + 0.5) * 7000
        self.bg.draw(screen, demo, self.time)

    def draw_menu(self):
        self._demo_bg()
        self.buttons = []
        draw_text(screen, font_title, "ПУТЬ К СОЛНЦУ", GOLD, WIDTH // 2 + 2, 112)
        draw_text(screen, font_title, "ПУТЬ К СОЛНЦУ", WHITE, WIDTH // 2, 110)
        for i, (_name, label) in enumerate(self.MENU_ITEMS):
            rect = pygame.Rect(100, 230 + i * 70, 280, 56)
            draw_button(screen, rect, label, i == self.menu_sel)
            self.buttons.append((rect, ("menu", i)))
        draw_panel(screen, pygame.Rect(100, 530, 280, 64), (96, 118, 170))
        draw_text(screen, font_small, f"Рекорд: {self.save['best_meters']} м", WHITE, WIDTH // 2, 538)
        draw_text(screen, font_small, f"Монеты: {self.save['coins']}", YELLOW, WIDTH // 2, 562)

    def draw_shop(self):
        self._demo_bg()
        self.buttons = []
        draw_panel(screen, pygame.Rect(14, 24, WIDTH - 28, 672), GOLD)
        draw_text(screen, font_big, "МАГАЗИН", GOLD, WIDTH // 2, 36)
        coin = pygame.transform.scale(coin_frames[0], (24, 24))
        txt = font_med.render(f"{self.save['coins']}", True, YELLOW)
        cx = WIDTH // 2 - (txt.get_width() + 30) // 2
        screen.blit(coin, (cx, 78))
        screen.blit(txt, (cx + 30, 78))
        y = 118
        for i, (key, name, icon, prices, val) in enumerate(SHOP_ITEMS):
            lvl = self.save[key]
            maxed = lvl >= len(prices)
            rect = pygame.Rect(26, y, WIDTH - 52, 72)
            sel = i == self.shop_sel
            pygame.draw.rect(screen, (62, 86, 142) if sel else (30, 40, 68), rect, border_radius=10)
            pygame.draw.rect(screen, GOLD if sel else (80, 100, 150), rect, width=3 if sel else 2, border_radius=10)
            screen.blit(icon, (rect.x + 14 + (40 - icon.get_width()) // 2, rect.centery - icon.get_height() // 2))
            screen.blit(font_med.render(name, True, WHITE), (rect.x + 70, rect.y + 8))
            info = val(lvl) if maxed else f"{val(lvl)}  >  {val(lvl + 1)}"
            screen.blit(font_small.render(info, True, GREY), (rect.x + 70, rect.y + 40))
            # цена или «МАКС» и ячейки уровня
            if maxed:
                t = font_med.render("МАКС", True, GREEN)
                screen.blit(t, (rect.right - 14 - t.get_width(), rect.y + 8))
            else:
                afford = self.save["coins"] >= prices[lvl]
                t = font_med.render(str(prices[lvl]), True, YELLOW if afford else RED)
                screen.blit(t, (rect.right - 14 - t.get_width(), rect.y + 8))
                screen.blit(pygame.transform.scale(coin_frames[0], (20, 20)), (rect.right - 14 - t.get_width() - 24, rect.y + 11))
            for k in range(len(prices)):
                col = GOLD if k < lvl else (60, 70, 100)
                pygame.draw.rect(screen, col, (rect.right - 14 - (len(prices) - k) * 14, rect.y + 46, 11, 11), border_radius=2)
            self.buttons.append((rect, ("shop", i)))
            y += 80
        if self.msg_timer > 0:
            draw_text(screen, font_small, self.msg, self.msg_color, WIDTH // 2, 604)
        back = pygame.Rect(WIDTH // 2 - 80, 636, 160, 40)
        draw_button(screen, back, "НАЗАД", False, font_med)
        self.buttons.append((back, ("back",)))

    def draw_settings(self):
        self._demo_bg()
        self.buttons = []
        draw_panel(screen, pygame.Rect(14, 40, WIDTH - 28, 640), GOLD)
        draw_text(screen, font_big, "НАСТРОЙКИ", GOLD, WIDTH // 2, 52)
        # вкладки
        widths = [font_small.size(t)[0] for t in self.SET_TABS]
        pad = 14
        while sum(widths) + pad * 2 * len(widths) + 6 * (len(widths) - 1) > WIDTH - 52 and pad > 4:
            pad -= 1
        x = 26
        for i, label in enumerate(self.SET_TABS):
            rect = pygame.Rect(x, 104, widths[i] + pad * 2, 34)
            draw_button(screen, rect, label, i == self.set_tab, font_small, GOLD if i == self.set_tab else WHITE)
            self.buttons.append((rect, ("tab", i)))
            x += rect.width + 6
        top = 160
        if self.set_tab == 0:
            self._tab_general(top)
        elif self.set_tab == 1:
            y = top
            for para in HOW_TO_PLAY:
                for line in wrap_text(font_small, para, WIDTH - 80):
                    screen.blit(font_small.render(line, True, WHITE), (36, y))
                    y += 22
                y += 12
        elif self.set_tab == 2:
            y = top
            for keys, action in CONTROLS:
                screen.blit(font_small.render(keys, True, GOLD), (36, y))
                lines = wrap_text(font_small, action, 230)
                for line in lines:
                    screen.blit(font_small.render(line, True, WHITE), (216, y))
                    y += 22
                y += 14
        else:
            self._tab_ranks(top)
        back = pygame.Rect(WIDTH // 2 - 80, 626, 160, 40)
        draw_button(screen, back, "НАЗАД", False, font_med)
        self.buttons.append((back, ("back",)))

    def _tab_general(self, top):
        sv = self.save
        rows = [
            ("Музыка", sv["music_vol"]),
            ("Эффекты", sv["sfx_vol"]),
            ("Автопрыжок", self.auto_jump),
            ("Звук", not self.audio.muted),
        ]
        for i, (label, val) in enumerate(rows):
            y = top + i * 64
            row_rect = pygame.Rect(24, y - 8, WIDTH - 48, 52)
            if i == self.set_sel:
                pygame.draw.rect(screen, (46, 62, 104), row_rect, border_radius=10)
                pygame.draw.rect(screen, GOLD, row_rect, width=2, border_radius=10)
            screen.blit(font_med.render(label, True, WHITE), (38, y + 2))
            if i < 2:
                minus, plus = pygame.Rect(196, y, 34, 34), pygame.Rect(404, y, 34, 34)
                draw_button(screen, minus, "-", False, font_med)
                draw_button(screen, plus, "+", False, font_med)
                for k in range(10):
                    col = GOLD if k < val else (60, 70, 100)
                    pygame.draw.rect(screen, col, (240 + k * 16, y + 4, 12, 26), border_radius=3)
                self.buttons.append((minus, ("adj", i, -1)))
                self.buttons.append((plus, ("adj", i, 1)))
            else:
                btn = pygame.Rect(240, y, 198, 34)
                draw_button(screen, btn, "ВКЛ" if val else "ВЫКЛ", False, font_med, GREEN if val else GREY)
                self.buttons.append((btn, ("toggle", i)))
        draw_text(screen, font_tiny, "Стрелки вверх/вниз — выбор, влево/вправо — изменить", GREY, WIDTH // 2, 430)
        draw_text(screen, font_tiny, "Tab или Q/E — переключить вкладку", GREY, WIDTH // 2, 450)

    def _tab_ranks(self, top):
        best = self.save["best_score"]
        cur = rank_index(best, self.save["wins"] > 0)
        y = top
        for i, (need, name) in enumerate(RANKS):
            got = i <= cur
            col = GOLD if got else GREY
            screen.blit(font_med.render(name, True, col), (38, y))
            label = f"{need} очков" if i < len(RANKS) - 1 else f"{need} очков или победа"
            t = font_small.render(label, True, col)
            screen.blit(t, (WIDTH - 38 - t.get_width(), y + 4))
            y += 40
        y += 8
        for line in wrap_text(font_small, "Очки = метры + 5 за монету + 25 за кристалл + 30 за каждого сбитого врага (больше за комбо).", WIDTH - 80):
            screen.blit(font_small.render(line, True, WHITE), (36, y))
            y += 22

    def draw_results(self, win):
        score = self.score
        ri = rank_index(score, win)
        box = pygame.Rect(30, 90, WIDTH - 60, 560)
        draw_panel(screen, box, GOLD if win else RED)
        if win:
            draw_text(screen, font_title, "ТЫ ДОСТИГ СОЛНЦА!", GOLD, WIDTH // 2, 106)
            sub = f"Покорена высота: {GOAL_METERS} м"
        else:
            draw_text(screen, font_title, "ЗАБЕГ ОКОНЧЕН", RED, WIDTH // 2, 106)
            sub = self.death_reason
        draw_text(screen, font_med, sub, WHITE, WIDTH // 2, 158)
        draw_text(screen, font_med, f"Высота: {self.meters} м   Очки: {score}", WHITE, WIDTH // 2, 196)
        draw_text(screen, font_small, f"Монеты: {self.run_total_coins}   Кристаллы: {self.run_gems}   Сбито врагов: {self.stomps}", YELLOW, WIDTH // 2, 228)
        rec = f"Рекорд: {self.save['best_meters']} м / {self.save['best_score']} очков"
        draw_text(screen, font_small, rec + ("   НОВЫЙ!" if self.new_record else ""), CYAN, WIDTH // 2, 252)

        draw_panel(screen, pygame.Rect(50, 286, WIDTH - 100, 74), GOLD)
        draw_text(screen, font_small, "ТВОЁ ЗВАНИЕ", GREY, WIDTH // 2, 292)
        draw_text(screen, font_big, RANKS[ri][1], GOLD, WIDTH // 2, 312)
        if ri < len(RANKS) - 1:
            need = RANKS[ri + 1][0]
            prev = RANKS[ri][0]
            frac = (score - prev) / max(1, need - prev)
            pygame.draw.rect(screen, (40, 48, 72), (60, 372, WIDTH - 120, 10), border_radius=5)
            pygame.draw.rect(screen, GREEN, (60, 372, int((WIDTH - 120) * max(0, min(1, frac))), 10), border_radius=5)
            draw_text(screen, font_tiny, f"До звания «{RANKS[ri + 1][1]}»: {max(0, need - score)} очков", WHITE, WIDTH // 2, 388)
        else:
            draw_text(screen, font_tiny, "Высшее звание получено!", GREEN, WIDTH // 2, 380)

        draw_text(screen, font_small, "ЦЕЛИ ЗАБЕГА", GREY, WIDTH // 2, 420)
        yy = 446
        for text, done in self.goals():
            col = GREEN if done else GREY
            pygame.draw.circle(screen, col, (62, yy + 9), 7, 0 if done else 2)
            draw_text(screen, font_small, text, col, 80, yy, False)
            yy += 28
        draw_text(screen, font_med, "ПРОБЕЛ — играть снова   Esc — меню", WHITE, WIDTH // 2, 610)


def main():
    game = Game()
    while game.running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        for event in pygame.event.get():
            game.handle_event(event)
        game.update(dt, pygame.key.get_pressed())
        game.draw()
    pygame.quit()


if __name__ == "__main__":
    main()
