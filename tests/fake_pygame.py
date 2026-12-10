"""Minimal pygame stand-in so the game logic can be smoke-tested headlessly."""
import os
import sys
import types

try:
    from PIL import Image
except Exception:  # pragma: no cover
    Image = None


class error(Exception):
    pass


QUIT, KEYDOWN, KEYUP, MOUSEBUTTONDOWN, MOUSEBUTTONUP, MOUSEMOTION = 256, 768, 769, 1025, 1026, 1024
FINGERDOWN, FINGERUP, FINGERMOTION = 1792, 1793, 1794
WINDOWFOCUSLOST = 32785
SRCALPHA, SCALED, RESIZABLE, NOFRAME, FULLSCREEN = 65536, 16384, 16, 32, 1
BLEND_RGBA_MULT = 8
for i, n in enumerate("ESCAPE RETURN KP_ENTER SPACE LEFT RIGHT UP a d n p m g LSHIFT RSHIFT".split()):
    globals()["K_" + n] = 1000 + i


class Rect:
    def __init__(self, *a):
        if len(a) == 1:
            a = tuple(a[0]) if not isinstance(a[0], Rect) else (a[0].x, a[0].y, a[0].w, a[0].h)
        if len(a) == 2:
            a = (a[0][0], a[0][1], a[1][0], a[1][1])
        self.x, self.y, self.w, self.h = [int(v) for v in a]

    left = property(lambda s: s.x)
    top = property(lambda s: s.y)
    width = property(lambda s: s.w)
    height = property(lambda s: s.h)
    right = property(lambda s: s.x + s.w, lambda s, v: setattr(s, "x", int(v) - s.w))
    bottom = property(lambda s: s.y + s.h, lambda s, v: setattr(s, "y", int(v) - s.h))
    centerx = property(lambda s: s.x + s.w // 2, lambda s, v: setattr(s, "x", int(v) - s.w // 2))
    centery = property(lambda s: s.y + s.h // 2, lambda s, v: setattr(s, "y", int(v) - s.h // 2))
    center = property(lambda s: (s.centerx, s.centery),
                      lambda s, v: (setattr(s, "centerx", v[0]), setattr(s, "centery", v[1])))
    topright = property(lambda s: (s.right, s.y), lambda s, v: (setattr(s, "right", v[0]), setattr(s, "y", int(v[1]))))
    topleft = property(lambda s: (s.x, s.y), lambda s, v: (setattr(s, "x", int(v[0])), setattr(s, "y", int(v[1]))))

    def copy(self):
        return Rect(self.x, self.y, self.w, self.h)

    def inflate(self, dx, dy):
        return Rect(self.x - dx // 2, self.y - dy // 2, self.w + dx, self.h + dy)

    def colliderect(self, o):
        return self.x < o.x + o.w and o.x < self.x + self.w and self.y < o.y + o.h and o.y < self.y + self.h

    def collidepoint(self, p):
        return self.x <= p[0] < self.x + self.w and self.y <= p[1] < self.y + self.h


class Surface:
    def __init__(self, size, flags=0):
        self.size = (int(size[0]), int(size[1]))
        self.blits = 0

    def get_size(self): return self.size
    def get_width(self): return self.size[0]
    def get_height(self): return self.size[1]
    def get_rect(self, **kw):
        r = Rect(0, 0, *self.size)
        for k, v in kw.items():
            setattr(r, k, v)
        return r
    def blit(self, src, dest, *a, **k): self.blits += 1
    def fill(self, *a, **k): pass
    def copy(self): return Surface(self.size)
    def set_alpha(self, a): pass
    def convert_alpha(self): return self
    def convert(self): return self


def _load(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if Image is not None and path.lower().endswith((".png", ".jpg")):
        return Surface(Image.open(path).size)
    return Surface((32, 32))


EVENTS = []


class Ev:
    def __init__(self, type, **kw):
        self.type = type
        self.__dict__.update(kw)


class _Sound:
    def __init__(self, p):
        if not os.path.exists(p):
            raise FileNotFoundError(p)
    def play(self, *a, **k): pass
    def set_volume(self, v): pass


class _Font:
    def __init__(self, name, size): self.s = size
    def render(self, t, aa, c): return Surface((len(t) * self.s // 2, self.s))
    def size(self, t): return (len(t) * self.s // 2, self.s)


class _Clock:
    def tick(self, fps=0): return 1000.0 / 60.0


def install():
    m = types.ModuleType("pygame")
    g = globals()
    for k, v in list(g.items()):
        if k.startswith("K_") or k.isupper() or k in ("Rect", "Surface", "error"):
            setattr(m, k, v)
    m.init = lambda: None
    m.quit = lambda: None
    m.image = types.SimpleNamespace(load=_load)
    for fn in ("scale", "smoothscale"):
        setattr(m, "_" + fn, None)
    m.transform = types.SimpleNamespace(
        scale=lambda s, size: Surface(size), smoothscale=lambda s, size: Surface(size),
        flip=lambda s, x, y: s, rotozoom=lambda s, a, z: Surface(s.size))
    noop = lambda *a, **k: None
    m.draw = types.SimpleNamespace(rect=noop, circle=noop, line=noop, lines=noop,
                                   polygon=noop, ellipse=noop, arc=noop)
    m.font = types.SimpleNamespace(Font=_Font, SysFont=lambda n, s: _Font(n, s))
    m.mixer = types.SimpleNamespace(
        init=noop, get_init=lambda: True, Sound=_Sound,
        music=types.SimpleNamespace(load=noop, play=noop, stop=noop, set_volume=noop))
    m.display = types.SimpleNamespace(
        set_mode=lambda size, flags=0: Surface(size), Info=lambda: types.SimpleNamespace(current_w=1920, current_h=1080),
        set_caption=noop, set_icon=noop, flip=noop, update=noop)
    m.time = types.SimpleNamespace(Clock=_Clock)
    m.event = types.SimpleNamespace(get=lambda: [EVENTS.pop(0) for _ in range(len(EVENTS))])
    m.mouse = types.SimpleNamespace(get_pos=lambda: (0, 0))
    m.Ev = Ev
    sys.modules["pygame"] = m
    return m
