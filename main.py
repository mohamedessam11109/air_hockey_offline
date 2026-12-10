"""3D Air Hockey (offline) - Modern OpenGL 3.3 core. Modes: vs AI, local 2-player."""
import OpenGL
OpenGL.ERROR_CHECKING = False      # faster PyOpenGL calls (shader errors are still checked by Shader)

import argparse
import sys
import glfw
from OpenGL.GL import glEnable, glViewport, GL_DEPTH_TEST, GL_CULL_FACE
from game import Game, AI_LEVELS, WIN_SCORE
from effects import Effects, WIN_DELAY
from renderer import Renderer
from sounds import SoundManager
from mathutils import screen_to_plane

KEY_SPEED = 14.0


def parse_args():
    ap = argparse.ArgumentParser(description="3D Air Hockey (offline)")
    ap.add_argument("--mode", choices=["ai", "local"])
    ap.add_argument("--score", type=int, default=WIN_SCORE, help="points to win (1-9)")
    ap.add_argument("--no-sound", action="store_true")
    args = ap.parse_args()
    args.score = max(1, min(9, args.score))
    if not args.mode:   # beginner-friendly text menu
        print("\n=== 3D AIR HOCKEY ===")
        print(" 1) Single player (vs computer)")
        print(" 2) Local 2-player (same computer)")
        choice = ""
        while choice not in ("1", "2"):
            choice = input("Choose 1 or 2: ").strip()
        args.mode = "ai" if choice == "1" else "local"
    return args


def main():
    args = parse_args()
    ai_mode = args.mode == "ai"

    if not glfw.init():
        sys.exit("Failed to initialise GLFW")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, True)   # required on macOS
    glfw.window_hint(glfw.SAMPLES, 4)
    window = glfw.create_window(1100, 760, "Air Hockey", None, None)
    if not window:
        glfw.terminate()
        sys.exit("Failed to create window (OpenGL 3.3 required)")
    glfw.make_context_current(window)
    glfw.swap_interval(1)
    glEnable(GL_DEPTH_TEST)
    glEnable(GL_CULL_FACE)

    game = Game(ai_enabled=ai_mode, win_score=args.score)
    fx = Effects(ai_mode)
    renderer = Renderer(ai_mode)
    sound = SoundManager(enabled=not args.no_sound)

    def restart():
        game.reset_match()
        fx.reset()
        sound.cancel_pending()
        sound.play("serve")

    def on_key(win, key, scancode, action, mods):
        if action != glfw.PRESS:
            return
        if key == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(win, True)
        elif key == glfw.KEY_R:
            restart()
        elif key == glfw.KEY_P:
            game.paused = not game.paused
        elif key == glfw.KEY_M:
            sound.toggle_mute()
        elif key in (glfw.KEY_1, glfw.KEY_2, glfw.KEY_3) and ai_mode:
            game.set_level(key - glfw.KEY_0)

    glfw.set_key_callback(window, on_key)

    def down(*keys):
        return any(glfw.get_key(window, k) == glfw.PRESS for k in keys)

    def nudge(idx, sx, sy, dt):
        if sx or sy:
            tx, tz = game.targets[idx]
            game.set_target(idx, tx + sx * KEY_SPEED * dt, tz + sy * KEY_SPEED * dt)

    def handle_events():
        for ev in game.events:
            kind = ev[0]
            if kind == "hit":
                sound.play("hit", min(1.0, ev[1] / 18.0))
            elif kind == "wall":
                sound.play("wall", min(1.0, ev[1] / 14.0))
            elif kind == "goal":
                sound.play("goal")
                fx.on_goal(ev[1])
            elif kind == "win":
                fx.on_win(ev[1])
                lost = ai_mode and ev[1] == 1
                sound.schedule("lose" if lost else "win", WIN_DELAY)
        game.events.clear()

    last = glfw.get_time()
    last_cursor = glfw.get_cursor_pos(window)
    prev_state = game.state
    title_timer = 0.0
    while not glfw.window_should_close(window):
        now = glfw.get_time()
        dt = min(now - last, 0.05)
        last = now
        glfw.poll_events()

        fb_w, fb_h = glfw.get_framebuffer_size(window)
        if fb_w == 0 or fb_h == 0:
            continue
        glViewport(0, 0, fb_w, fb_h)
        renderer.set_camera(fb_w / fb_h)

        # ---- input ----
        if ai_mode:
            nudge(0, int(down(glfw.KEY_D, glfw.KEY_RIGHT)) - int(down(glfw.KEY_A, glfw.KEY_LEFT)),
                  int(down(glfw.KEY_S, glfw.KEY_DOWN)) - int(down(glfw.KEY_W, glfw.KEY_UP)), dt)
        else:   # local: P1 = WASD (+mouse), P2 = arrow keys
            nudge(0, int(down(glfw.KEY_D)) - int(down(glfw.KEY_A)),
                  int(down(glfw.KEY_S)) - int(down(glfw.KEY_W)), dt)
            nudge(1, int(down(glfw.KEY_RIGHT)) - int(down(glfw.KEY_LEFT)),
                  int(down(glfw.KEY_DOWN)) - int(down(glfw.KEY_UP)), dt)
        cursor = glfw.get_cursor_pos(window)
        if cursor != last_cursor:
            win_w, win_h = glfw.get_window_size(window)
            hit = screen_to_plane(2.0 * cursor[0] / win_w - 1.0, 1.0 - 2.0 * cursor[1] / win_h,
                                  renderer.view, renderer.proj)
            if hit:
                game.set_target(0, *hit)
        last_cursor = cursor

        # ---- simulate, react (sound + animation), draw ----
        game.update(dt)
        handle_events()
        if prev_state == "goal" and game.state == "play":
            sound.play("serve")
        prev_state = game.state
        fx.update(dt)
        sound.update()

        renderer.render(game, fx)
        glfw.swap_buffers(window)

        title_timer += dt
        if title_timer > 0.25:
            title_timer = 0.0
            label = f"vs AI ({AI_LEVELS[game.level][0]})" if ai_mode else "Local 2-player"
            extra = "  |  PAUSED" if game.paused else ""
            extra += "  |  MUTED" if sound.muted else ""
            glfw.set_window_title(window, f"Air Hockey [{label}]  |  R restart   P pause   M mute   Esc quit{extra}")

    renderer.delete()
    glfw.terminate()


if __name__ == "__main__":
    main()
