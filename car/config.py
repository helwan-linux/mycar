"""Game constants. Everything tunable lives here."""

WIDTH, HEIGHT = 288, 512
SCREEN = (WIDTH, HEIGHT)
FPS = 60
MAX_DT = 3.0            # never simulate more than 3 frames (@60fps) in one step

# Road ---------------------------------------------------------------------
LANE_CENTERS = [74, 119, 166, 214]
NUM_LANES = len(LANE_CENTERS)
PLAYER_MIN_X = 40       # left edge limit of player's rect
PLAYER_MAX_X = 250      # right edge limit of player's rect
PLAYER_Y = HEIGHT - 124
CAR_SIZE = (48, 82)
PLAYER_HIT_INSET = (18, 26)     # shrink of the visible rect -> fair hitbox
OBSTACLE_HIT_INSET = (14, 18)

# Movement (pixels per frame @60fps) ---------------------------------------
BASE_SPEED = 3.8
SPEED_PER_LEVEL = 0.40
MAX_BASE_SPEED = 8.4
NITRO_MULT = 1.38
ONCOMING_FACTOR = (1.0, 1.10)   # oncoming cars move a bit faster than the road
STEER_SPEED = 4.6
STEER_SMOOTH = 0.34
METERS_PER_PIXEL = 0.05

# Progress -----------------------------------------------------------------
METERS_PER_LEVEL = 450
WAVE_INTERVAL_START = 1.9      # seconds between obstacle waves
WAVE_INTERVAL_MIN = 0.78
WAVE_INTERVAL_STEP = 0.10

# Health / chase -----------------------------------------------------------
BASE_HEARTS = 3
MAX_HEARTS_CAP = 7
INVULN_TIME = 1.7
CRASH_SLOW_TIME = 0.9
CRASH_HEAT = 18.0
HEAT_MAX = 100.0
HEAT_BASE = 1.6                 # heat per second at level 1
HEAT_PER_LEVEL = 0.35
HEAT_MAX_RATE = 6.0
HEAT_NITRO_COOL = 16.0          # per second while nitro is burning
HEAT_NEAR_MISS = 6.0
HEAT_COIN = 1.2
HEAT_RARE_COIN = 5.0

# Fuel ---------------------------------------------------------------------
BASE_FUEL = 100
FUEL_PER_LEVEL = 25
FUEL_DRAIN = 1.25               # per second
FUEL_DRAIN_PER_LEVEL = 0.05     # drain multiplier growth per level
FUEL_PICKUP = 32
EFFICIENCY_PER_LEVEL = 0.08     # drain reduction per upgrade level

# Nitro --------------------------------------------------------------------
BASE_NITRO = 100
NITRO_PER_LEVEL = 30
NITRO_DRAIN = 34.0              # per second
NITRO_RECHARGE = 7.0            # per second when idle
NITRO_MIN_START = 18.0
NITRO_NEAR_MISS_BONUS = 9.0

# Scoring ------------------------------------------------------------------
COIN_POINTS = 10
NEAR_MISS_GAP = 10              # pixels of clearance that count as a near miss
COMBO_WINDOW = 3.2              # seconds
COMBO_MAX = 6

# Upgrades -----------------------------------------------------------------
MAX_UPGRADE_LEVEL = 5
UPGRADE_COSTS = [60, 120, 210, 340]     # cost to go from level n -> n+1
UPGRADES = [
    ("fuel",       "Fuel Tank",    "Max fuel"),
    ("nitro",      "Nitro Tank",   "Nitro capacity"),
    ("efficiency", "Efficiency",   "Less fuel burned"),
    ("armor",      "Armor",        "Extra hearts"),
]

# Colours ------------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 20)
GOLD = (255, 215, 0)
YELLOW = (255, 235, 59)
RED = (235, 40, 40)
GREEN = (60, 220, 90)
BLUE = (30, 144, 255)
GREY = (120, 120, 130)
ORANGE = (255, 150, 30)
PANEL = (12, 14, 30)
