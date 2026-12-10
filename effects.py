"""All animation state: particles, shockwave, camera shake, banner, win/lose scenes.
Pure Python (no OpenGL) so it is easy to test. The renderer just reads it."""
import math
import random
from game import W, L

BLUE = (0.25, 0.60, 1.00)
RED = (1.00, 0.30, 0.30)
PLAYER_COLORS = (BLUE, RED)
CONFETTI = [(1.0, 0.3, 0.3), (0.3, 0.8, 1.0), (1.0, 0.85, 0.2), (0.4, 1.0, 0.5),
            (1.0, 0.5, 0.9), (1.0, 1.0, 1.0)]
GOAL_BANNER_TIME = 1.6
WIN_DELAY = 1.0                 # wait for the goal animation before the win/lose scene


class Particle:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "life", "size", "color", "ang", "spin", "kind")

    def __init__(self, x, y, z, vx, vy, vz, life, size, color, kind, spin=0.0):
        self.x, self.y, self.z = x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.life, self.size, self.color, self.kind = life, size, color, kind
        self.ang, self.spin = random.uniform(0, 6.28), spin


def _ground(x, z):
    return 0.03 if abs(x) < W / 2 and abs(z) < L / 2 else -0.65


class Effects:
    MAX_PARTICLES = 240

    def __init__(self, ai_mode):
        self.ai_mode = ai_mode
        self.reset()

    def reset(self):
        self.t = 0.0
        self.particles = []
        self.rings = []                 # [x, z, age, color]
        self.shake = 0.0
        self.banner = None              # dict(text, kind, color, age, ttl)
        self.pop = [9.0, 9.0]           # seconds since each score changed
        self.goal_who, self.goal_age = None, 99.0
        self.win_pending = None         # [who, countdown]
        self.winner, self.over_age, self.over_kind = None, None, None
        self.sat, self.bright = 1.0, 1.0
        self._rain_acc = 0.0

    # ---- triggers ----------------------------------------------------
    def on_goal(self, who):
        color = PLAYER_COLORS[who]
        zg = (L / 2 + 0.6) if who == 1 else -(L / 2 + 0.6)      # goal that was just hit
        dirz = -1.0 if who == 1 else 1.0
        for _ in range(70):
            c = tuple(min(1.0, ch + random.uniform(0, 0.5)) for ch in color)
            self._add(Particle(random.uniform(-1.3, 1.3), random.uniform(0.2, 0.8), zg,
                               random.uniform(-6, 6), random.uniform(3, 10), dirz * random.uniform(2, 9),
                               random.uniform(0.7, 1.4), random.uniform(0.10, 0.20), c, "spark"))
        self.rings.append([0.0, zg, 0.0, color])
        self.shake = 0.55
        self.pop[who] = 0.0
        self.goal_who, self.goal_age = who, 0.0
        self.banner = {"text": "GOAL!", "kind": "goal", "color": color, "age": 0.0, "ttl": GOAL_BANNER_TIME}

    def on_win(self, who):
        self.win_pending = [who, WIN_DELAY]

    def _start_over(self, who):
        self.winner, self.over_age = who, 0.0
        lose = self.ai_mode and who == 1
        self.over_kind = "lose" if lose else "win"
        if lose:
            text, color = "YOU LOSE", (0.95, 0.15, 0.15)
        elif self.ai_mode:
            text, color = "YOU WIN!", (1.0, 0.85, 0.2)
        else:
            text, color = f"PLAYER {who + 1} WINS!", (1.0, 0.85, 0.2)
        self.banner = {"text": text, "kind": self.over_kind, "color": color, "age": 0.0, "ttl": None}
        if not lose:
            for _ in range(110):                                 # confetti cannons from both sides
                side = random.choice((-1, 1))
                self._confetti(side * (W / 2 + 1.0), random.uniform(0.3, 1.0), random.uniform(-5, 5),
                               -side * random.uniform(2, 6), random.uniform(7, 13), random.uniform(-2, 2),
                               who)
            self.shake = 0.25

    # ---- helpers -----------------------------------------------------
    def _add(self, p):
        if len(self.particles) >= self.MAX_PARTICLES:
            self.particles.pop(0)
        self.particles.append(p)

    def _confetti(self, x, y, z, vx, vy, vz, who):
        color = PLAYER_COLORS[who] if random.random() < 0.3 else random.choice(CONFETTI)
        self._add(Particle(x, y, z, vx, vy, vz, random.uniform(4, 7), random.uniform(0.12, 0.22),
                           color, "confetti", spin=random.uniform(-9, 9)))

    # ---- per-frame ---------------------------------------------------
    def update(self, dt):
        self.t += dt
        self.goal_age += dt
        self.pop[0] += dt
        self.pop[1] += dt
        self.shake = 0.0 if self.shake < 0.003 else self.shake * math.exp(-5.0 * dt)

        if self.win_pending:
            self.win_pending[1] -= dt
            if self.win_pending[1] <= 0:
                who, self.win_pending = self.win_pending[0], None
                self._start_over(who)

        if self.banner:
            self.banner["age"] += dt
            ttl = self.banner["ttl"]
            if ttl is not None and self.banner["age"] > ttl:
                self.banner = None

        if self.over_age is not None:
            self.over_age += dt
            self._emit_over_rain(dt)

        for r in self.rings:
            r[2] += dt
        self.rings = [r for r in self.rings if r[2] < 0.9]

        alive = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.kind == "spark":
                p.vy -= 16.0 * dt
            elif p.kind == "confetti":
                p.vy = max(p.vy - 4.0 * dt, -2.5)
                drag = max(0.0, 1.0 - 0.9 * dt)
                p.vx *= drag
                p.vz *= drag
            else:                                   # rain
                p.vy -= 30.0 * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.z += p.vz * dt
            p.ang += p.spin * dt
            g = _ground(p.x, p.z)
            if p.y < g:
                if p.kind == "rain":
                    continue
                p.y = g
                if p.kind == "spark":
                    p.vy = -p.vy * 0.45
                    p.vx *= 0.7
                    p.vz *= 0.7
                else:
                    p.vx = p.vy = p.vz = 0.0
                    p.spin = 0.0
            alive.append(p)
        self.particles = alive

        target_sat, target_bright = (0.25, 0.7) if self.over_kind == "lose" else (1.0, 1.0)
        k = min(1.0, 3.0 * dt)
        self.sat += (target_sat - self.sat) * k
        self.bright += (target_bright - self.bright) * k

    def _emit_over_rain(self, dt):
        rate = 45.0 if self.over_kind == "win" else 30.0
        self._rain_acc += rate * dt
        while self._rain_acc >= 1.0:
            self._rain_acc -= 1.0
            x, z = random.uniform(-W / 2 - 2, W / 2 + 2), random.uniform(-L / 2, L / 2)
            if self.over_kind == "win":
                self._confetti(x, random.uniform(8, 11), z, random.uniform(-0.5, 0.5), 0.0,
                               random.uniform(-0.5, 0.5), self.winner)
            else:
                self._add(Particle(x, random.uniform(9, 12), z, 0.0, -6.0, 0.0, 2.0, 0.04,
                                   (0.35, 0.4, 0.55), "rain"))

    # ---- queries used by the renderer -------------------------------
    def digit_scale(self, i):
        t = self.pop[i]
        return 1.0 + 0.7 * math.exp(-6.0 * t) * math.cos(10.0 * t)

    def banner_scale(self):
        b = self.banner
        if not b:
            return 0.0
        a = b["age"]
        s = 1.0 - math.exp(-8.0 * a) * math.cos(14.0 * a)      # elastic pop-in
        if b["ttl"] is not None and a > b["ttl"] - 0.25:        # shrink away
            s *= max(0.0, (b["ttl"] - a) / 0.25)
        return max(0.0, s)

    def paddle_anim(self, i):
        """(height offset, vertical scale) for paddle i."""
        if self.over_age is None:
            return 0.0, 1.0
        if i == self.winner:
            return abs(math.sin(self.over_age * 5.5)) * 1.1, 1.0      # victory hops
        return 0.0, 1.0 - 0.55 * min(1.0, self.over_age * 3.0)        # loser gets squashed

    def goal_glow(self):
        """(scored_goal_sign, strength 0..1) for the flashing goal slot."""
        if self.goal_who is None or self.goal_age > 1.8:
            return 0, 0.0
        strength = (0.5 + 0.5 * math.sin(self.goal_age * 18.0)) * max(0.0, 1.0 - self.goal_age / 1.8)
        return (1 if self.goal_who == 1 else -1), strength
