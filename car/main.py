#!/usr/bin/env python3
"""Helwan MyCar - High-Speed Pursuit.

Run with:  python main.py     (works from any folder)
"""
import math
import os
import random
import sys
import time
import traceback

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import pygame  # noqa: E402

import config as C  # noqa: E402
from assets import Assets  # noqa: E402
from objects import Button, draw_nitro_button, heart_image  # noqa: E402
from session import GameSession  # noqa: E402
from storage import SaveManager  # noqa: E402

W, H = C.WIDTH, C.HEIGHT

TITLE, HELP, CARS, STORE, PLAY, PAUSE, OVER = range(7)

NITRO_ZONE = pygame.Rect(W - 76, H - 96, 76, 96)
PAUSE_ZONE = pygame.Rect(W - 44, 0, 44, 44)
NITRO_BTN = pygame.Rect(W - 62, H - 70, 52, 52)

BACK_KEYS = tuple(k for k in (pygame.K_ESCAPE, getattr(pygame, "K_AC_BACK", None)) if k is not None)
FOCUS_LOST = tuple(getattr(pygame, n) for n in ("WINDOWFOCUSLOST", "APP_WILLENTERBACKGROUND",
                                                "APP_DIDENTERBACKGROUND") if hasattr(pygame, n))

REASON_TEXT = {"BUSTED": "BUSTED!", "WRECKED": "WRECKED!", "OUT OF FUEL": "OUT OF FUEL!"}


class Game:
    def __init__(self):
        pygame.init()
        self.win = self._make_window()
        self.clock = pygame.time.Clock()
        self.assets = Assets(BASE_DIR)
        self.assets.load_sounds()
        self.save = SaveManager(BASE_DIR, num_cars=8)
        self.assets.sound_on = bool(self.save["sound_on"])
        if self.assets.sound_on:
            self.assets.set_sound(True)
        self.scene = pygame.Surface((W, H))

        self.running = True
        self.state = TITLE
        self.prev_state = TITLE
        self.t = 0.0
        self.car_type = self.save["car_type"]
        self.session = None
        self.countdown = 0.0
        self.run_banked = True
        self.new_best = False
        self.last_stats = None
        self.over_anim = 0.0
        self.message = ("", 0.0)
        self.errors = 0

        # input
        self.pointers = {}
        self.finger_seen = False
        self.key_left = self.key_right = self.key_nitro = False

        self._build_ui()
        self._build_siren()

    # ------------------------------------------------------------ setup
    def _make_window(self):
        flags_scaled = getattr(pygame, "SCALED", 0)
        flags_resiz = getattr(pygame, "RESIZABLE", 0)
        attempts = []
        try:
            info = pygame.display.Info()
            if info.current_w > 0 and info.current_h > info.current_w:
                attempts.append(pygame.NOFRAME | flags_scaled | pygame.FULLSCREEN)
        except Exception:
            pass
        attempts += [flags_scaled | flags_resiz, 0]
        last = None
        for flags in attempts:
            try:
                win = pygame.display.set_mode(C.SCREEN, flags)
                break
            except pygame.error as e:
                last = e
        else:
            raise last
        pygame.display.set_caption("Helwan MyCar")
        try:
            pygame.display.set_icon(pygame.image.load(os.path.join(BASE_DIR, "Assets", "car_dodge.png")))
        except Exception:
            pass
        return win

    def _build_ui(self):
        a = self.assets
        self.btn_left = Button((16, 196, 40, 52), icon=a.image("Assets/buttons/arrow.png", (32, 42)),
                               color=(20, 25, 50))
        self.btn_right = Button((W - 56, 196, 40, 52),
                                icon=a.image("Assets/buttons/arrow.png", (32, 42), flip=(True, False)),
                                color=(20, 25, 50))
        self.btn_play = Button((W // 2 - 60, 388, 120, 40),
                               icon=a.image("Assets/buttons/play.png", (120, 40)),
                               color=(0, 0, 0), border=(0, 0, 0))
        self.btn_store = Button((20, 448, 116, 36), "GARAGE", size=22, color=(60, 45, 10), border=C.GOLD)
        self.btn_help = Button((W - 136, 448, 116, 36), "HOW TO PLAY", size=18)
        self.btn_back = Button((W // 2 - 60, 450, 120, 38), "BACK", size=24)
        self.btn_sound = Button((W - 36, 8, 28, 28), size=18, color=(20, 25, 50))
        self.btn_home = Button((W // 2 - 110, H - 66, 48, 48),
                               icon=a.image("Assets/buttons/home.png", (34, 34)))
        self.btn_replay = Button((W // 2 - 30, H - 70, 60, 56),
                                 icon=a.image("Assets/buttons/replay.png", (40, 40)),
                                 color=(60, 45, 10), border=C.GOLD)
        self.btn_sound2 = Button((W // 2 + 62, H - 66, 48, 48), size=18)
        self.btn_resume = Button((W // 2 - 70, 220, 140, 44), "RESUME", size=28,
                                 color=(10, 70, 30), border=C.GREEN)
        self.btn_quit_run = Button((W // 2 - 70, 276, 140, 40), "QUIT RUN", size=24)
        self.btn_sound3 = Button((W // 2 - 70, 328, 140, 36), size=20)
        self._refresh_sound_icons()
        self.store_btns = []
        for i in range(len(C.UPGRADES)):
            y = 100 + i * 78
            self.store_btns.append(Button((W - 100, y + 18, 78, 34), "", size=20))

    def _refresh_sound_icons(self):
        on = self.assets.sound_on
        icon = self.assets.image("Assets/buttons/soundOn.png" if on else "Assets/buttons/soundOff.png",
                                 (20, 20))
        self.btn_sound.icon = icon
        self.btn_sound2.icon = self.assets.image(
            "Assets/buttons/soundOn.png" if on else "Assets/buttons/soundOff.png", (30, 30))
        self.btn_sound3.icon = None
        self.btn_sound3.label = "SOUND: ON" if on else "SOUND: OFF"

    def _build_siren(self):
        self.siren = {}
        for name, col in (("red", (255, 30, 30)), ("blue", (40, 90, 255))):
            surf = pygame.Surface((34, H), pygame.SRCALPHA)
            for x in range(34):
                pygame.draw.line(surf, col + (int(130 * (1 - x / 34) ** 1.5),), (x, 0), (x, H))
            self.siren[name] = (surf, pygame.transform.flip(surf, True, False))

    # ---------------------------------------------------------- helpers
    def toast(self, text, secs=1.6):
        self.message = (text, secs)

    def set_sound(self, on):
        self.assets.set_sound(on)
        self.save["sound_on"] = bool(on)
        self.save.save()
        self._refresh_sound_icons()

    def click(self):
        self.assets.play("click")

    def go(self, state):
        self.prev_state = self.state
        self.state = state
        self.pointers.clear()

    # ----------------------------------------------------------- runs
    def start_run(self):
        self.session = GameSession(self.assets, self.save["upgrades"], self.car_type)
        self.countdown = 2.4
        self.run_banked = False
        self.new_best = False
        self.pointers.clear()
        self.go(PLAY)
        self.assets.play("start")
        self.assets.music_volume(0.35)

    def bank_run(self):
        """Commit the finished (or abandoned) run to the save file exactly once."""
        if self.run_banked or self.session is None:
            return
        self.run_banked = True
        s = self.session
        d = self.save.data
        d["coins"] += s.coins
        d["dodged"] += s.dodged
        d["runs"] += 1
        d["car_type"] = self.car_type
        self.new_best = s.score > d["high_score"]
        if self.new_best:
            d["high_score"] = s.score
        d["best_distance"] = max(d["best_distance"], round(s.km, 3))
        self.last_stats = s.stats()
        self.last_stats["total_coins"] = d["coins"]
        self.save.save()

    def leave_run(self, state):
        self.bank_run()
        self.assets.music_volume(0.5)
        self.go(state)

    # ----------------------------------------------------------- events
    def handle_event(self, e):
        t = e.type
        if t == pygame.QUIT:
            self.running = False
            return
        if t in FOCUS_LOST:
            self.key_left = self.key_right = self.key_nitro = False
            self.pointers.clear()
            if self.state == PLAY:
                self.state = PAUSE
            self.save.save()
            return

        if t == pygame.KEYDOWN:
            self._key_down(e.key)
        elif t == pygame.KEYUP:
            if e.key in (pygame.K_LEFT, pygame.K_a):
                self.key_left = False
            elif e.key in (pygame.K_RIGHT, pygame.K_d):
                self.key_right = False
            elif e.key in (pygame.K_SPACE, pygame.K_n, pygame.K_UP, pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.key_nitro = False
        elif t == pygame.MOUSEBUTTONDOWN and getattr(e, "button", 1) == 1:
            if self.state == PLAY:
                if not (self.finger_seen and getattr(e, "touch", False)):
                    self._pointer_down("mouse", e.pos)
            else:
                self._menu_click(e.pos)
        elif t == pygame.MOUSEBUTTONUP and getattr(e, "button", 1) == 1:
            self.pointers.pop("mouse", None)
        elif t == pygame.MOUSEMOTION:
            if "mouse" in self.pointers:
                self.pointers["mouse"] = e.pos
        elif hasattr(pygame, "FINGERDOWN") and t == pygame.FINGERDOWN:
            self.finger_seen = True
            if self.state == PLAY:
                self._pointer_down(("f", e.finger_id), (e.x * W, e.y * H))
        elif hasattr(pygame, "FINGERMOTION") and t == pygame.FINGERMOTION:
            if ("f", e.finger_id) in self.pointers:
                self.pointers[("f", e.finger_id)] = (e.x * W, e.y * H)
        elif hasattr(pygame, "FINGERUP") and t == pygame.FINGERUP:
            self.pointers.pop(("f", e.finger_id), None)

    def _key_down(self, key):
        if key in (pygame.K_LEFT, pygame.K_a):
            self.key_left = True
        elif key in (pygame.K_RIGHT, pygame.K_d):
            self.key_right = True
        elif key in (pygame.K_SPACE, pygame.K_n, pygame.K_UP, pygame.K_LSHIFT, pygame.K_RSHIFT):
            self.key_nitro = True

        confirm = key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
        st = self.state
        if key in BACK_KEYS:
            if st == TITLE:
                self.running = False
            elif st == PLAY:
                self.state = PAUSE
                self.pointers.clear()
            elif st == PAUSE:
                self.state = PLAY
            elif st == HELP:
                self.go(CARS)
            elif st == STORE:
                self.go(CARS)
            elif st == CARS:
                self.go(TITLE)
            elif st == OVER:
                self.go(CARS)
            return
        if key == pygame.K_p and st in (PLAY, PAUSE):
            self.state = PAUSE if st == PLAY else PLAY
            self.pointers.clear()
            return
        if key == pygame.K_m:
            self.set_sound(not self.assets.sound_on)
            return
        if st == TITLE and confirm:
            self._from_title()
        elif st == HELP:
            self._finish_help()
        elif st == CARS:
            if key in (pygame.K_LEFT, pygame.K_a):
                self._change_car(-1)
            elif key in (pygame.K_RIGHT, pygame.K_d):
                self._change_car(1)
            elif confirm:
                self.start_run()
            elif key == pygame.K_g:
                self.go(STORE)
        elif st == OVER and confirm:
            self.assets.play("restart")
            self.start_run()

    def _pointer_down(self, pid, pos):
        if PAUSE_ZONE.collidepoint(pos):
            self.state = PAUSE
            self.pointers.clear()
            return
        self.pointers[pid] = pos

    # ------------------------------------------------------- menu input
    def _from_title(self):
        self.click()
        if not self.save["seen_help"]:
            self.go(HELP)
        else:
            self.go(CARS)

    def _finish_help(self):
        self.click()
        self.save["seen_help"] = True
        self.save.save()
        self.go(CARS)

    def _change_car(self, d):
        self.car_type = (self.car_type + d) % 8
        self.save["car_type"] = self.car_type
        self.click()

    def _menu_click(self, pos):
        st = self.state
        if st != PLAY and self.btn_sound.hit(pos) and st in (TITLE, CARS, STORE):
            self.set_sound(not self.assets.sound_on)
            self.click()
            return
        if st == TITLE:
            self._from_title()
        elif st == HELP:
            self._finish_help()
        elif st == CARS:
            if self.btn_left.hit(pos):
                self._change_car(-1)
            elif self.btn_right.hit(pos):
                self._change_car(1)
            elif self.btn_play.hit(pos):
                self.start_run()
            elif self.btn_store.hit(pos):
                self.click()
                self.go(STORE)
            elif self.btn_help.hit(pos):
                self.click()
                self.go(HELP)
        elif st == STORE:
            if self.btn_back.hit(pos):
                self.click()
                self.go(CARS)
                return
            for i, (key, _, _) in enumerate(C.UPGRADES):
                if self.store_btns[i].hit(pos):
                    res = self.save.buy_upgrade(key)
                    if res == "ok":
                        self.assets.play("heart")
                        self.toast("Upgraded!")
                    elif res == "poor":
                        need = self.save.upgrade_cost(key) - self.save["coins"]
                        self.toast(f"Need {need} more coins")
                        self.click()
        elif st == PAUSE:
            if self.btn_resume.hit(pos):
                self.click()
                self.state = PLAY
                self.pointers.clear()
            elif self.btn_quit_run.hit(pos):
                self.click()
                self.leave_run(CARS)
            elif self.btn_sound3.hit(pos):
                self.set_sound(not self.assets.sound_on)
        elif st == OVER:
            if self.btn_replay.hit(pos):
                self.assets.play("restart")
                self.start_run()
            elif self.btn_home.hit(pos):
                self.click()
                self.go(CARS)
            elif self.btn_sound2.hit(pos):
                self.set_sound(not self.assets.sound_on)

    # --------------------------------------------------------- controls
    def read_controls(self):
        left, right, nitro = self.key_left, self.key_right, self.key_nitro
        for pos in self.pointers.values():
            if NITRO_ZONE.collidepoint(pos):
                nitro = True
            elif pos[0] < W / 2:
                left = True
            else:
                right = True
        return (1 if right else 0) - (1 if left else 0), nitro

    # ----------------------------------------------------------- update
    def update(self, dt):
        self.t += dt / 60.0
        txt, left = self.message
        if left > 0:
            self.message = (txt, left - dt / 60.0)

        if self.state == PLAY and self.session:
            s = self.session
            steer, nitro = self.read_controls()
            if self.countdown > 0:
                self.countdown -= dt / 60.0
                s.road.update(2.0, dt)
                s.player.update(dt, steer)
                s.trees = [t for t in s.trees if not t.gone]
            else:
                s.update(dt, steer, nitro)
                self._play_events(s.pop_events())
                if s.finished:
                    self.bank_run()
                    self.over_anim = 0.0
                    self.assets.music_volume(0.5)
                    self.go(OVER)
        elif self.state == OVER:
            self.over_anim += dt / 60.0
            if self.session:
                self.session.particles.update(dt)

    def _play_events(self, events):
        for ev in events:
            if ev in ("crash", "coin", "fuel", "heart", "nearmiss", "nitro", "warn", "levelup"):
                self.assets.play(ev)

    # ------------------------------------------------------------- draw
    def draw(self):
        st = self.state
        if st in (PLAY, PAUSE):
            self.draw_game()
            if st == PAUSE:
                self.draw_pause()
        elif st == TITLE:
            self.draw_title()
        elif st == HELP:
            self.draw_help()
        elif st == CARS:
            self.draw_cars()
        elif st == STORE:
            self.draw_store()
        elif st == OVER:
            self.draw_over()

    def panel(self, rect, color=(10, 12, 28, 215), border=C.WHITE):
        rect = pygame.Rect(rect)
        surf = self.assets.overlay(color, (rect.w, rect.h))
        self.win.blit(surf, rect)
        if border:
            pygame.draw.rect(self.win, border, rect, 2, border_radius=8)

    def _hover(self, btn):
        return btn.rect.collidepoint(pygame.mouse.get_pos())

    def _sound_button(self):
        self.btn_sound.draw(self.win, self.assets, self._hover(self.btn_sound))

    # ---- title
    def draw_title(self):
        a, win = self.assets, self.win
        win.blit(a.image("Assets/home.png", (W, H), fallback=(20, 20, 40)), (0, 0))
        win.blit(a.overlay((0, 0, 0, 235), (W, 70)), (0, H - 70))
        if int(self.t * 2) % 2 == 0:
            a.draw_text(win, "TAP TO START", 30, (W // 2, H - 48), C.YELLOW, "center")
        a.draw_text(win, f"BEST  {self.save['high_score']}", 20, (W // 2, H - 20), C.GOLD, "center")
        self._sound_button()

    # ---- help
    def draw_help(self):
        a, win = self.assets, self.win
        win.blit(a.image("Assets/bg.png", (W, H), fallback=(225, 190, 110)), (0, 0))
        self.panel((14, 30, W - 28, H - 60))
        a.draw_text(win, "HOW TO PLAY", 34, (W // 2, 56), C.GOLD, "center")
        items = [
            ("STEER", "Hold the LEFT or RIGHT half of the screen (keys: arrows or A / D).", C.WHITE),
            ("NITRO", "Hold the round button (key: SPACE) to boost and cool the chase.", C.ORANGE),
            ("NEAR MISS", "Squeeze past traffic to chain combos and refill nitro.", C.YELLOW),
            ("HEAT", "The police close in over time. At 100% you are BUSTED!", C.RED),
            ("SURVIVE", "Each crash costs a heart. Grab fuel, hearts and coins.", C.GREEN),
        ]
        y = 84
        for title, body, col in items:
            a.draw_text(win, title, 22, (26, y), col)
            y += 20
            for line in a.wrap(body, 17, W - 64):
                a.draw_text(win, line, 17, (26, y), C.WHITE)
                y += 16
            y += 12
        if int(self.t * 2) % 2 == 0:
            a.draw_text(win, "TAP TO CONTINUE", 22, (W // 2, H - 52), C.YELLOW, "center")

    # ---- car select
    def draw_cars(self):
        a, win = self.assets, self.win
        win.blit(a.image("Assets/bg.png", (W, H), fallback=(225, 190, 110)), (0, 0))
        win.blit(a.overlay((0, 0, 20, 150)), (0, 0))
        a.draw_text(win, "SELECT CAR", 38, (W // 2, 48), C.WHITE, "center")
        a.draw_text(win, f"COINS {self.save['coins']}", 22, (12, 14), C.GOLD)
        a.draw_text(win, f"BEST {self.save['high_score']}", 18, (12, 36), C.WHITE)

        pygame.draw.ellipse(win, (0, 0, 0), (W // 2 - 56, 300, 112, 26))
        img = a.image(f"Assets/cars/{self.car_type + 1}.png", (84, 144))
        bob = int(math.sin(self.t * 3) * 3)
        win.blit(img, img.get_rect(center=(W // 2, 214 + bob)))
        a.draw_text(win, f"{self.car_type + 1} / 8", 22, (W // 2, 340), C.WHITE, "center")

        for b in (self.btn_left, self.btn_right, self.btn_store, self.btn_help):
            b.draw(win, a, self._hover(b))
        win.blit(self.btn_play.icon, self.btn_play.rect)
        if self.btn_play.rect.collidepoint(pygame.mouse.get_pos()):
            pygame.draw.rect(win, C.WHITE, self.btn_play.rect, 2, border_radius=6)
        a.draw_text(win, "or press ENTER", 16, (W // 2, 438), C.WHITE, "center")
        self._sound_button()

    # ---- store
    def _upgrade_text(self, key, lvl):
        nxt = min(C.MAX_UPGRADE_LEVEL, lvl + 1)
        if key == "fuel":
            f = lambda n: C.BASE_FUEL + (n - 1) * C.FUEL_PER_LEVEL
            return f"Max fuel {f(lvl)} > {f(nxt)}" if nxt != lvl else f"Max fuel {f(lvl)}"
        if key == "nitro":
            f = lambda n: C.BASE_NITRO + (n - 1) * C.NITRO_PER_LEVEL
            return f"Nitro tank {f(lvl)} > {f(nxt)}" if nxt != lvl else f"Nitro tank {f(lvl)}"
        if key == "efficiency":
            f = lambda n: int(round((n - 1) * C.EFFICIENCY_PER_LEVEL * 100))
            return f"Fuel use -{f(lvl)}% > -{f(nxt)}%" if nxt != lvl else f"Fuel use -{f(lvl)}%"
        f = lambda n: min(C.MAX_HEARTS_CAP, C.BASE_HEARTS + n - 1)
        return f"Hearts {f(lvl)} > {f(nxt)}" if nxt != lvl else f"Hearts {f(lvl)}"

    def draw_store(self):
        a, win = self.assets, self.win
        win.blit(a.image("Assets/bg.png", (W, H), fallback=(225, 190, 110)), (0, 0))
        win.blit(a.overlay((0, 0, 20, 170)), (0, 0))
        a.draw_text(win, "GARAGE", 36, (W // 2, 34), C.GOLD, "center")
        a.draw_text(win, f"COINS  {self.save['coins']}", 24, (W // 2, 68), C.YELLOW, "center")
        for i, (key, name, _desc) in enumerate(C.UPGRADES):
            y = 100 + i * 78
            self.panel((14, y, W - 28, 70), border=(150, 150, 170))
            lvl = self.save.upgrade_level(key)
            a.draw_text(win, name, 22, (26, y + 8), C.GOLD)
            a.draw_text(win, self._upgrade_text(key, lvl), 16, (26, y + 30), C.WHITE)
            for p in range(C.MAX_UPGRADE_LEVEL):
                col = C.GOLD if p < lvl else (70, 70, 85)
                pygame.draw.rect(win, col, (26 + p * 18, y + 52, 14, 8), border_radius=2)
            cost = self.save.upgrade_cost(key)
            b = self.store_btns[i]
            if cost is None:
                b.label, b.enabled = "MAX", False
            else:
                afford = self.save["coins"] >= cost
                b.label, b.enabled = f"{cost}", True
                b.color = (10, 80, 30) if afford else (80, 20, 20)
                b.border = C.GREEN if afford else C.RED
            b.draw(win, a, self._hover(b))
        txt, left = self.message
        if left > 0:
            a.draw_text(win, txt, 20, (W // 2, 428), C.YELLOW, "center")
        self.btn_back.draw(win, a, self._hover(self.btn_back))
        self._sound_button()

    # ---- gameplay
    def draw_game(self):
        s, a = self.session, self.assets
        sc = self.scene
        s.road.draw(sc)
        for t in s.trees:
            t.draw(sc)
        for p in s.pickups:
            p.draw(sc)
        for o in s.obstacles:
            o.draw(sc)
        s.pursuer.draw(sc)
        if s.nitro_active:
            self._draw_speed_lines(sc, s)
        blink = s.invuln > 0 and int(s.invuln * 14) % 2 == 0
        if s.nitro_active:
            r = s.player.rect
            ln = 26 + random.randint(0, 14)
            pygame.draw.polygon(sc, (255, 120, 20), [(r.centerx - 11, r.bottom - 8),
                                                      (r.centerx + 11, r.bottom - 8),
                                                      (r.centerx, r.bottom + ln)])
            pygame.draw.polygon(sc, (255, 235, 120), [(r.centerx - 5, r.bottom - 8),
                                                       (r.centerx + 5, r.bottom - 8),
                                                       (r.centerx, r.bottom + ln * 0.6)])
        if not blink:
            s.player.draw(sc)
        s.particles.draw(sc)
        s.texts.draw(sc, a)

        tint = (s.level - 1) // 3 % 3
        if tint == 1:
            sc.blit(a.overlay((255, 110, 40, 55)), (0, 0))
        elif tint == 2:
            sc.blit(a.overlay((5, 10, 55, 120)), (0, 0))

        if s.heat >= 60:
            red_on = int(self.t * 4) % 2 == 0
            l, r = self.siren["red" if red_on else "blue"]
            sc.blit(l, (0, 0))
            sc.blit(r, (W - 34, 0))

        shake = int(s.shake * 16)
        ox = random.randint(-shake, shake) if shake else 0
        oy = random.randint(-shake, shake) if shake else 0
        self.win.fill(C.BLACK)
        self.win.blit(sc, (ox, oy))
        self.draw_hud()

    def _draw_speed_lines(self, sc, s):
        for i in range(9):
            x = 48 + (i * 53) % 190
            y = int((self.t * 1100 + i * 91) % (H + 80)) - 60
            pygame.draw.line(sc, (255, 255, 255), (x, y), (x, y + 38), 1)

    def _bar(self, x, y, w, h, frac, color):
        pygame.draw.rect(self.win, (15, 15, 30), (x, y, w, h))
        fw = int((w - 2) * max(0.0, min(1.0, frac)))
        if fw > 0:
            pygame.draw.rect(self.win, color, (x + 1, y + 1, fw, h - 2))
        pygame.draw.rect(self.win, C.WHITE, (x, y, w, h), 1)

    def draw_hud(self):
        s, a, win = self.session, self.assets, self.win
        ff = s.fuel / s.max_fuel
        fcol = C.GREEN if ff > 0.5 else (C.YELLOW if ff > 0.25 else C.RED)
        if ff <= 0.25 and int(self.t * 4) % 2 == 0:
            fcol = (255, 255, 255)
        a.draw_text(win, "FUEL", 16, (8, 6), C.WHITE)
        self._bar(46, 7, 100, 11, ff, fcol)
        hf = s.heat / C.HEAT_MAX
        hcol = (255, 150, 30) if hf < 0.7 else C.RED
        a.draw_text(win, "HEAT", 16, (8, 24), C.WHITE)
        self._bar(46, 25, 100, 11, hf, hcol)
        if hf >= 0.7 and int(self.t * 5) % 2 == 0:
            pygame.draw.rect(win, C.RED, (45, 24, 102, 13), 2)

        full = heart_image(a, small=True)
        key = ("heart_empty",)
        empty = a._images.get(key)
        if empty is None:
            empty = full.copy()
            empty.fill((60, 60, 75, 255), special_flags=pygame.BLEND_RGBA_MULT)
            a._images[key] = empty
        for i in range(s.max_hearts):
            win.blit(full if i < s.hearts else empty, (8 + i * 19, 43))

        # pause icon + score
        pygame.draw.rect(win, (20, 25, 50), (W - 32, 6, 26, 26), border_radius=6)
        pygame.draw.rect(win, C.WHITE, (W - 32, 6, 26, 26), 1, border_radius=6)
        pygame.draw.rect(win, C.WHITE, (W - 24, 12, 4, 14))
        pygame.draw.rect(win, C.WHITE, (W - 16, 12, 4, 14))
        a.draw_text(win, f"{s.score}", 24, (W - 38, 6), C.WHITE, "topright")
        a.draw_text(win, f"{s.coins}", 20, (W - 38, 30), C.GOLD, "topright")
        a.draw_text(win, f"{s.km:.2f} km", 16, (W - 38, 50), C.WHITE, "topright")

        a.draw_text(win, f"{s.speed_kmh} km/h", 20, (8, H - 26), C.WHITE)
        a.draw_text(win, f"LV {s.level}", 16, (8, H - 44), C.YELLOW)

        if s.combo > 1:
            a.draw_text(win, f"COMBO x{s.combo}", 22, (W // 2, H - 22), C.YELLOW, "center")
            self._bar(W // 2 - 40, H - 12, 80, 5, s.combo_t / C.COMBO_WINDOW, C.YELLOW)

        draw_nitro_button(win, a, NITRO_BTN, s.nitro / s.max_nitro, s.nitro_active, s.nitro_ready)

        if s.banner_t > 0:
            a.draw_text(win, f"LEVEL {s.level}", 44, (W // 2, 150), C.GOLD, "center")
        if self.countdown > 0 and self.state == PLAY:
            n = int(math.ceil(self.countdown - 0.4))
            a.draw_text(win, str(n) if n > 0 else "GO!", 80, (W // 2, 210),
                        C.YELLOW if n > 0 else C.GREEN, "center")
        if s.over:
            a.draw_text(win, REASON_TEXT.get(s.reason, s.reason), 46, (W // 2, 200), C.RED, "center")

    def draw_pause(self):
        a, win = self.assets, self.win
        win.blit(a.overlay((0, 0, 0, 170)), (0, 0))
        a.draw_text(win, "PAUSED", 56, (W // 2, 160), C.WHITE, "center")
        self.btn_sound3.draw(win, a, self._hover(self.btn_sound3))
        self.btn_resume.draw(win, a, self._hover(self.btn_resume))
        self.btn_quit_run.draw(win, a, self._hover(self.btn_quit_run))

    # ---- game over
    def draw_over(self):
        a, win = self.assets, self.win
        img = a.image("Assets/end.jpg", (W + 30, H), fallback=(30, 0, 0))
        win.blit(img, (int(-15 + math.sin(self.t * 0.8) * 14), 0))
        win.blit(a.overlay((0, 0, 0, 120)), (0, 0))
        st = self.last_stats or {}
        k = min(1.0, self.over_anim / 0.5)
        go_y = int(-200 + (6 + 200) * (1 - (1 - k) ** 3))
        go = a.image("Assets/game_over.png", (190, 190), fallback=(120, 0, 0))
        win.blit(go, (W // 2 - 95, go_y))

        a.draw_text(win, REASON_TEXT.get(st.get("reason", ""), ""), 34, (W // 2, 214), C.RED, "center")
        if self.new_best and int(self.t * 3) % 2 == 0:
            a.draw_text(win, "NEW BEST!", 30, (W // 2, 244), C.GOLD, "center")
        rows = [
            ("SCORE", f"{st.get('score', 0)}", C.WHITE),
            ("DISTANCE", f"{st.get('km', 0):.2f} km", C.WHITE),
            ("COINS", f"+{st.get('coins', 0)}  ({st.get('total_coins', 0)})", C.GOLD),
            ("DODGED", f"{st.get('dodged', 0)}", C.WHITE),
            ("NEAR MISSES", f"{st.get('near_misses', 0)}", C.YELLOW),
            ("BEST SCORE", f"{self.save['high_score']}", C.GOLD),
        ]
        y = 268
        for label, val, col in rows:
            a.draw_text(win, label, 20, (34, y), (200, 200, 210))
            a.draw_text(win, val, 22, (W - 34, y - 1), col, "topright")
            y += 27
        self.btn_home.draw(win, a, self._hover(self.btn_home))
        self.btn_replay.draw(win, a, self._hover(self.btn_replay))
        self.btn_sound2.draw(win, a, self._hover(self.btn_sound2))
        if self.session:
            self.session.particles.draw(win)

    # --------------------------------------------------------- main loop
    def frame(self):
        dt = self.clock.tick(C.FPS) / (1000.0 / 60.0)
        dt = max(0.0, min(dt, C.MAX_DT))
        for e in pygame.event.get():
            self.handle_event(e)
        self.update(dt)
        self.draw()
        pygame.display.flip()

    def run(self):
        while self.running:
            try:
                self.frame()
                self.errors = 0
            except Exception:
                self.errors += 1
                log_crash()
                if self.errors >= 3:
                    break
                self._recover()
        self.shutdown()

    def _recover(self):
        """Something unexpected happened: keep the player's progress, go to the menu."""
        try:
            self.bank_run()
        except Exception:
            pass
        self.session = None
        self.run_banked = True
        self.pointers.clear()
        self.key_left = self.key_right = self.key_nitro = False
        self.state = CARS
        self.save.save()

    def shutdown(self):
        try:
            if self.state in (PLAY, PAUSE):
                self.bank_run()
            self.save["car_type"] = self.car_type
            self.save.save()
        finally:
            pygame.quit()


def log_crash():
    msg = traceback.format_exc()
    sys.stderr.write(msg)
    try:
        from storage import user_data_dir
        d = user_data_dir()
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "crash.log"), "a", encoding="utf-8") as f:
            f.write(f"--- {time.ctime()} ---\n{msg}\n")
    except Exception:
        pass


def main():
    try:
        Game().run()
    except Exception:
        log_crash()
        try:
            pygame.quit()
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    main()
