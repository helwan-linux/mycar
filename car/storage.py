"""Persistent player data.

Design goals
* never crash because of a missing / corrupt / read-only save file
* atomic writes (write temp file, then rename) + one backup copy
* data lives in a per-user folder, NOT next to the game, so it still works
  when the game is installed system-wide (e.g. /usr/share/hel-mycar)
"""
import json
import os
import shutil
import sys

import config

SAVE_NAME = "player_data.json"
OLD_SETTINGS_NAME = "game_settings.json"
SAVE_VERSION = 2

UPGRADE_KEYS = [u[0] for u in config.UPGRADES]


def _default_data():
    return {
        "version": SAVE_VERSION,
        "player_name": "Racer",
        "coins": 0,
        "car_type": 0,
        "high_score": 0,          # best score (points)
        "best_distance": 0.0,     # best distance in km
        "dodged": 0,              # lifetime obstacles dodged
        "runs": 0,
        "sound_on": True,
        "seen_help": False,
        "upgrades": {k: 1 for k in UPGRADE_KEYS},
    }


def _num(value, default, lo, hi, as_int=False):
    try:
        if isinstance(value, bool):
            raise ValueError
        value = float(value)
        if value != value or value in (float("inf"), float("-inf")):
            raise ValueError
    except (TypeError, ValueError):
        return default
    value = max(lo, min(hi, value))
    return int(value) if as_int else value


def sanitize(raw, num_cars=8):
    """Turn *anything* loaded from disk into a valid save dict."""
    data = _default_data()
    if not isinstance(raw, dict):
        return data

    name = raw.get("player_name")
    if isinstance(name, str) and name.strip():
        data["player_name"] = name.strip()[:16]

    data["coins"] = _num(raw.get("coins"), 0, 0, 10 ** 9, True)
    data["car_type"] = _num(raw.get("car_type"), 0, 0, max(0, num_cars - 1), True)
    data["dodged"] = _num(raw.get("dodged"), 0, 0, 10 ** 9, True)
    data["runs"] = _num(raw.get("runs"), 0, 0, 10 ** 9, True)
    data["high_score"] = _num(raw.get("high_score"), 0, 0, 10 ** 9, True)
    data["best_distance"] = round(_num(raw.get("best_distance"), 0.0, 0.0, 10 ** 6), 3)
    data["sound_on"] = bool(raw.get("sound_on", True))
    data["seen_help"] = bool(raw.get("seen_help", False))

    ups = raw.get("upgrades")
    if isinstance(ups, dict):
        for k in UPGRADE_KEYS:
            data["upgrades"][k] = _num(ups.get(k), 1, 1, config.MAX_UPGRADE_LEVEL, True)
    return data


def _migrate_v1(raw, settings):
    """Old format: high_score was a distance in km, upgrades were in game_settings.json."""
    out = dict(raw)
    if raw.get("version", 1) < 2 and "upgrades" not in raw:
        try:
            out["best_distance"] = float(raw.get("high_score", 0.0))
        except (TypeError, ValueError):
            out["best_distance"] = 0.0
        out["high_score"] = int(out["best_distance"] * 1000)
        ups = {k: 1 for k in UPGRADE_KEYS}
        if isinstance(settings, dict):
            ups["fuel"] = settings.get("FUEL_UPGRADE_LEVEL", 1)
            ups["nitro"] = settings.get("NITRO_UPGRADE_LEVEL", 1)
            ups["efficiency"] = settings.get("EFFICIENCY_LEVEL", 1)
        out["upgrades"] = ups
        out["seen_help"] = False
    return out


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, UnicodeDecodeError):
        return None


def user_data_dir():
    """Pick a per-user writable folder (honours HEL_MYCAR_DATA for tests)."""
    override = os.environ.get("HEL_MYCAR_DATA")
    if override:
        return override
    home = os.path.expanduser("~")
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or home
    elif sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    return os.path.join(base, "hel-mycar")


class SaveManager:
    def __init__(self, game_dir, num_cars=8, data_dir=None):
        self.game_dir = game_dir
        self.num_cars = num_cars
        self.dir = None
        self.writable = False
        self.last_error = None
        self._pick_dir(data_dir or user_data_dir())
        self.data = self._load()

    # -- location ------------------------------------------------------
    def _pick_dir(self, preferred):
        for candidate in (preferred, self.game_dir):
            try:
                os.makedirs(candidate, exist_ok=True)
                probe = os.path.join(candidate, ".write_test")
                with open(probe, "w") as f:
                    f.write("x")
                os.remove(probe)
                self.dir = candidate
                self.writable = True
                return
            except OSError as e:
                self.last_error = e
        self.dir = None       # run without persistence rather than crash
        self.writable = False

    @property
    def path(self):
        return os.path.join(self.dir, SAVE_NAME) if self.dir else None

    # -- load ----------------------------------------------------------
    def _load(self):
        candidates = []
        if self.path:
            candidates += [self.path, self.path + ".bak"]
        user_files_exist = any(os.path.exists(p) for p in candidates)
        if not user_files_exist:
            candidates.append(os.path.join(self.game_dir, SAVE_NAME))   # first run: bundled seed
        for p in candidates:
            raw = _read_json(p)
            if isinstance(raw, dict):
                settings = None
                if raw.get("version", 1) < 2 and "upgrades" not in raw:
                    settings = _read_json(os.path.join(self.game_dir, OLD_SETTINGS_NAME))
                    raw = _migrate_v1(raw, settings)
                return sanitize(raw, self.num_cars)
        return _default_data()

    # -- save ----------------------------------------------------------
    def save(self):
        """Atomic save. Returns True on success, never raises."""
        if not self.writable or not self.path:
            return False
        tmp = self.path + ".tmp"
        try:
            payload = json.dumps(sanitize(self.data, self.num_cars), indent=2)
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(payload)
                f.flush()
                try:
                    os.fsync(f.fileno())
                except OSError:
                    pass
            if os.path.exists(self.path):
                try:
                    shutil.copyfile(self.path, self.path + ".bak")
                except OSError:
                    pass
            os.replace(tmp, self.path)
            return True
        except (OSError, ValueError, TypeError) as e:
            self.last_error = e
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False

    # -- helpers used by the game --------------------------------------
    def __getitem__(self, key):
        return self.data[key]

    def __setitem__(self, key, value):
        self.data[key] = value

    def upgrade_level(self, key):
        return self.data["upgrades"].get(key, 1)

    def upgrade_cost(self, key):
        """Cost of the next level, or None if maxed."""
        lvl = self.upgrade_level(key)
        if lvl >= config.MAX_UPGRADE_LEVEL:
            return None
        return config.UPGRADE_COSTS[lvl - 1]

    def buy_upgrade(self, key):
        """Returns 'ok', 'max' or 'poor'."""
        cost = self.upgrade_cost(key)
        if cost is None:
            return "max"
        if self.data["coins"] < cost:
            return "poor"
        self.data["coins"] -= cost
        self.data["upgrades"][key] += 1
        self.save()
        return "ok"
