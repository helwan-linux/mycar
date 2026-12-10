"""One run of the game (no drawing code except delegating to sprites).

Rules
* Dodge traffic. A crash costs a heart, slows you down and adds heat.
* Heat (the police chase) rises over time. Nitro, near misses and coins cool it.
  Heat 100 = BUSTED.
* Fuel drains constantly - grab the fuel cans.
* Everything is time based (dt is measured in 60fps frames), so the game plays
  the same on a slow phone and on a fast PC.
"""
import random

import config as C
from objects import (Road, Player, Obstacle, Pickup, Tree, Pursuer, Particles,
                     FloatTexts)


class GameSession:
    def __init__(self, assets, upgrades, car_type, rng=None):
        self.assets = assets
        self.rng = rng or random.Random()

        self.max_fuel = C.BASE_FUEL + (upgrades["fuel"] - 1) * C.FUEL_PER_LEVEL
        self.max_nitro = C.BASE_NITRO + (upgrades["nitro"] - 1) * C.NITRO_PER_LEVEL
        self.efficiency = 1.0 - (upgrades["efficiency"] - 1) * C.EFFICIENCY_PER_LEVEL
        self.max_hearts = min(C.MAX_HEARTS_CAP, C.BASE_HEARTS + (upgrades["armor"] - 1))

        self.road = Road(assets)
        self.player = Player(assets, car_type)
        self.pursuer = Pursuer(assets)
        self.obstacles = []
        self.pickups = []
        self.trees = []
        self.particles = Particles()
        self.texts = FloatTexts()

        self.speed = C.BASE_SPEED
        self.distance = 0.0           # meters
        self.level = 1
        self.fuel = float(self.max_fuel)
        self.nitro = float(self.max_nitro)
        self.nitro_active = False
        self.heat = 0.0
        self.hearts = self.max_hearts
        self.invuln = 0.0
        self.slow = 0.0
        self.shake = 0.0
        self.combo = 0
        self.combo_t = 0.0
        self.best_combo = 0

        self.coins = 0
        self.dodged = 0
        self.near_misses = 0
        self.bonus = 0
        self.time = 0.0

        self.wave_timer = 1.0
        self.pickup_timer = 2.0
        self.tree_dist = 0.0
        self.banner_t = 0.0
        self._warned_fuel = False
        self._warned_heat = False

        self.over = False
        self.over_t = 0.0
        self.reason = ""
        self.events = []

    # ------------------------------------------------------------ props
    @property
    def score(self):
        return int(self.distance) + self.coins * C.COIN_POINTS + self.bonus

    @property
    def km(self):
        return self.distance / 1000.0

    @property
    def speed_kmh(self):
        return int(self.speed * 28)

    @property
    def base_speed(self):
        return min(C.MAX_BASE_SPEED, C.BASE_SPEED + (self.level - 1) * C.SPEED_PER_LEVEL)

    @property
    def nitro_ready(self):
        return self.nitro >= C.NITRO_MIN_START or self.nitro_active

    def pop_events(self):
        ev, self.events = self.events, []
        return ev

    # ----------------------------------------------------------- update
    def update(self, dt, steer, nitro_held):
        dt = max(0.0, min(dt, C.MAX_DT))
        sec = dt / 60.0

        if self.over:
            self._update_over(dt, sec)
            return

        self.time += sec
        self.invuln = max(0.0, self.invuln - sec)
        self.slow = max(0.0, self.slow - sec)
        self.shake = max(0.0, self.shake - sec)
        self.banner_t = max(0.0, self.banner_t - sec)
        if self.combo_t > 0:
            self.combo_t -= sec
            if self.combo_t <= 0:
                self.combo = 0

        self._update_nitro(sec, nitro_held)

        target = self.base_speed * (C.NITRO_MULT if self.nitro_active else 1.0)
        if self.slow > 0:
            target *= 0.6
        self.speed += (target - self.speed) * min(1.0, 0.10 * dt)

        self.distance += self.speed * dt * C.METERS_PER_PIXEL
        new_level = 1 + int(self.distance // C.METERS_PER_LEVEL)
        if new_level > self.level:
            self.level = new_level
            self.banner_t = 2.0
            self.events.append("levelup")

        self._update_fuel_and_heat(sec)

        self.player.update(dt, steer)
        self.road.update(self.speed, dt)
        self._spawn(dt, sec)
        self._move_entities(dt)
        self._collide()
        self.pursuer.update(dt, self.heat, self.player.rect)

        if self.nitro_active:
            r = self.player.rect
            self.particles.emit(r.centerx, r.bottom - 4, 2, (255, 170, 40), speed=3.2,
                                life=0.25, size=4, spread=0.7, direction=1.5708)
        self.particles.update(dt)
        self.texts.update(dt)

    # ---------------------------------------------------------- systems
    def _update_nitro(self, sec, held):
        want = held and self.nitro > 0 and (self.nitro_active or self.nitro >= C.NITRO_MIN_START)
        if want and not self.nitro_active:
            self.events.append("nitro")
        self.nitro_active = want
        if want:
            self.nitro = max(0.0, self.nitro - C.NITRO_DRAIN * sec)
            if self.nitro <= 0:
                self.nitro_active = False
        elif not held:
            self.nitro = min(float(self.max_nitro), self.nitro + C.NITRO_RECHARGE * sec)

    def _update_fuel_and_heat(self, sec):
        drain = C.FUEL_DRAIN * (1 + C.FUEL_DRAIN_PER_LEVEL * (self.level - 1)) * self.efficiency
        self.fuel -= drain * sec
        low = self.fuel <= self.max_fuel * 0.25
        if low and not self._warned_fuel:
            self._warned_fuel = True
            self.events.append("warn")
        elif not low:
            self._warned_fuel = False

        rate = min(C.HEAT_MAX_RATE, C.HEAT_BASE + C.HEAT_PER_LEVEL * (self.level - 1))
        self.heat += rate * sec
        if self.nitro_active:
            self.heat -= C.HEAT_NITRO_COOL * sec
        self.heat = max(0.0, min(C.HEAT_MAX, self.heat))

        hot = self.heat >= 70
        if hot and not self._warned_heat:
            self._warned_heat = True
            self.events.append("warn")
        elif self.heat < 55:
            self._warned_heat = False

        if self.fuel <= 0:
            self.fuel = 0.0
            self._end("OUT OF FUEL")
        elif self.heat >= C.HEAT_MAX:
            self._end("BUSTED")

    # ----------------------------------------------------------- spawns
    def _spawn(self, dt, sec):
        self.wave_timer -= sec
        if self.wave_timer <= 0:
            self._spawn_wave()
            interval = max(C.WAVE_INTERVAL_MIN,
                           C.WAVE_INTERVAL_START - C.WAVE_INTERVAL_STEP * (self.level - 1))
            self.wave_timer = interval * self.rng.uniform(0.92, 1.12)

        self.pickup_timer -= sec
        if self.pickup_timer <= 0:
            self._spawn_pickups()
            self.pickup_timer = self.rng.uniform(1.3, 2.4)

        self.tree_dist -= self.speed * dt
        if self.tree_dist <= 0:
            self.trees.append(Tree(self.assets, self.rng.randint(0, 1)))
            self.tree_dist = self.rng.uniform(70, 150)

    def _spawn_wave(self):
        lvl = self.level
        if lvl == 1:
            table = [(1, 100)]
        elif lvl == 2:
            table = [(1, 85), (2, 15)]
        elif lvl < 6:
            table = [(1, 45), (2, 55)]
        else:
            table = [(1, 30), (2, 55), (3, 15)]
        k = self.rng.choices([t[0] for t in table], [t[1] for t in table])[0]
        lanes = list(range(C.NUM_LANES))
        self.rng.shuffle(lanes)
        blocked = lanes[:k]            # always leaves at least one free lane
        factor = self.rng.uniform(*C.ONCOMING_FACTOR)
        for lane in blocked:
            r = self.rng.random()
            if lvl >= 2 and r < 0.18:
                kind = "block"
            elif r < 0.38:
                kind = "barrel"
            else:
                kind = "car"
            ob = Obstacle(self.assets, kind, lane,
                          factor if kind == "car" else 1.0, self.rng)
            self.obstacles.append(ob)
            keep_out = ob.rect.inflate(16, 170)
            self.pickups = [p for p in self.pickups if not p.rect.colliderect(keep_out)]

    def _spawn_pickups(self):
        low = max(0.0, 1.0 - self.fuel / self.max_fuel)
        weights = {
            "coin": 60,
            "rare": 9,
            "fuel": 8 + 42 * low,
            "heart": 6 if self.hearts < self.max_hearts else 0,
        }
        kind = self.rng.choices(list(weights), list(weights.values()))[0]
        free = [l for l in range(C.NUM_LANES)
                if not any(o.lane == l and o.rect.bottom > -330 and o.rect.top < 80
                           for o in self.obstacles)]
        if not free:
            return
        lane = self.rng.choice(free)
        if kind == "coin":
            for i in range(self.rng.randint(3, 5)):
                self.pickups.append(Pickup(self.assets, "coin", lane, -20 - 40 * i))
        else:
            self.pickups.append(Pickup(self.assets, kind, lane, -20))

    # --------------------------------------------------------- movement
    def _move_entities(self, dt):
        for group in (self.obstacles, self.pickups, self.trees):
            for e in group:
                e.update(self.speed, dt)
        self.obstacles = [o for o in self.obstacles if not o.gone]
        self.pickups = [p for p in self.pickups if not p.gone]
        self.trees = [t for t in self.trees if not t.gone]

    # -------------------------------------------------------- collisions
    def _collide(self):
        ph = self.player.hitbox
        for ob in list(self.obstacles):
            oh = ob.hitbox
            if ph.colliderect(oh):
                ob.min_gap = -1
                if self.invuln <= 0:
                    self._crash(ob)
                    if self.over:
                        return
                    ph = self.player.hitbox
                continue
            if oh.bottom > ph.top - 4 and oh.top < ph.bottom + 4:
                if oh.right <= ph.left:
                    gap = ph.left - oh.right
                elif oh.left >= ph.right:
                    gap = oh.left - ph.right
                else:
                    gap = 0
                ob.min_gap = min(ob.min_gap, gap)
            if not ob.passed and oh.top > ph.bottom:
                ob.passed = True
                if ob.min_gap >= 0:
                    self.dodged += 1
                    if ob.min_gap < C.NEAR_MISS_GAP:
                        self._near_miss()

        grab = self.player.rect.inflate(-6, -10)
        for pk in list(self.pickups):
            if grab.colliderect(pk.hitbox):
                self.pickups.remove(pk)
                self._collect(pk)

    def _crash(self, ob):
        self.hearts -= 1
        self.invuln = C.INVULN_TIME
        self.slow = C.CRASH_SLOW_TIME
        self.heat = min(C.HEAT_MAX, self.heat + C.CRASH_HEAT)
        self.combo = 0
        self.shake = 0.45
        self.events.append("crash")
        if ob in self.obstacles:
            self.obstacles.remove(ob)
        r = ob.rect
        self.particles.emit(r.centerx, r.bottom, 22, (255, 190, 60), speed=4.5, life=0.6, size=3)
        self.particles.emit(r.centerx, r.bottom, 10, (255, 255, 255), speed=3, life=0.4, size=2)
        self.texts.add("CRASH!", self.player.rect.centerx, self.player.rect.top - 14,
                       C.RED, 28, 0.9)
        if self.hearts <= 0:
            self.hearts = 0
            self._end("WRECKED")

    def _near_miss(self):
        self.near_misses += 1
        self.combo = min(C.COMBO_MAX, self.combo + 1)
        self.best_combo = max(self.best_combo, self.combo)
        self.combo_t = C.COMBO_WINDOW
        pts = 25 * self.combo
        self.bonus += pts
        self.heat = max(0.0, self.heat - C.HEAT_NEAR_MISS)
        self.nitro = min(float(self.max_nitro), self.nitro + C.NITRO_NEAR_MISS_BONUS)
        r = self.player.rect
        label = "NEAR MISS" if self.combo == 1 else f"NEAR MISS x{self.combo}"
        self.texts.add(label, r.centerx, r.top - 18, C.YELLOW, 22, 0.9)
        self.texts.add(f"+{pts}", r.centerx, r.top - 2, C.WHITE, 18, 0.8)
        self.events.append("nearmiss")

    def _collect(self, pk):
        r = pk.rect
        if pk.kind in ("coin", "rare"):
            self.coins += pk.value
            self.heat = max(0.0, self.heat - (C.HEAT_COIN if pk.kind == "coin" else C.HEAT_RARE_COIN))
            col = (255, 220, 60) if pk.kind == "coin" else (120, 210, 255)
            self.particles.emit(r.centerx, r.centery, 8, col, speed=2.4, life=0.4, size=2)
            if pk.kind == "rare":
                self.texts.add("+5", r.centerx, r.centery - 10, (150, 220, 255), 22, 0.8)
            self.events.append("coin")
        elif pk.kind == "fuel":
            self.fuel = min(float(self.max_fuel), self.fuel + C.FUEL_PICKUP)
            self.texts.add("+FUEL", r.centerx, r.centery - 10, C.GREEN, 20, 0.9)
            self.particles.emit(r.centerx, r.centery, 10, C.GREEN, speed=2.4, life=0.4, size=2)
            self.events.append("fuel")
        else:
            if self.hearts < self.max_hearts:
                self.hearts += 1
                self.texts.add("+1 LIFE", r.centerx, r.centery - 10, (255, 120, 150), 20, 1.0)
            else:
                self.bonus += 50
                self.texts.add("+50", r.centerx, r.centery - 10, C.WHITE, 20, 0.8)
            self.events.append("heart")

    # ------------------------------------------------------------- end
    def _end(self, reason):
        if self.over:
            return
        self.over = True
        self.reason = reason
        self.nitro_active = False
        self.events.append("over")

    def _update_over(self, dt, sec):
        """Short wind-down so a crash does not just cut to a menu."""
        self.over_t += sec
        self.speed *= 0.93 ** dt
        self.shake = max(self.shake, 0.0)
        self.shake = max(0.0, self.shake - sec)
        self.road.update(self.speed, dt)
        self._move_entities(dt)
        self.particles.update(dt)
        self.texts.update(dt)
        self.pursuer.update(dt, self.heat, self.player.rect)

    @property
    def finished(self):
        return self.over and self.over_t >= 1.1

    def stats(self):
        return {
            "score": self.score,
            "km": self.km,
            "coins": self.coins,
            "dodged": self.dodged,
            "near_misses": self.near_misses,
            "best_combo": self.best_combo,
            "level": self.level,
            "reason": self.reason,
        }
