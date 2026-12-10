"""Camera + drawing: table, walls, scoreboard, 3D pixel-text banners, particles, puck, paddles.

Boxes (table, walls, scoreboard LEDs, letters, confetti...) go through BoxBatch = 1 draw call.
Cylinders (puck, paddles, centre circle) use the normal per-object shader."""
import colorsys
import math
import os
import random
import numpy as np
from OpenGL.GL import glClearColor, glClear, GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT
from shader import Shader
from mesh import CylinderMesh
from batch import BoxBatch
from font import FONT
from mathutils import perspective, look_at, translate, scale
from game import W, L, GOAL_W, PUCK_R, PAD_R
from effects import BLUE, RED, PLAYER_COLORS

BG = (0.06, 0.07, 0.10)
TABLE = (0.70, 0.80, 0.90)
WALL_COL = (0.20, 0.28, 0.45)
FRAME = (0.18, 0.20, 0.26)
SLOT = (0.04, 0.04, 0.06)
GHOST = (0.10, 0.10, 0.13)
HOT = (1.00, 0.55, 0.10)
GOLD = (1.00, 0.85, 0.20)
AMBER = (1.00, 0.70, 0.15)
SEG = {0: "abcdef", 1: "bc", 2: "abdeg", 3: "abcdg", 4: "bcfg",
       5: "acdfg", 6: "acdefg", 7: "abc", 8: "abcdefg", 9: "abcdfg"}


def _mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


class Renderer:
    def __init__(self, ai_mode):
        base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
        self.basic = Shader(os.path.join(base, "basic.vert"), os.path.join(base, "basic.frag"))
        self.batch_shader = Shader(os.path.join(base, "batch.vert"), os.path.join(base, "batch.frag"))
        self.cyl = CylinderMesh()
        self.boxes = BoxBatch()
        self.labels = ("YOU", "AI") if ai_mode else ("P1", "P2")
        self.eye = np.array([0.0, 14.0, 14.0], dtype=np.float32)
        self.target = np.array([0.0, 0.5, -2.0], dtype=np.float32)
        self.view = look_at(self.eye, self.target, (0.0, 1.0, 0.0))   # un-shaken: used for mouse picking
        self.proj = np.identity(4, dtype=np.float32)
        self._t = 0.0

    def set_camera(self, aspect):
        self.proj = perspective(58.0, aspect, 0.1, 200.0)

    # ---- small helpers ----------------------------------------------
    def _phi(self, origin):
        """Tilt that makes a vertical panel at `origin` face the camera."""
        return -math.atan2(self.eye[1] - origin[1], self.eye[2] - origin[2])

    def _pbox(self, o, phi, local, size, color):
        """Box in a tilted panel's own coordinates (u right, v up, w toward viewer)."""
        c, s = math.cos(phi), math.sin(phi)
        lx, ly, lz = local
        self.boxes.add((o[0] + lx, o[1] + c * ly - s * lz, o[2] + s * ly + c * lz), size, color, phi)

    def _text(self, o, phi, text, u0, v0, px, color_fn, wave_amp=0.0):
        x0 = u0 - (6 * len(text) - 1) * px / 2
        for ci, ch in enumerate(text):
            glyph = FONT.get(ch)
            if not glyph:
                continue
            col = color_fn(ci)
            dy = wave_amp * math.sin(self._t * 8.0 + ci * 0.7)
            for r, row in enumerate(glyph):
                for c, bit in enumerate(row):
                    if bit == "#":
                        self._pbox(o, phi, (x0 + (ci * 6 + c + 0.5) * px, v0 + (3 - r) * px + dy, 0.0),
                                   (px, px, px * 0.8), col)

    def _pdigit(self, o, phi, u0, v0, value, color, w, h, t, k=1.0, ghost=True):
        seg = {"a": (0, h / 2, w, t), "b": (w / 2, h / 4, t, h / 2), "c": (w / 2, -h / 4, t, h / 2),
               "d": (0, -h / 2, w, t), "e": (-w / 2, -h / 4, t, h / 2),
               "f": (-w / 2, h / 4, t, h / 2), "g": (0, 0, w, t)}
        if ghost:
            for name in "abcdefg":
                u, v, su, sv = seg[name]
                self._pbox(o, phi, (u0 + k * u, v0 + k * v, 0.14), (k * su, k * sv, 0.06), GHOST)
        for name in SEG[max(0, min(9, value))]:
            u, v, su, sv = seg[name]
            self._pbox(o, phi, (u0 + k * u, v0 + k * v, 0.2), (k * su, k * sv, 0.08), color)

    # ---- frame -------------------------------------------------------
    def render(self, game, fx):
        self._t = fx.t
        glClearColor(*BG, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

        if fx.shake > 0.002:                                          # camera shake on goals
            off = np.array([random.uniform(-1, 1), random.uniform(-1, 1) * 0.7, 0.0],
                           dtype=np.float32) * fx.shake * 0.6
            view = look_at(self.eye + off, self.target + off * 0.3, (0.0, 1.0, 0.0))
        else:
            view = self.view

        for sh in (self.basic, self.batch_shader):
            sh.use()
            sh.set_mat4("uView", view)
            sh.set_mat4("uProjection", self.proj)
            sh.set_vec3("uViewPos", self.eye)
            sh.set_vec3("uLightDir", (-0.3, -1.0, -0.5))
            sh.set_vec3("uFogColor", BG)
            sh.set_float("uFogStart", 80.0)
            sh.set_float("uFogEnd", 200.0)
            sh.set_float("uSat", fx.sat)            # washed-out look when you lose
            sh.set_float("uBright", fx.bright)

        self.boxes.begin()
        self._world(game, fx)
        self._scoreboard(game, fx)
        self._banner(fx)
        self._particles(fx)
        self.batch_shader.use()
        self.boxes.draw()

        self.basic.use()
        self._cylinders(game, fx)

    # ---- pieces ------------------------------------------------------
    def _world(self, game, fx):
        b = self.boxes
        sign, glow = fx.goal_glow()
        scorer = PLAYER_COLORS[fx.goal_who] if fx.goal_who is not None else TABLE

        b.add((0, -0.8, 0), (60, 0.2, 60), (0.12, 0.13, 0.16))
        b.add((0, -0.15, 0), (W, 0.3, L), _mix(TABLE, scorer, 0.15 * glow))
        for sgn in (-1, 1):                                           # goal slots flash for the scorer
            col = _mix(SLOT, scorer, glow) if sgn == sign else SLOT
            b.add((0, -0.15, sgn * (L / 2 + 1.5)), (GOAL_W, 0.3, 3.0), col)
        b.add((0, 0.005, 0), (W, 0.01, 0.12), RED)                    # centre line
        for w in game.walls:                                          # same AABBs used for collision
            b.add(w.center, w.size, WALL_COL)

        for r in fx.rings:                                            # goal shockwave
            x, z, age, color = r
            radius, size = age * 7.0, 0.3 * (1.0 - age / 0.9)
            for k in range(28):
                a = 2 * math.pi * k / 28
                b.add((x + radius * math.cos(a), 0.12, z + radius * math.sin(a)), (size, 0.08, size), color)

    def _scoreboard(self, game, fx):
        o = (0.0, 3.4, -11.6)
        phi = self._phi(o)
        self._pbox(o, phi, (0, 0, -0.05), (12.4, 4.4, 0.2), FRAME)
        self._pbox(o, phi, (0, 0, 0.08), (11.8, 3.8, 0.1), (0.03, 0.03, 0.05))
        for sx in (-1, 1):                                            # support posts
            self.boxes.add((sx * 4.8, 0.6, -11.9), (0.5, 2.6, 0.5), FRAME)

        led = ((0.30, 0.65, 1.00), (1.00, 0.30, 0.30))
        for i, u0 in enumerate((-2.9, 2.9)):
            col = led[i]
            if fx.over_age is not None and fx.winner == i and int(fx.t * 4) % 2 == 0:
                col = GOLD                                            # winner's score blinks gold
            self._text(o, phi, self.labels[i], u0, 1.4, 0.11, lambda _i, c=col: c)
            self._pdigit(o, phi, u0, -0.1, game.scores[i], col, 1.3, 2.1, 0.26, fx.digit_scale(i))
            n = game.win_score                                        # progress pips toward winning
            for j in range(n):
                u = u0 + (j - (n - 1) / 2) * 0.55
                if j < game.scores[i]:
                    self._pbox(o, phi, (u, -1.55, 0.2), (0.3, 0.3, 0.1), col)
                else:
                    self._pbox(o, phi, (u, -1.55, 0.15), (0.2, 0.2, 0.06), GHOST)

        secs = int(game.match_time)                                   # match clock MM:SS
        digits = [min(99, secs // 60) // 10, min(99, secs // 60) % 10, (secs % 60) // 10, secs % 10]
        for u, d in zip((-1.05, -0.45, 0.45, 1.05), digits):
            self._pdigit(o, phi, u, 0.15, d, AMBER, 0.42, 0.78, 0.1)
        if game.paused or secs % 2 == 0:
            for dv in (-0.2, 0.2):
                self._pbox(o, phi, (0, 0.15 + dv, 0.2), (0.1, 0.1, 0.08), AMBER)

    def _banner(self, fx):
        bn = fx.banner
        if not bn:
            return
        sc = fx.banner_scale()
        if sc <= 0.01:
            return
        text, kind = bn["text"], bn["kind"]
        px = min(0.26, 9.0 / (6 * len(text) - 1)) * sc
        o = (0.0, 2.8, -1.5)
        phi = self._phi(o)
        v0 = -0.35 * min(1.0, bn["age"]) if kind == "lose" else 0.0   # losers' banner sinks

        if kind == "win":
            color_fn = lambda i: colorsys.hsv_to_rgb((fx.t * 0.4 + i * 0.07) % 1.0, 0.8, 1.0)
        else:
            color_fn = lambda i, c=bn["color"]: c
        self._text(o, phi, text, 0.0, v0, px, color_fn, wave_amp=(0.15 if kind == "win" else 0.04) * sc)
        if kind in ("win", "lose") and bn["age"] > 1.5 and int(bn["age"] * 2) % 2 == 0:
            self._text(o, phi, "PRESS R", 0.0, v0 - 3.5 * px - 0.8, 0.1, lambda i: (1.0, 1.0, 1.0))

    def _particles(self, fx):
        for p in fx.particles:
            if p.kind == "confetti":
                size = (p.size, p.size * 0.12, p.size * 1.4)
            elif p.kind == "spark":
                s = p.size * min(1.0, p.life * 3.0)
                size = (s, s, s)
            else:
                size = (0.04, 0.4, 0.04)
            self.boxes.add((p.x, p.y, p.z), size, p.color, p.ang, p.ang * 0.7)

    def _disc(self, x, y, z, radius, height, color):
        self.basic.set_mat4("uModel", translate(x, y, z) @ scale(radius, height, radius))
        self.basic.set_vec3("uColor", color)
        self.cyl.draw()

    def _cylinders(self, game, fx):
        self._disc(0, 0.005, 0, 1.3, 0.01, RED)                       # centre circle
        self._disc(0, 0.0075, 0, 1.18, 0.015, TABLE)

        vx, vz = game.puck_vel
        speed = math.hypot(vx, vz)
        heat = min(1.0, speed / 22.0)
        n = len(game.trail)
        if speed > 4.0:
            for i, (tx, tz) in enumerate(game.trail):
                f = (i + 1) / n
                self._disc(tx, 0.025, tz, PUCK_R * 0.85 * f, 0.02, _mix(TABLE, HOT, f * heat))
        self._disc(game.puck[0], 0.075, game.puck[1], PUCK_R, 0.15, _mix((0.07, 0.07, 0.09), HOT, heat * 0.8))

        for i, col in ((0, BLUE), (1, RED)):
            dy, ys = fx.paddle_anim(i)                                # hop when winning, squash when losing
            x, z = game.paddles[i]
            self._disc(x, 0.10 * ys + dy, z, PAD_R, 0.20 * ys, col)
            self._disc(x, 0.30 * ys + dy, z, PAD_R * 0.42, 0.30 * ys, tuple(min(1, c + 0.3) for c in col))

    def delete(self):
        self.boxes.delete()
        self.cyl.delete()
        self.basic.delete()
        self.batch_shader.delete()
