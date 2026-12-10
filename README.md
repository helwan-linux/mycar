# Helwan MyCar – High-Speed Pursuit 🏎️🚓

A 2D arcade racer built with pygame. Dodge traffic, burn nitro, grab fuel and coins,
and stay ahead of the police.

```
pip install pygame
python car/main.py          # works from any folder
```

## How to play
| Action | Touch | Keyboard |
|---|---|---|
| Steer | hold left / right half of the screen | ← → or A / D |
| Nitro | hold the round button (bottom right) | Space / ↑ / Shift |
| Pause | pause icon (top right) | Esc or P |
| Sound | speaker icon | M |

* **Hearts** – each crash costs one. 0 hearts = wrecked.
* **Heat** – the police close in over time. 100% = busted. Nitro, coins and near misses cool it down; crashes heat it up.
* **Near miss** – squeeze past traffic (< 10 px) to chain combos, earn bonus points and refill nitro.
* **Fuel** – constantly drains. Collect fuel cans (they appear more often when you are low).
* **Garage** – spend coins on 4 upgrades × 5 levels: fuel tank, nitro tank, efficiency, armor (extra hearts).
* The world gets faster and denser each level and changes from day to sunset to night.

## What changed vs. the original (stability)
* Police car now really chases (it never appeared on screen before).
* Touch controls complete – the old version needed keyboard gears (A/S/D/B), impossible on a phone.
* Nitro is a real, upgradeable resource (the old nitro upgrade had no effect).
* Obstacles spawn by timer, always leave a free lane (old `counter % N` skipped spawns).
* Frame-rate independent (delta-time), runs the same at 30 / 60 / 144 fps.
* Images/fonts/sounds cached (no disk loading while playing); no `SysFont` scan.
* Save file: atomic write, backup, validation, migration; stored per-user
  (`~/.local/share/hel-mycar`, `%APPDATA%`, …) so it works when installed in `/usr/share`.
  Saved once per run instead of 30× per second.
* Missing images / sounds / audio device never crash the game; any unexpected
  error is logged to `crash.log` and the game returns to the menu with progress saved.
* Auto-pause when the window loses focus or the app goes to background.

## Tests
```
python tests/test_all.py        # uses real pygame if installed, otherwise a built-in stub
python tests/tune.py            # difficulty simulation with bot players
```

---

## بالعربي
لعبة سباق ومطاردة. تفادى السيارات، استخدم النيترو، اجمع الوقود والعملات واهرب من الشرطة.
التحكم باللمس: اضغط على نص الشاشة اليمين أو اليسار للتوجيه، وزر النيترو الدائري تحت يمين الشاشة.
الحفظ بيتم تلقائياً في مجلد المستخدم.
