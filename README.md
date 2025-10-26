# Melody Memory

A retro, classic-desktop styled rhythm chase game built with Python and pygame. Steer the player with the mouse, eat pellets to play notes, and export your final melody as a WAV that aligns to the in-game beat.

## Features

- Classic monochrome desktop UI with custom windows and menu bar
- Start screen with Ark-style blue title panel and Start button
- Mouse-steered, uniform-speed movement in an open arena (no walls)
- Ghosts with flow-field steering, separation, frightened jitter, and edge bounce
- Pellets: small pellets trigger notes; big pellets move, bounce, and frighten ghosts
- Quantized recording at 120 BPM (16th notes), export to WAV, and aligned playback
- Scale-aware melody (A minor pentatonic by default); auto bass and triad pad on export
- Difficulty multiplier grows over play time; score, one life, Game Over + Restart
- Menu: File → Play Melody / Restart; side windows with tips and tuning

## Requirements

- Python 3.9+ (Windows, macOS, or Linux)
- pygame, numpy (installed via requirements.txt)

## Setup

Windows PowerShell (using the repo's local venv is recommended):

```powershell
# (Optional) Create a virtual environment if you don't have one yet
python -m venv .venv

# Activate it
. .\.venv\Scripts\Activate.ps1

# Upgrade pip and install dependencies
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Run

```powershell
# From the project root
python main.py
```

If you prefer the repo's venv explicitly:

```powershell
. .\.venv\Scripts\Activate.ps1
python main.py
```

## How to play

- Start
  - Start screen → Click "Start" or press Enter/Space.
- Movement
  - Move the mouse inside the game window; the player moves at a uniform speed in the pointer's motion direction.
- Goal
  - Eat small pellets to score and record notes; eat big pellets to frighten ghosts briefly.
- Lose condition
  - One life only. If a non-frightened ghost touches you → Game Over overlay with Restart button.
- Melody export and playback
  - Press P at any time to export the recorded notes to a WAV. The playback is automatically aligned to the next beat.
  - The File menu and the side window also provide "Play Melody" that plays the most recent export (aligned to beat).

## Controls and UI

- Mouse
  - Steer the player. Buttons and menus show hover/pressed states; cursor switches to a retro "hand" on hover.
- Keyboard
  - Enter/Space: Start on the title screen
  - P: Export and play melody (aligned to the next beat)
  - Esc: Quit
- Menus
  - Menu bar → File → Play Melody / Restart
- Windows
  - System Folder: shows tuning values (base speed, steer blend, difficulty growth, etc.), and current Key/Scale and Beat
  - Note Pad: rules/controls summary
  - Puzzle: gameplay tips and the Play Melody button

## Music system

- Beat grid: 120 BPM, quantization at 16th notes
- Live notes: small pellets emit notes mapped to the current quantized step in the A minor pentatonic scale
- Export
  - Rebuilds main melody on scale per step
  - Adds a simple bassline (root on beat 1, fifth on beat 3)
  - Adds a gentle triad pad (root, m3, 5) per bar
  - Writes to melody_export.wav and schedules playback on the next beat

## Screenshots

Place screenshots in these paths to display them in the README, or rename as you like and update the links below:

- Start screen (Ark-style title panel)
  - `assets/screenshots/start.png`
- Gameplay
  - `assets/screenshots/gameplay.png`
- Game Over
  - `assets/screenshots/gameover.png`

If present, they will appear here:

![Start](assets/screenshots/start.png)
![Gameplay](assets/screenshots/gameplay.png)
![Game Over](assets/screenshots/gameover.png)

<!-- Animated GIF capture was removed to restore normal gameplay without media recording. -->

## Optional assets (pixel font)

If you place an Ark Pixel font (TTF) under `assets/` using one of these names, the title panel and texts will use it automatically:

- `assets/ArkPixelFont.ttf`
- `assets/ark-pixel.ttf`
- `assets/ark-pixel-12px-mono.ttf`

## Troubleshooting

- No sound on Windows
  - Ensure your audio device is not exclusively locked by another app.
  - Try closing other apps that may capture audio devices and restart the game.
- PermissionError when exporting WAV
  - The game already retries with a timestamped filename if the default `melody_export.wav` is locked.
- Font appears as squares for some symbols
  - The title panel draws decorative stars as shapes and uses ASCII in the footer to avoid missing glyphs.
- Very fast or very slow movement
  - Adjust `PLAYER_SPEED` (pixels/frame) at the top of `main.py`.

## License

This project is for educational/demonstration purposes. Check the license terms for any included third-party fonts or assets you add.Melody Pac - 8-bit musical Pac-Man

Run locally:
1. Open `index.html` in a modern browser (Chrome/Edge/Firefox).
2. Click Start. Move your mouse to control Pac-Man.

Notes:
- This is an early scaffold. Audio and pellets aren't implemented yet.
Custom player sprite
- Place a 24x24 PNG named `player.png` inside an `assets` folder next to `index.html` (path `assets/player.png`) to replace the default player sprite. If not present the game uses a built-in pixel sprite.
Melody Pac - retro desktop edition

Run locally:
1. Open `index.html` in a modern browser (Chrome/Edge/Firefox).
2. Click Start. Move your mouse to control Pac-Man.

Controls & UI:
- Move mouse inside the canvas: left/right movement changes player velocity, up/down affects sound volume.
- Start button begins the game and resumes audio.
- Windows are draggable: click and drag the dark titlebars to move UI windows around the page (retro desktop style).

Audio:
- Eating blue or pink pellets produces different chip-style sounds (blue = short staccato, pink = warmer double-voice). Eating a big pellet plays a chordy hit and toggles the music style.
- When the level ends an exported WAV ("Download melody") will appear.

Notes:
- If you hear no sound, ensure the browser tab isn't muted and click Start to allow audio playback (some browsers require a user gesture before audio resumes).
