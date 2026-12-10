"""Asset loading with caching and safe fallbacks.

Nothing in here is allowed to raise because a file is missing: a missing image
becomes a coloured placeholder, a missing sound becomes silence, and a missing
audio device simply disables sound.
"""
import os

import pygame

import config


class _SilentSound:
    def play(self, *a, **k):
        pass

    def stop(self):
        pass

    def set_volume(self, *a):
        pass


class Assets:
    def __init__(self, base_dir):
        self.base = base_dir
        self._images = {}
        self._fonts = {}
        self._text = {}
        self._sounds = {}
        self.audio_ok = False
        self.sound_on = True
        self.music_ok = False
        self._init_audio()

    # ------------------------------------------------------------ paths
    def path(self, *parts):
        return os.path.join(self.base, *parts)

    # ----------------------------------------------------------- images
    def image(self, rel, size=None, flip=(False, False), fallback=(200, 60, 200)):
        key = (rel, size, flip)
        img = self._images.get(key)
        if img is not None:
            return img
        try:
            img = pygame.image.load(self.path(*rel.split("/")))
            try:
                img = img.convert_alpha()
            except pygame.error:
                pass
        except Exception:
            w, h = size or (32, 32)
            img = pygame.Surface((w, h), pygame.SRCALPHA)
            img.fill(fallback + (255,))
        if flip[0] or flip[1]:
            img = pygame.transform.flip(img, flip[0], flip[1])
        if size and img.get_size() != tuple(size):
            try:
                img = pygame.transform.smoothscale(img, size)
            except (ValueError, pygame.error):
                img = pygame.transform.scale(img, size)
        self._images[key] = img
        return img

    def tinted(self, rel, size, color):
        key = ("tint", rel, size, color)
        img = self._images.get(key)
        if img is None:
            base = self.image(rel, size).copy()
            base.fill(color + (255,), special_flags=pygame.BLEND_RGBA_MULT)
            self._images[key] = img = base
        return img

    def overlay(self, color_rgba, size=(config.WIDTH, config.HEIGHT)):
        key = ("overlay", color_rgba, size)
        surf = self._images.get(key)
        if surf is None:
            surf = pygame.Surface(size, pygame.SRCALPHA)
            surf.fill(color_rgba)
            self._images[key] = surf
        return surf

    # ------------------------------------------------------------ fonts
    def font(self, size):
        f = self._fonts.get(size)
        if f is None:
            try:
                f = pygame.font.Font(None, size)     # bundled font: no system scan
            except Exception:
                f = pygame.font.SysFont("arial", size)
            self._fonts[size] = f
        return f

    def text(self, txt, size, color=config.WHITE, shadow=True):
        key = (txt, size, color, shadow)
        surf = self._text.get(key)
        if surf is None:
            if len(self._text) > 500:
                self._text.clear()
            f = self.font(size)
            main = f.render(txt, True, color)
            if shadow:
                w, h = main.get_size()
                surf = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
                surf.blit(f.render(txt, True, (0, 0, 0)), (2, 2))
                surf.blit(main, (0, 0))
            else:
                surf = main
            self._text[key] = surf
        return surf

    def draw_text(self, win, txt, size, pos, color=config.WHITE, anchor="topleft",
                  shadow=True):
        surf = self.text(str(txt), size, color, shadow)
        rect = surf.get_rect()
        setattr(rect, anchor, pos)
        win.blit(surf, rect)
        return rect

    def wrap(self, txt, size, max_w):
        words, lines, cur = txt.split(), [], ""
        f = self.font(size)
        for w in words:
            test = (cur + " " + w).strip()
            if f.size(test)[0] <= max_w or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        return lines

    # ------------------------------------------------------------ audio
    def _init_audio(self):
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self.audio_ok = True
        except Exception:
            self.audio_ok = False

    def load_sounds(self):
        names = {
            "click": "click.mp3", "coin": "coin.mp3", "fuel": "fuel.wav",
            "start": "start.mp3", "restart": "restart.mp3", "crash": "crash.wav",
            "nearmiss": "nearmiss.wav", "nitro": "nitro.wav", "warn": "warn.wav",
            "levelup": "levelup.wav", "heart": "heart.wav",
        }
        for key, fname in names.items():
            snd = _SilentSound()
            if self.audio_ok:
                try:
                    snd = pygame.mixer.Sound(self.path("Sounds", fname))
                    snd.set_volume(0.7)
                except Exception:
                    snd = _SilentSound()
            self._sounds[key] = snd
        if self.audio_ok:
            try:
                pygame.mixer.music.load(self.path("Sounds", "mixkit-tech-house-vibes-130.mp3"))
                pygame.mixer.music.set_volume(0.5)
                self.music_ok = True
            except Exception:
                self.music_ok = False

    def play(self, name):
        if self.sound_on:
            snd = self._sounds.get(name)
            if snd is not None:
                try:
                    snd.play()
                except Exception:
                    pass

    def set_sound(self, on):
        self.sound_on = bool(on)
        if self.music_ok:
            try:
                if self.sound_on:
                    pygame.mixer.music.play(loops=-1)
                else:
                    pygame.mixer.music.stop()
            except Exception:
                pass

    def music_volume(self, vol):
        if self.music_ok:
            try:
                pygame.mixer.music.set_volume(vol)
            except Exception:
                pass
