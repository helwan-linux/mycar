"""Sprites and small visual helpers.

All images come from the shared Assets cache, so creating a new obstacle or
coin never touches the disk (the original game re-loaded PNGs on every spawn,
which caused stutter).
"""
import math
import random

import pygame

import config
from config import (WIDTH, HEIGHT, LANE_CENTERS, CAR_SIZE, PLAYER_MIN_X,
                    PLAYER_MAX_X, PLAYER_Y, STEER_SPEED, STEER_SMOOTH)


# ---------------------------------------------------------------- Road
class Road:
    def __init__(self, assets):
        self.road = assets.image("Assets/road.png", (WIDTH - 60, HEIGHT), fallback=(60, 60, 66))
        self.bg = assets.image("Assets/bg.png", (WIDTH, HEIGHT), fallback=(225, 190, 110))
        self.y = 0.0
        self.bg_y = 0.0

    def update(self, speed, dt):
        self.y = (self.y + speed * dt) % HEIGHT
        self.bg_y = (self.bg_y + speed * dt) % HEIGHT

    def draw(self, win):
        by = int(self.bg_y)
        win.blit(self.bg, (0, by - HEIGHT))
        win.blit(self.bg, (0, by))
        ry = int(self.y)
        win.blit(self.road, (30, ry - HEIGHT))
        win.blit(self.road, (30, ry))


# ---------------------------------------------------------------- Player
class Player:
    def __init__(self, assets, car_type):
        base = assets.image(f"Assets/cars/{car_type + 1}.png", CAR_SIZE, fallback=(40, 120, 220))
        self.images = {
            0: base,
            1: pygame.transform.rotozoom(base, 6, 1.0),     # nose to the left
            -1: pygame.transform.rotozoom(base, -6, 1.0),   # nose to the right
        }
        self.rect = pygame.Rect(0, PLAYER_Y, CAR_SIZE[0], CAR_SIZE[1])
        self.x = float((WIDTH - CAR_SIZE[0]) // 2)
        self.rect.x = int(self.x)
        self.vx = 0.0
        self.tilt = 0

    @property
    def hitbox(self):
        return self.rect.inflate(-config.PLAYER_HIT_INSET[0], -config.PLAYER_HIT_INSET[1])

    def update(self, dt, steer):
        target = steer * STEER_SPEED
        self.vx += (target - self.vx) * min(1.0, STEER_SMOOTH * dt)
        if abs(self.vx) < 0.02 and steer == 0:
            self.vx = 0.0
        self.x += self.vx * dt
        lo, hi = float(PLAYER_MIN_X), float(PLAYER_MAX_X - CAR_SIZE[0])
        if self.x < lo:
            self.x, self.vx = lo, 0.0
        elif self.x > hi:
            self.x, self.vx = hi, 0.0
        self.rect.x = int(round(self.x))
        self.tilt = 1 if self.vx < -1.4 else (-1 if self.vx > 1.4 else 0)

    def draw(self, win):
        img = self.images[self.tilt]
        win.blit(img, img.get_rect(center=self.rect.center))


# ---------------------------------------------------------------- Obstacles
class Obstacle:
    KINDS = ("car", "barrel", "block")

    def __init__(self, assets, kind, lane, factor=1.0, rng=random):
        self.kind = kind
        self.lane = lane
        self.factor = factor
        if kind == "car":
            idx = rng.randint(1, 8)
            self.image = assets.image(f"Assets/cars/{idx}.png", CAR_SIZE,
                                      flip=(False, True), fallback=(200, 60, 60))
            self.inset = config.OBSTACLE_HIT_INSET
        elif kind == "barrel":
            self.image = assets.image("Assets/barrel.png", (28, 42), fallback=(220, 40, 40))
            self.inset = (8, 10)
        else:
            self.image = assets.image("Assets/roadblock.png", (48, 22), fallback=(230, 230, 230))
            self.inset = (4, 6)
        self.rect = self.image.get_rect()
        jitter = rng.randint(-5, 5) if kind == "barrel" else 0
        self.rect.centerx = LANE_CENTERS[lane] + jitter
        self.rect.bottom = -6
        self.fy = float(self.rect.y)
        self.passed = False
        self.min_gap = 999.0

    @property
    def hitbox(self):
        return self.rect.inflate(-self.inset[0], -self.inset[1])

    def update(self, speed, dt):
        self.fy += speed * self.factor * dt
        self.rect.y = int(self.fy)

    @property
    def gone(self):
        return self.rect.top > HEIGHT + 10

    def draw(self, win):
        win.blit(self.image, self.rect)


# ---------------------------------------------------------------- Pickups
def _heart_surface():
    s = pygame.Surface((28, 26), pygame.SRCALPHA)
    pygame.draw.circle(s, (230, 30, 60), (9, 9), 8)
    pygame.draw.circle(s, (230, 30, 60), (19, 9), 8)
    pygame.draw.polygon(s, (230, 30, 60), [(2, 12), (26, 12), (14, 25)])
    pygame.draw.circle(s, (255, 170, 190), (7, 6), 2)
    return s


def heart_image(assets, small=False):
    key = ("heart_small",) if small else ("heart",)
    img = assets._images.get(key)
    if img is None:
        img = _heart_surface()
        if small:
            img = pygame.transform.smoothscale(img, (16, 15))
        assets._images[key] = img
    return img


class Pickup:
    """coin / rare coin / fuel can / heart."""

    def __init__(self, assets, kind, lane, y):
        self.kind = kind
        self.value = {"coin": 1, "rare": 5}.get(kind, 0)
        self.anim = random.random() * 10
        if kind == "coin":
            self.frames = [assets.image(f"Assets/coins/{i}.png", (26, 26), fallback=(255, 210, 0))
                           for i in range(1, 7)]
        elif kind == "rare":
            self.frames = [assets.tinted(f"Assets/coins/{i}.png", (30, 30), (110, 200, 255))
                           for i in range(1, 7)]
        elif kind == "fuel":
            self.frames = [assets.image("Assets/fuel.png", (30, 30), fallback=(230, 80, 40))]
        else:
            self.frames = [heart_image(assets)]
        self.image = self.frames[0]
        self.rect = self.image.get_rect()
        self.rect.centerx = LANE_CENTERS[lane]
        self.rect.centery = int(y)
        self.fy = float(self.rect.y)
        self.lane = lane

    @property
    def hitbox(self):
        return self.rect.inflate(8, 8)

    def update(self, speed, dt):
        self.fy += speed * dt
        self.rect.y = int(self.fy)
        self.anim += dt
        if len(self.frames) > 1:
            self.image = self.frames[int(self.anim / 5) % len(self.frames)]

    @property
    def gone(self):
        return self.rect.top > HEIGHT + 10

    def draw(self, win):
        win.blit(self.image, self.rect)


# ---------------------------------------------------------------- Scenery
class Tree:
    def __init__(self, assets, side):
        t = random.randint(1, 4)
        self.image = assets.image(f"Assets/trees/{t}.png", fallback=(40, 140, 60))
        self.rect = self.image.get_rect()
        self.rect.x = random.randint(-14, -4) if side == 0 else random.randint(WIDTH - 38, WIDTH - 28)
        self.rect.bottom = -4
        self.fy = float(self.rect.y)

    def update(self, speed, dt):
        self.fy += speed * dt
        self.rect.y = int(self.fy)

    @property
    def gone(self):
        return self.rect.top > HEIGHT + 10

    def draw(self, win):
        win.blit(self.image, self.rect)


# ---------------------------------------------------------------- Police
_glow_cache = {}


def _glow(color, radius):
    key = (color, radius)
    g = _glow_cache.get(key)
    if g is None:
        g = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for r in range(radius, 0, -3):
            a = int(120 * (1 - r / radius) ** 1.4) + 10
            pygame.draw.circle(g, color + (a,), (radius, radius), r)
        _glow_cache[key] = g
    return g


class Pursuer:
    """Police car. Its distance to the player is driven by the heat meter."""

    def __init__(self, assets):
        self.image = assets.image("Assets/police_car.png", (52, 88), fallback=(240, 240, 240))
        self.rect = self.image.get_rect()
        self.hidden_y = HEIGHT + 120
        self.rect.y = self.hidden_y
        self.fy = float(self.hidden_y)
        self.rect.centerx = WIDTH // 2
        self.fx = float(self.rect.x)
        self.t = 0.0

    def update(self, dt, heat, player_rect):
        self.t += dt / 60.0
        top_at_max = player_rect.top + 22
        k = max(0.0, min(1.0, heat / config.HEAT_MAX))
        target_y = self.hidden_y - k * (self.hidden_y - top_at_max)
        self.fy += (target_y - self.fy) * min(1.0, 0.07 * dt)
        self.rect.y = int(self.fy)
        self.fx += (player_rect.x - 2 - self.fx) * min(1.0, 0.06 * dt)
        self.rect.x = int(self.fx)

    @property
    def visible(self):
        return self.rect.top < HEIGHT

    def draw(self, win):
        if not self.visible:
            return
        win.blit(self.image, self.rect)
        red_on = int(self.t * 6) % 2 == 0
        cx, cy = self.rect.centerx, self.rect.y + 40
        win.blit(_glow((255, 40, 40) if red_on else (40, 100, 255), 22),
                 (cx + (-34 if red_on else 12), cy - 22))


# ---------------------------------------------------------------- Effects
class Particles:
    MAX = 240

    def __init__(self):
        self.items = []

    def emit(self, x, y, count, color, speed=2.5, life=0.5, size=3, spread=math.pi * 2,
             direction=0.0, gravity=0.0):
        for _ in range(count):
            if len(self.items) >= self.MAX:
                return
            ang = direction + (random.random() - 0.5) * spread
            sp = speed * (0.4 + random.random() * 0.9)
            self.items.append([x, y, math.cos(ang) * sp, math.sin(ang) * sp,
                               life * (0.6 + random.random() * 0.6), life, color, size, gravity])

    def update(self, dt):
        alive = []
        sec = dt / 60.0
        for p in self.items:
            p[4] -= sec
            if p[4] <= 0:
                continue
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[3] += p[8] * dt
            alive.append(p)
        self.items = alive

    def draw(self, win):
        for x, y, _, _, life, maxlife, color, size, _ in self.items:
            r = max(1, int(size * min(1.0, life / maxlife) + 0.5))
            pygame.draw.circle(win, color, (int(x), int(y)), r)


class FloatTexts:
    def __init__(self):
        self.items = []

    def add(self, text, x, y, color=config.WHITE, size=22, life=1.0):
        if len(self.items) < 12:
            self.items.append({"t": text, "x": x, "y": y, "c": color, "s": size,
                               "life": life, "max": life})

    def update(self, dt):
        sec = dt / 60.0
        for it in self.items:
            it["life"] -= sec
            it["y"] -= 0.7 * dt
        self.items = [it for it in self.items if it["life"] > 0]

    def draw(self, win, assets):
        for it in self.items:
            surf = assets.text(it["t"], it["s"], it["c"])
            alpha = int(255 * min(1.0, it["life"] / (it["max"] * 0.5)))
            if alpha < 255:
                surf = surf.copy()
                surf.set_alpha(alpha)
            win.blit(surf, surf.get_rect(center=(int(it["x"]), int(it["y"]))))


# ---------------------------------------------------------------- UI
class Button:
    def __init__(self, rect, label=None, icon=None, size=20, color=(30, 40, 80),
                 border=config.WHITE, text_color=config.WHITE):
        self.rect = pygame.Rect(rect)
        self.label = label
        self.icon = icon
        self.size = size
        self.color = color
        self.border = border
        self.text_color = text_color
        self.enabled = True

    def hit(self, pos):
        return self.enabled and self.rect.collidepoint(pos)

    def draw(self, win, assets, hover=False):
        r = self.rect
        col = self.color if self.enabled else (40, 40, 50)
        if hover and self.enabled:
            col = tuple(min(255, c + 25) for c in col)
        pygame.draw.rect(win, col, r, border_radius=8)
        pygame.draw.rect(win, self.border if self.enabled else config.GREY, r, 2, border_radius=8)
        if self.icon is not None:
            win.blit(self.icon, self.icon.get_rect(center=r.center))
        if self.label:
            assets.draw_text(win, self.label, self.size, r.center,
                             self.text_color if self.enabled else config.GREY, "center")


def draw_nitro_button(win, assets, rect, frac, active, ready):
    """Round nitro button with a fuel ring."""
    cx, cy = rect.center
    radius = rect.width // 2
    base = (255, 140, 0) if active else ((40, 40, 60) if ready else (30, 30, 40))
    pygame.draw.circle(win, base, (cx, cy), radius)
    icon = assets.image("Assets/nitro.png", (rect.width - 8, rect.width - 8))
    win.blit(icon, icon.get_rect(center=(cx, cy)))
    ring_col = config.YELLOW if (ready or active) else config.GREY
    pygame.draw.circle(win, (90, 90, 90), (cx, cy), radius, 2)
    steps = int(60 * max(0.0, min(1.0, frac)))
    if steps >= 2:
        pts = []
        for i in range(steps + 1):
            a = -math.pi / 2 + (2 * math.pi * i / 60)
            pts.append((cx + (radius - 1) * math.cos(a), cy + (radius - 1) * math.sin(a)))
        pygame.draw.lines(win, ring_col, False, pts, 3)
