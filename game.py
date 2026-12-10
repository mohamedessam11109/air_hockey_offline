"""Air hockey rules + physics. Table lies in the XZ plane.
Paddle 0 defends the +Z goal (near the camera), paddle 1 defends -Z.
Gameplay things the outside world should react to are queued in game.events."""
import math
from collision import AABB, circle_vs_aabb_xz

W, L = 8.0, 14.0               # table width (x) and length (z)
GOAL_W = 3.2
WALL_T, WALL_H = 0.5, 0.5
PUCK_R, PAD_R = 0.35, 0.6
PADDLE_MAX_SPEED = 18.0
MAX_PUCK_SPEED = 26.0
FRICTION = 0.25                # fraction of speed lost per second
WALL_E, PADDLE_E = 0.92, 0.85  # restitution
WIN_SCORE = 7
SUBSTEPS = 8
GOAL_PAUSE = 1.8               # seconds of celebration after each goal
AI_LEVELS = {1: ("Easy", 5.5), 2: ("Normal", 8.5), 3: ("Hard", 12.5)}


def _build_walls():
    hw, hl, t, g, h = W / 2, L / 2, WALL_T, GOAL_W / 2, WALL_H
    walls = [
        AABB((-hw - t, 0, -hl - t), (-hw, h, hl + t)),   # left
        AABB((hw, 0, -hl - t), (hw + t, h, hl + t)),     # right
    ]
    for s in (-1, 1):                                    # end walls with goal gaps
        z0, z1 = (hl, hl + t) if s > 0 else (-hl - t, -hl)
        walls.append(AABB((-hw, 0, z0), (-g, h, z1)))
        walls.append(AABB((g, 0, z0), (hw, h, z1)))
    return walls


class Game:
    def __init__(self, ai_enabled=True, win_score=WIN_SCORE, level=2):
        self.walls = _build_walls()
        # goal_zones[i] = goal defended by paddle i; puck centre inside => the other player scores
        self.goal_zones = [
            AABB((-GOAL_W / 2, 0, L / 2 + PUCK_R), (GOAL_W / 2, 1, L / 2 + 8)),
            AABB((-GOAL_W / 2, 0, -L / 2 - 8), (GOAL_W / 2, 1, -L / 2 - PUCK_R)),
        ]
        self.ai_enabled = ai_enabled
        self.win_score = win_score
        self.level = level
        self.paused = False
        self.events = []              # ("hit", v) ("wall", v) ("goal", who) ("win", who)
        self.reset_match()

    def _emit(self, *event):
        if len(self.events) < 64:
            self.events.append(event)

    # ---- setup -------------------------------------------------------
    def reset_match(self):
        self.scores = [0, 0]
        self.winner = None
        self.match_time = 0.0
        self.reset_round(0)

    def reset_round(self, serve_to):
        self.state = "play"       # play | goal | over
        self.timer = 0.0
        self.serve_to = serve_to
        self.paddles = [[0.0, L / 2 - 1.6], [0.0, -L / 2 + 1.6]]
        self.paddle_vel = [[0.0, 0.0], [0.0, 0.0]]
        self.targets = [list(self.paddles[0]), list(self.paddles[1])]
        self.puck = [0.0, 2.5 if serve_to == 0 else -2.5]
        self.puck_vel = [0.0, 0.0]
        self.stall = 0.0
        self.trail = []

    def set_level(self, level):
        if level in AI_LEVELS:
            self.level = level

    # ---- paddle targets ---------------------------------------------
    @staticmethod
    def region(idx):
        x0, x1 = -W / 2 + PAD_R, W / 2 - PAD_R
        return (x0, x1, PAD_R, L / 2 - PAD_R) if idx == 0 else (x0, x1, -L / 2 + PAD_R, -PAD_R)

    @classmethod
    def clamp_target(cls, idx, x, z):
        x0, x1, z0, z1 = cls.region(idx)
        return min(max(x, x0), x1), min(max(z, z0), z1)

    def set_target(self, idx, x, z):
        if math.isfinite(x) and math.isfinite(z):
            self.targets[idx][0], self.targets[idx][1] = self.clamp_target(idx, x, z)

    # ---- simulation --------------------------------------------------
    def update(self, dt):
        if dt <= 0 or self.paused or self.state == "over":
            return
        if self.state == "goal":
            self.timer -= dt
            if self.timer <= 0:
                self.reset_round(self.serve_to)
            return

        self.match_time += dt
        if self.ai_enabled:
            self.targets[1][0], self.targets[1][1] = self._ai_target()
        speeds = (PADDLE_MAX_SPEED,
                  AI_LEVELS[self.level][1] if self.ai_enabled else PADDLE_MAX_SPEED)

        h = dt / SUBSTEPS
        for _ in range(SUBSTEPS):
            for i in (0, 1):
                self._move_paddle(self.paddles[i], self.paddle_vel[i], self.targets[i],
                                  speeds[i], h, self.region(i))
            self._step_puck(h)
            if self.state != "play":
                return
        self._stall_check(dt)
        self.trail.append((self.puck[0], self.puck[1]))
        del self.trail[:-14]

    @staticmethod
    def _move_paddle(pos, vel, target, max_speed, h, region):
        x0, x1, z0, z1 = region
        dx, dz = target[0] - pos[0], target[1] - pos[1]
        dist = math.hypot(dx, dz)
        nx, nz = pos[0], pos[1]
        if dist > 1e-9:
            step = min(dist, max_speed * h)
            nx += dx / dist * step
            nz += dz / dist * step
        nx = min(max(nx, x0), x1)
        nz = min(max(nz, z0), z1)
        vel[0], vel[1] = (nx - pos[0]) / h, (nz - pos[1]) / h
        pos[0], pos[1] = nx, nz

    def _step_puck(self, h):
        p, v = self.puck, self.puck_vel
        p[0] += v[0] * h
        p[1] += v[1] * h
        damp = max(0.0, 1.0 - FRICTION * h)
        v[0] *= damp
        v[1] *= damp

        # puck vs paddles (circle-circle, paddles have infinite mass)
        for i in (0, 1):
            pad, pv = self.paddles[i], self.paddle_vel[i]
            dx, dz = p[0] - pad[0], p[1] - pad[1]
            dist = math.hypot(dx, dz)
            min_d = PUCK_R + PAD_R
            if dist < min_d:
                if dist < 1e-6:
                    nx, nz, dist = 0.0, (-1.0 if i == 0 else 1.0), 0.0
                else:
                    nx, nz = dx / dist, dz / dist
                pen = min_d - dist
                p[0] += nx * pen
                p[1] += nz * pen
                rvn = (v[0] - pv[0]) * nx + (v[1] - pv[1]) * nz
                if rvn < 0:
                    k = (1.0 + PADDLE_E) * rvn
                    v[0] -= k * nx
                    v[1] -= k * nz
                    if -rvn > 1.5:
                        self._emit("hit", -rvn)

        # puck vs walls (circle-AABB)
        for box in self.walls:
            hit = circle_vs_aabb_xz(p[0], p[1], PUCK_R, box)
            if hit:
                nx, nz, pen = hit
                p[0] += nx * pen
                p[1] += nz * pen
                vn = v[0] * nx + v[1] * nz
                if vn < 0:
                    k = (1.0 + WALL_E) * vn
                    v[0] -= k * nx
                    v[1] -= k * nz
                    if -vn > 2.0:
                        self._emit("wall", -vn)

        speed = math.hypot(v[0], v[1])
        if speed > MAX_PUCK_SPEED:
            v[0] *= MAX_PUCK_SPEED / speed
            v[1] *= MAX_PUCK_SPEED / speed

        for i, zone in enumerate(self.goal_zones):
            if zone.contains_xz(p[0], p[1]):
                self._score(1 - i)
                return
        if abs(p[0]) > W / 2 + 2 or abs(p[1]) > L / 2 + 4:       # safety net
            self.reset_round(self.serve_to)

    def _score(self, who):
        self.scores[who] += 1
        self.serve_to = 1 - who                  # the side that conceded serves
        self._emit("goal", who)
        if self.scores[who] >= self.win_score:
            self.state, self.winner = "over", who
            self._emit("win", who)
        else:
            self.state, self.timer = "goal", GOAL_PAUSE

    def _stall_check(self, dt):
        """If the puck sits still (e.g. stuck in a corner) nudge it to the centre."""
        if math.hypot(*self.puck_vel) < 0.5:
            self.stall += dt
        else:
            self.stall = 0.0
        if self.stall > 2.5:
            d = math.hypot(self.puck[0], self.puck[1]) or 1.0
            self.puck_vel[0] = -self.puck[0] / d * 5.0
            self.puck_vel[1] = -self.puck[1] / d * 5.0
            self.stall = 0.0

    # ---- AI (controls paddle 1) -------------------------------------
    def _ai_target(self):
        px, pz = self.puck
        vx, vz = self.puck_vel
        ax, az = self.paddles[1]
        home_z = -L / 2 + 1.6

        if pz > 0.3:                                   # puck on the other side: defend
            lim = GOAL_W / 2 + 0.5
            return max(-lim, min(lim, px * 0.6)), home_z

        if vz < -4.0 and pz - az > 1.5:                # fast shot coming: block it
            t = (home_z - pz) / vz
            ix = max(-W / 2 + PAD_R, min(W / 2 - PAD_R, px + vx * t))
            return ix, home_z

        side = 1.0 if ax >= px else -1.0
        if abs(px + side * 1.9) > W / 2 - PAD_R:
            side = -side

        if az > pz - 0.3:                              # paddle in front of puck: go around
            if abs(ax - px) < 1.6:
                return px + side * 1.9, az
            if pz < -L / 2 + 1.4:
                return px, pz
            return px, max(pz - 1.6, -L / 2 + PAD_R)

        gx, gz = -px, L / 2 - pz                       # behind puck: strike at the other goal
        d = math.hypot(gx, gz) or 1.0
        return px + gx / d * 0.5, pz + gz / d * 0.5
