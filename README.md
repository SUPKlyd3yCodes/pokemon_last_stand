# Pokémon: Last Stand

A Term Project for my 15-112 Fundamentals in Programming class at Carnegie
Mellon University in Qatar. It features a Pokemon tower defense game where
you get to place pokemon towers that shoots at the evil pokemon. Do you
have what it takes to defeat Team Rocket?

## Description

**Pokémon: Last Stand** is a single-player tower defense game. Team Rocket
has been poaching Pokémon from region to region, and Kanto is one of the
last regions still standing. You are a Pokémon trainer defending a town:
place your Pokémon next to the roads and stop Team Rocket's Pokémon before
they reach the exit. You can also walk your trainer around the town and
battle and catch the wild Pokémon walking the roads.

Every game is played on a **new, procedurally generated town**. The houses,
the path, the start and the exit all come from a random seed, so every
game needs a different defense.

Main features:
- A title screen, How to Play, Settings, Credits, a pause menu and a
  results (Victory / Defeat) screen
- Randomly generated town maps (Voronoi diagram + BFS routes)
- **800 Pokémon in 381 evolution lines**, with their real base stats,
  types, catch rates and level-up moves (from PokeAPI / Bulbapedia).
  Branching evolutions (Eevee, Kirlia, ...) pick a random branch.
- Drag-and-drop placement of Pokémon, with green/red validity outlines
- The full 18-type effectiveness chart, STAB and the main-series damage
  formula, plus burn, poison, paralysis and freeze
- Levels, XP, evolving, learning new moves (and forgetting old ones),
  move upgrades and selling
- 20 waves with a boss every 5th wave. Waves get harder after wave 5.
  After each boss you choose a new Pokémon for your roster.
- A **trainer** you walk around the map. Next to an enemy you can start a
  **real-time battle**: move your Pokémon, aim your moves, and throw Poké
  Balls to **catch** it (official catch formula).
- Animated 8-direction sprites, and projectiles shaped and colored by
  move type
- Music support (menus, map and battle) with a volume slider. The
  soundtracks are not included in this public copy, so it runs silent

## How to Run

### 1. Install Python 3

Download it from https://www.python.org/downloads/ (the project was made
and tested on **Python 3.14**). On Windows, tick **"Add python.exe to
PATH"** in the installer.

To check that it worked, open a terminal (Command Prompt / PowerShell on
Windows, Terminal on macOS) and run:

```
python --version
```

(On macOS / Linux the command may be `python3` instead of `python`. On
Windows, `py` also works.)

### 2. Install the two libraries

The game needs **cmu_graphics** (the graphics library) and **Pillow**
(used to draw the town map into one image and to cut the sprite sheets).
Install both with pip:

| System | Command |
|---|---|
| Windows | `py -m pip install cmu-graphics pillow` |
| macOS / Linux | `python3 -m pip install cmu-graphics pillow` |

Everything else the game uses (`math`, `random`, `json`, `time`, and a
few more for the webcam, see **TP3 libraries** below) comes with Python.

### 3. Get the project

Either:

- **Download a ZIP:** on the GitHub page click **Code → Download ZIP**,
  then unzip it (right-click → Extract All on Windows). Open the folder
  that has `main.py` in it.
- **Or clone it with git:**
  ```
  git clone https://github.com/SUPKlyd3yCodes/pokemon_last_stand.git
  cd pokemon_last_stand
  ```

Everything the game needs (code, `assets/pokedex.json`, sprite sheets) is
in the repository. Only the music is left out; the game runs without it.

### 4. Run the game

Open a terminal **inside the project folder** (the one with `main.py`)
and run:

| System | Command |
|---|---|
| Windows | `py main.py` (or `python main.py`) |
| macOS / Linux | `python3 main.py` |

Run it from the project folder, because images, sounds and the Pokédex
are loaded with relative paths (`assets/...`). You can also open
`main.py` in VS Code and press Run, as long as VS Code has the project
folder open.

### Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'cmu_graphics'` or `'PIL'` | Step 2 wasn't done for the Python you are running. Use the same command for both, e.g. `py -m pip install ...` then `py main.py`. |
| `FileNotFoundError: assets/...` | The terminal is not in the project folder. `cd` into it first. |
| A short pause the first time a new Pokémon shows up | Normal: its images are loaded from disk the first time (each one only once). |
| No music | Normal: the soundtracks are not included in this public copy. |
| `pip` is not recognized | Use `py -m pip` (Windows) or `python3 -m pip` (macOS / Linux) instead of `pip`. |

### Hand gestures in battles (TP3, optional)

The battle arena can also be played with hand gestures from a webcam.
MediaPipe and TensorFlow don't support the newest Python yet, so this part
needs **Python 3.12** (https://www.python.org/downloads/release/python-31210/)
in a virtual environment (`.venv`) inside the project folder.

Windows (in the project folder):

```
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install cmu-graphics pillow mediapipe==0.10.21 tensorflow==2.18.* pandas scikit-learn
.venv\Scripts\python main.py
```

macOS / Linux:

```
python3.12 -m venv .venv
.venv/bin/python -m pip install cmu-graphics pillow mediapipe==0.10.21 tensorflow==2.18.* pandas scikit-learn
.venv/bin/python main.py
```

From then on, start the game with `.venv\Scripts\python main.py`
(Windows) or `.venv/bin/python main.py` (macOS / Linux).

The webcam opens **in the background as soon as the game starts**
(Settings -> Camera is ON by default): MediaPipe loads while you're on
the title screen (~8 seconds), and the webcam light stays on while the
game is open. After that, battles and the Hand pointer use it right
away, at ~25-30 frames per second. When nothing needs it (no battle, Hand
OFF) it only keeps the camera open and doesn't analyse the frames, so
it barely uses the computer. Turn **Camera OFF** in Settings to close
the webcam.

Gestures (Settings -> **Camera** must be ON; it starts ON):
- **1-4 fingers**: use move 1-4, auto-aimed at the wild Pokémon.
  Holding the sign keeps using it whenever it's ready.
- **Fist** (BALL READY), then a quick **flick** of the wrist: throw a
  Poké Ball (auto-aimed). An **open hand** cancels a ready ball.
- The hand preview at the top right of the field shows what the camera
  sees and what the model thinks.

**Hand pointer on the map:** click **Hand: OFF** at the top of the map
(left of How to Play) to turn it on. It uses the same webcam, already
open, so it starts right away (if Camera is OFF in Settings, turning
Hand on opens the webcam just for it):
- A small circle follows your **index fingertip**. It's smoothed (a
  "One Euro" filter): steady when your hand is still, quick when you
  move.
- **Hover** on something you could click (a placed Pokémon, Level Up,
  Sell, the sidebar's X, a move's +, Yes, the menu buttons...): a gold arc fills up
  around the circle, and when it's full (0.5 s) it clicks. Move away and
  back to click the same thing again.
- **Pick up** a roster Pokémon with a **pinch** (thumb tip to index
  tip, the circle turns gold): either pinch right on it, or pinch first
  and then stay on it for ~0.3 s (just passing over one doesn't grab
  it).
- **Drag** it onto the map and **open the pinch** to place it (green
  ring = OK). The Pokémon stops moving as soon as your fingers start to
  open, so opening them doesn't shift where it lands.
- If your hand leaves the camera while dragging, the drag is cancelled.
- Hover on **Hand: ON** to turn it off. The mouse keeps working too.
- The numbers (pinch distances, hover time, smoothing) are in `data.py`
  under "Hand pointer on the map".

The trained model (`game_gestures.keras`, `gesture_classes.json`) is in
the project folder. To make a new one: `record_gestures.py` (record my
gestures to `game_gestures.csv`), then `train_gestures.py` (train).
Without the packages, the model or a webcam the game still runs with
keyboard and mouse only.

**How the camera runs:** the webcam, MediaPipe and the model run in a
separate small program, `hand_camera.py`, that the game starts by itself
(you never run it). cmu_graphics' window loop keeps Python busy, so the
camera couldn't keep up inside the game (it was slow to start and laggy);
as its own program it gives ~25-30 hand results per second without
slowing the game down. It writes the newest result into a small block of
shared memory that the game reads every frame, and it closes by itself
when the game closes.

If the hand preview or the Hand button says **camera off**, the reason
is shown next to it:

| Message | Fix |
|---|---|
| `missing package (cv2 / mediapipe)` | Start the game with the `.venv` Python (see above), not plain `python`. |
| `no model yet: run train_gestures.py` | `game_gestures.keras` / `gesture_classes.json` are missing from the project folder. |
| `no webcam found` / `the webcam stopped sending frames` | Another app (Zoom, Teams, the Camera app, a second copy of the game) is using the webcam. Close it, then turn Camera OFF and ON in Settings (or click Hand again). |

**TP3 libraries:** `opencv-contrib-python` (webcam; it comes with mediapipe), `mediapipe` (hand points),
`tensorflow` (the 1D CNN), `numpy`, `pandas` and `scikit-learn` (training),
plus the built-ins `sys` and `subprocess` (starts the camera program and sends it
commands), `multiprocessing.shared_memory` and `struct` (the newest hand
result), `os` (one camera setting), `threading`, `json`, `csv`, `time` and
`collections`.

## How to Play

The **How to Play** button on the title screen (and the link at the top
right of the map) shows the keyboard, mouse and battle gesture
controls. The map's Hand pointer is explained above.

### Tower defense

1. Click **Start Game** on the title screen. A new random town is generated.
2. You start with **300 Poképoints**, **3 lives** and the starters
   **Bulbasaur, Charmander and Squirtle** (Lv 5) in the sidebar.
3. **Drag** a Pokémon from the sidebar onto the map. The outline is
   **green** where it can go and **red** on the path, a house or
   another Pokémon, or when you can't afford it. Let go on green
   to place it. Its cost is round(BST / 5) Poképoints.
4. Click **Yes** on the "Start Wave?" prompt. Before wave 1 the path's
   segments turn yellow one after another to show where enemies will go.
5. Your Pokémon attack enemies in range on their own. Defeating an enemy
   gives you round(BST / 8) Poképoints, and gives XP to the Pokémon that
   landed the hit.
6. **Click a placed Pokémon** to see its stats and moves in the sidebar:
   - **Level Up**: spend Poképoints to raise its level (higher stats). At
     the right level it evolves.
   - **+** next to a move: upgrade that move (+3 power per rank, up to rank 3).
   - When it learns a new move but already knows 4, click the move to
     **forget**.
   - **Sell**: get back half of everything you spent on it.
   - Click the **X** at the top right of the sidebar (or anywhere else) to
     go back to the roster.
7. Clearing a wave gives bonus Poképoints (25 + 5 × wave). After each
   boss wave (5, 10, 15) you may choose **1 of 3** new Pokémon. It goes in
   an empty roster slot, or, if your team of 6 is full, you click the
   roster Pokémon it replaces (ones already on the map stay). **Skip**
   keeps your team as it is.
8. A normal enemy reaching the exit costs 1 life, and a boss costs all 3.
   **Survive wave 20 to win.** At 0 lives you lose.

### Battling and catching

1. Walk the trainer with **WASD**. When an enemy is inside the trainer's
   circle it gets a **blue ring**. Press **E** to battle it. The tower
   defense is paused during the battle.
2. Click the roster Pokémon you want to fight with. It fights at the wild
   Pokémon's level.
3. In the arena: move with **arrow keys / WASD**, aim with the **mouse**,
   use a move with **1–4** (it flies in a straight line toward the
   mouse). Press **B** to throw a Poké Ball (5 per battle).
4. Lower HP and a status (burn, poison, paralysis, freeze) make the catch
   easier. The ball box shows the chance of the next throw.
5. Results:
   - **Caught**: it leaves the road and joins your roster (if the roster
     is full, click the Pokémon it replaces, or release it).
   - **It fainted**: it leaves the road and you get the usual Poképoints.
   - **Your Pokémon fainted**: you lose 1 life.
6. After a battle you have to wait **30 seconds** (game time) for the
   next one. The timer is at the bottom left of the map.

## Shortcut Commands

| Key / Action | What it does |
|---|---|
| `p` | Pause / unpause (same as the ☰ hamburger button) |
| `r` | Restart the game on the same map (back to wave 0) |
| `g` | Generate a **new random map** (only between waves; restarts the game) |
| `w` `a` `s` `d` | Walk the trainer around the map |
| `e` | Battle the enemy with the blue ring (inside the trainer's circle) |
| Battle: arrows / WASD, mouse, `1`–`4`, `b` | Move your Pokémon, aim, use a move, throw a Poké Ball |
| ☰ button | Pause menu: Resume, Restart, Settings, Quit to Title |

## Core Algorithms

1. **Targeting** (`Tower.findTarget` in [entities.py](entities.py)): a
   tower checks every enemy with the squared distance
   d² = (ex − tx)² + (ey − ty)² ≤ range², and targets the enemy in range
   that is closest to the exit ("First"). Routes have different lengths,
   so it compares the distance each enemy has *left* (route length −
   distance walked). Ties go to the lower enemy id.
2. **Path following** (`Enemy.walkForward` in [entities.py](entities.py)):
   each frame an enemy moves toward its next checkpoint by
   (dx/d · step, dy/d · step). If d ≤ step it snaps onto the checkpoint
   and aims at the next one. After the last checkpoint it costs lives.
3. **Attacking** (`Projectile` in [entities.py](entities.py)): a
   projectile moves toward its target's *current* position every frame,
   so it never misses (if the target dies first, the projectile is
   deleted). On a hit it deals damage with the Pokémon damage formula
   (level, power, Attack/Defense or Sp. Atk/Sp. Def, STAB, type
   multiplier, random 0.85–1.0), and the enemy slides back toward its
   previous checkpoint (`Enemy.slideBack`), never past it.

### Map generation ([game_map.py](game_map.py))

1. Place 8–12 houses at random spots, each at least 7 tiles from the
   others.
2. Give every tile the index of its closest house (a **Voronoi diagram**).
3. A tile whose right or lower neighbor has a different index is a
   **road** tile. These borders are halfway between two houses, so roads
   never run through houses.
4. The start and exit are the two road tiles on the map's edge that are
   farthest apart.
5. **BFS** over the road tiles finds a route from start to exit. Then the
   middle tile of that route is blocked and BFS runs again, which forces
   a different road: this gives 2 or 3 routes. Where routes split or
   join is a **junction**. At every junction an enemy picks its next road
   at random, but a road that gets it closer to the exit is much more
   likely (weight 6, vs 0.5 for other roads and 0.05 for going straight
   back).
6. Only the tiles where a route turns are kept: these are the
   **checkpoints** the enemies walk to.

The same seed always produces the same map.

### Catching ([catch_formula.py](catch_formula.py))

The main-series catch formula (Bulbapedia, "Catch rate"), with a normal
Poké Ball:

1. a = (3 · maxHP − 2 · HP) · catchRate / (3 · maxHP) · statusBonus
   (status bonus 1.5 for burn / poison / paralysis, 2 for freeze)
2. chance = a / 255 (a ≥ 255 is a sure catch)
3. One random roll per ball: caught if random(0..254) < a.

### Pokédex ([data.py](data.py), [assets/pokedex.json](assets/pokedex.json))

All Pokémon, moves and evolution lines are in `assets/pokedex.json`, made
once from PokeAPI's data and loaded when the game starts. Each Pokémon has
its own types, base stats, catch rate, evolve level, what it evolves
into and its level-up moves (damaging moves only). Legendary, mythical
and Paradox Pokémon are left out, and so are lines whose sprites were
missing directions, a hurt sprite or animations.

Each animation (idle, walk, attack, hurt) of a Pokémon is **one sprite
sheet**: 8 rows (directions) × 4 columns (frames) of 96 × 96 px. When a
Pokémon is needed, `entities.loadSpriteSheet` opens its sheet with Pillow
and cuts it into 32 frames (`CMUImage`s). One file per animation instead
of one per frame keeps the project small (about 3,200 sheets, ~22 MB,
instead of ~100,000 files).

Sprites are loaded only shortly before they are needed (the roster at the
start, each enemy a few spawns before it walks in), because loading all of
them at the start would take too long.

## Files

| File | Purpose |
|---|---|
| `main.py` | **Run this.** App start, title, How to Play, settings, credits and results screens |
| `game_screen.py` | Tower defense screen: controller (steps, mouse, keys, waves) |
| `game_draw.py` | Tower defense screen: drawing, layout and sprite loading |
| `entities.py` | `Tower`, `Enemy`, `Projectile`, `Trainer` (the 3 core algorithms) |
| `effects_draw.py` | Projectile shapes for each move type and hit bursts |
| `data.py` | Game numbers, type chart, and loads the Pokédex |
| `ui.py` | `Button`, `Cloud`, background, music and shared helpers |
| `game_map.py` | `GameMap(seed)`: Voronoi town, BFS path, map drawing |
| `battle_screen.py` | Battle / catching screen: pick a Pokémon, the arena, the result |
| `battle.py` | Battle model: `Fighter`, `Arena`, the wild Pokémon's AI |
| `catch_formula.py` | Catch chance and the one-roll catch |
| `hand_tracker.py` | TP3: the game's side of the webcam: starts `hand_camera.py`, turns its processing on/off, reads its newest result |
| `hand_camera.py` | TP3: the camera program (its own process): webcam + MediaPipe + the gesture model |
| `gesture_controller.py` | TP3: stable gestures, holding a sign, fist-then-flick throw |
| `hand_pointer.py` | TP3: the map's hand pointer (fingertip pointer, hover-click, pinch drag) |
| `gesture_features.py` | TP3: 21 hand points -> 42 numbers (shared by recorder and game) |
| `record_gestures.py` | TP3 tool: record gestures with the webcam -> `game_gestures.csv` |
| `train_gestures.py` | TP3 tool: train the 1D CNN -> `game_gestures.keras` |
| `game_gestures.keras`, `gesture_classes.json` | TP3: the trained gesture model and its class names |
| `game_gestures.csv` | TP3: my recorded gesture data (4,700 rows) |
| `assets/pokedex.json` | Every Pokémon, move and evolution line |
| `assets/pokemon/` | Pokémon sprite sheets: `<type>/<name>/<idle, walk, attack, hurt>.png` (the `_source/` folders and `_preview` images are leftovers from making the sheets) |
| `assets/pokemon_logo.png`, `assets/pikachu_face.png` | Title screen images |
| `assets/trainer/` | The trainer's (Red's) sprites |

## Credits and Citations

- **Pokémon sprites (animated, 8 directions):** PMD Sprite Collab
  (SpriteCollab), https://sprites.pmdcollab.org (each Pokémon's folder
  has a `credits_pmdcollab.txt` with its artists)
- **Trainer (Red) sprites:** pret/pokefirered (FireRed/LeafGreen
  decompilation graphics); right-facing and diagonal frames mirrored /
  edited for this project
- **Base stats, types, catch rates, moves and learnsets:** PokeAPI
  (github.com/PokeAPI/pokeapi, CSV data) / Bulbapedia
- **Catch formula:** Bulbapedia (Catch rate)
- **Type chart:** Pokémon main-series type effectiveness chart (Bulbapedia)
- **Pokémon logo:** Wikimedia Commons (public domain)
- **Pikachu title image:** i.redd.it/hzebuu38durb1.jpg (background removed;
  used for educational purposes)
- **Music:** not included in this public copy
- **Graphics library:** cmu_graphics (CMU 15-112); **Pillow** for the map
  image and the sprite sheets
- Pokémon © Nintendo / Creatures / GAME FREAK. This is a non-commercial
  student project made for educational purposes only.

### AI assistance

I built this game with Claude Code as a coding assistant, and it wrote
much of the code. I had the final say on the design, the features, and
what went into the game. When I came across code I didn't understand, I
asked Claude to explain it. When a solution was more complex than the game
needed, I asked for a simpler approach.
