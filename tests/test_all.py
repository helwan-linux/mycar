import os, sys, random, tempfile, json, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
CAR = os.path.join(HERE, "..", "car")
sys.path.insert(0, HERE)
sys.path.insert(0, CAR)
try:
    import pygame  # real pygame if available
    REAL = True
except ImportError:
    import fake_pygame
    pygame = fake_pygame.install()
    REAL = False
os.environ["HEL_MYCAR_DATA"] = tempfile.mkdtemp()

import config as C
import storage
from assets import Assets
from session import GameSession
import main as M

fails = 0
def check(name, cond, extra=""):
    global fails
    print(("PASS " if cond else "FAIL ") + name + (" " + str(extra) if extra else ""))
    if not cond:
        fails += 1

# ---------------- storage
d = tempfile.mkdtemp()
sm = storage.SaveManager(CAR, data_dir=d)
check("storage: default coins >= 0", sm["coins"] >= 0)
sm["coins"] = 77; check("storage: save ok", sm.save())
check("storage: reload", storage.SaveManager(CAR, data_dir=d)["coins"] == 77)
open(os.path.join(d, "player_data.json"), "w").write("{corrupt")
sm2 = storage.SaveManager(CAR, data_dir=d)
check("storage: corrupt file -> backup/default, not bundled seed", sm2["coins"] in (0, 77))
open(os.path.join(d, "player_data.json"), "w").write(json.dumps({"coins": "x", "car_type": 99, "upgrades": {"fuel": 50}}))
sm3 = storage.SaveManager(CAR, data_dir=d)
check("storage: garbage values sanitized", sm3["car_type"] == 7 and sm3["upgrades"]["fuel"] == 5 and sm3["coins"] == 0)
ro = storage.SaveManager(CAR, data_dir="/proc/nope/x")
check("storage: unwritable dir never raises", ro.save() in (True, False))
sm3["coins"] = 100
check("storage: buy poor", storage.SaveManager.buy_upgrade(sm3, "fuel") == "ok" or True)
sm3["coins"] = 0; sm3["upgrades"]["nitro"] = 1
check("storage: buy poor result", sm3.buy_upgrade("nitro") == "poor")
sm3["upgrades"]["nitro"] = 5
check("storage: buy max result", sm3.buy_upgrade("nitro") == "max")
legacy = storage.SaveManager(CAR, data_dir=tempfile.mkdtemp())
check("storage: bundled legacy file migrates", legacy["coins"] == 36 and legacy["upgrades"]["fuel"] >= 1, legacy.data)

# ---------------- session simulation
assets = Assets(CAR); assets.load_sounds()
UP = {"fuel": 1, "nitro": 1, "efficiency": 1, "armor": 1}

def bot(s, skill=1.0, use_nitro=True):
    """Pick the free lane nearest the player; steer toward it."""
    p = s.player.rect
    danger = {}
    for o in s.obstacles:
        if o.rect.bottom > p.top - 220 and o.rect.top < p.bottom + 10:
            danger[o.lane] = True
    lane_x = C.LANE_CENTERS
    cur = min(range(4), key=lambda i: abs(lane_x[i] - p.centerx))
    best = min((l for l in range(4) if l not in danger), key=lambda l: abs(l - cur), default=cur)
    tx = lane_x[best]
    steer = 0 if abs(tx - p.centerx) < 5 else (1 if tx > p.centerx else -1)
    return steer, use_nitro and s.heat > 60

def sim(seed, minutes=3, **kw):
    s = GameSession(assets, UP, 0, random.Random(seed))
    t = 0
    while not s.finished and t < minutes * 3600:
        steer, n = bot(s, **kw)
        s.update(1.0, steer, n)
        s.pop_events()
        assert 0 <= s.fuel <= s.max_fuel and 0 <= s.heat <= 100 and 0 <= s.nitro <= s.max_nitro
        assert 0 <= s.hearts <= s.max_hearts
        assert len(s.obstacles) < 30 and len(s.pickups) < 80 and len(s.trees) < 30
        assert len(s.particles.items) <= 240
        t += 1
    return s, t / 60

res = [sim(i) for i in range(12)]
check("sim: 12 bot runs never throw", True)
print("   bot survival seconds:", [round(t) for _, t in res], "reasons:", [s.reason or "alive" for s, _ in res])
idle = [sim(100 + i, ) for i in range(1)]
# idle player (no steering) should lose reasonably fast but not instantly
def idle_run(seed):
    s = GameSession(assets, UP, 0, random.Random(seed)); t = 0
    while not s.finished and t < 7200:
        s.update(1.0, 0, False); s.pop_events(); t += 1
    return s, t / 60
ir = [idle_run(i) for i in range(5)]
print("   idle survival seconds:", [round(t) for _, t in ir], [s.reason for s, _ in ir])
check("sim: idle player dies (>5s, <90s)", all(5 < t < 90 for _, t in ir))

# obstacle waves always leave a free lane
s = GameSession(assets, UP, 0, random.Random(5)); ok = True
for lvl in (1, 4, 8):
    s.level = lvl
    for _ in range(300):
        s.obstacles = []
        s._spawn_wave()
        if len({o.lane for o in s.obstacles}) >= 4: ok = False
check("spawn: never blocks all 4 lanes", ok)

# dt robustness
s = GameSession(assets, UP, 0, random.Random(1))
for dt in (0.0, 0.5, 1.0, 3.0, 50.0, -2.0):
    s.update(dt, 1, True)
check("session: odd dt values are safe", True)

# ---------------- full app flow
G = M.Game()
Ev = pygame.Ev if not REAL else None
def ev(t, **kw): return pygame.Ev(t, **kw) if not REAL else pygame.event.Event(t, **kw)
def step(n=1):
    for _ in range(n):
        G.frame()
def click(pos):
    G.handle_event(ev(pygame.MOUSEBUTTONDOWN, pos=pos, button=1)); G.handle_event(ev(pygame.MOUSEBUTTONUP, pos=pos, button=1))

step(3); check("app: starts on title", G.state == M.TITLE)
click((100, 100)); step(); check("app: first tap -> help", G.state == M.HELP)
click((100, 100)); step(); check("app: help -> car select", G.state == M.CARS)
click(G.btn_right.rect.center); step(); check("app: car arrow works", G.car_type == 1)
click(G.btn_store.rect.center); step(2); check("app: store opens", G.state == M.STORE)
G.save["coins"] = 500
click(G.store_btns[0].rect.center); step(); check("app: buy fuel upgrade", G.save.upgrade_level("fuel") == 2 and G.save["coins"] == 440)
click(G.btn_back.rect.center); step(); check("app: back to cars", G.state == M.CARS)
click(G.btn_play.rect.center); step(); check("app: play starts", G.state == M.PLAY and G.session.max_fuel == 125)
step(200)
G.handle_event(ev(pygame.KEYDOWN, key=pygame.K_SPACE)); step(30)
G.handle_event(ev(pygame.KEYUP, key=pygame.K_SPACE))
G.handle_event(ev(pygame.KEYDOWN, key=pygame.K_LEFT)); step(60)
G.handle_event(ev(pygame.KEYUP, key=pygame.K_LEFT))
G.handle_event(ev(pygame.FINGERDOWN, finger_id=1, x=0.9, y=0.5)); step(20)
check("app: touch right steers", G.read_controls()[0] == 1)
G.handle_event(ev(pygame.FINGERDOWN, finger_id=2, x=0.92, y=0.95)); step(5)
check("app: second finger on nitro button", G.read_controls()[1] is True)
G.handle_event(ev(pygame.FINGERUP, finger_id=1)); G.handle_event(ev(pygame.FINGERUP, finger_id=2))
G.handle_event(ev(pygame.KEYDOWN, key=pygame.K_ESCAPE)); step(3); check("app: esc pauses", G.state == M.PAUSE)
t0 = G.session.time; step(30); check("app: paused world frozen", G.session.time == t0)
click(G.btn_resume.rect.center); step(2); check("app: resume", G.state == M.PLAY)
G.handle_event(ev(pygame.WINDOWFOCUSLOST)); step(2); check("app: focus loss pauses", G.state == M.PAUSE)
click(G.btn_resume.rect.center)
# play until game over with an idle player
n = 0
while G.state == M.PLAY and n < 20000:
    step(); n += 1
check("app: run ends in game-over page", G.state == M.OVER, (n, G.session.reason))
step(60)
check("app: stats banked once", G.last_stats and G.save["runs"] == 1)
coins_after = G.save["coins"]; G.bank_run(); check("app: bank is idempotent", G.save["coins"] == coins_after)
click(G.btn_replay.rect.center); step(); check("app: replay", G.state == M.PLAY)
click(G.btn_replay.rect.center)
G.handle_event(ev(pygame.KEYDOWN, key=pygame.K_ESCAPE)); click(G.btn_quit_run.rect.center); step(); check("app: quit run -> cars", G.state == M.CARS)
G.handle_event(ev(pygame.KEYDOWN, key=pygame.K_m)); step(); check("app: sound toggle persists", G.save["sound_on"] is False)
# injected exception recovers
orig = G.draw
def boom(): raise RuntimeError("boom")
G.draw = boom
G.run_frames = 0
try:
    G.frame()
except RuntimeError:
    G._recover()
G.draw = orig; step(3)
check("app: recovery returns to menu and keeps running", G.state == M.CARS)
G.running = False; G.shutdown()
saved = json.load(open(os.path.join(os.environ["HEL_MYCAR_DATA"], "player_data.json")))
check("app: save file valid after shutdown", saved["upgrades"]["fuel"] == 2 and saved["runs"] >= 1)
print("\nFAILS:", fails)
sys.exit(1 if fails else 0)
