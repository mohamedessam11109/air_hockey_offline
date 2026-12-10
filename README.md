# 3D Air Hockey

A 3D air hockey game written in **Python** with **modern OpenGL 3.3 (core profile)**.
Play against the computer or against a friend on the same computer.

## Features

- Real-time 3D table with lighting, fog and a puck speed trail
- Physics: circle-circle paddle hits, AABB wall collisions, friction, sub-stepping
- AI opponent with three difficulty levels
- Local 2-player mode (same keyboard / mouse)
- 3D scoreboard with LED digits, match clock and win-progress dots
- Goal animation (sparks, shockwave, camera shake, "GOAL!" banner) and sound
- Win animation (confetti, hopping paddle) and lose animation (grey screen, rain)
- All sounds are generated in code - no audio files needed

## Requirements

- Python 3.8 or newer (64-bit)
- A graphics card / driver that supports OpenGL 3.3 or newer
- Windows, macOS or Linux

## How to open the game

1. **Download** this repository (green **Code** button -> **Download ZIP**) and unzip it,
   or clone it:

   ```
   git clone https://github.com/YOUR-USERNAME/air-hockey.git
   cd air-hockey
   ```

2. **Open a terminal in the project folder**
   (Windows: open the folder, click the address bar, type `cmd`, press Enter).

3. **Install the libraries** (only needed once):

   ```
   pip install -r requirements.txt
   ```

4. **Start the game:**

   ```
   python main.py
   ```

   Pick **1** (vs computer) or **2** (local 2-player) in the menu.

You can skip the menu:

```
python main.py --mode ai
python main.py --mode local --score 5
python main.py --no-sound
```

> If `python` is not recognised, try `py main.py` (Windows) or `python3 main.py` (macOS / Linux).

## Controls

| Action | vs Computer | Local 2-player |
|---|---|---|
| Move paddle | Mouse, or WASD / arrow keys | P1: mouse or WASD, P2: arrow keys |
| AI difficulty | 1 = Easy, 2 = Normal, 3 = Hard | - |
| Pause | P | P |
| Mute | M | M |
| Restart match | R | R |
| Quit | Esc | Esc |

First player to reach the winning score (default 7, change with `--score N`) wins.

## Project structure

```
main.py          entry point: window, input, game loop
game.py          rules, physics, AI (no OpenGL code)
collision.py     AABB and circle-vs-AABB collision
effects.py       animation state: particles, banner, shake, win/lose scenes
renderer.py      camera and drawing
batch.py         draws hundreds of boxes in one draw call (numpy)
shader.py        Shader class: compile, link, uniforms
mesh.py          cube and cylinder meshes (VAO / VBO)
mathutils.py     matrices and mouse-to-table ray
font.py          5x7 pixel font used for 3D text
sounds.py        procedurally generated sound effects
shaders/         GLSL vertex and fragment shaders
```

## Troubleshooting

- **Window does not open / "Failed to create window"** - update your graphics driver.
  On a laptop with two GPUs, make Python use the dedicated GPU in the graphics settings.
- **`No module named ...`** - run `pip install -r requirements.txt` again.
- **No sound** - install pygame (`pip install pygame`) or check that the game is not muted (M).
- **Slow or choppy** - close other heavy programs and use the dedicated GPU.

## How it works (short)

Each frame: read input -> update physics (`game.py`) -> turn events into sounds and
animations (`main.py`, `effects.py`) -> draw (`renderer.py`). The game logic never calls
OpenGL; the renderer only reads the game state and draws it.
