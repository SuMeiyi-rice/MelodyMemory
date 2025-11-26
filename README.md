# Melody Memory

A retro-style desktop rhythm game developed using Python and pygame. Control the character by moving the mouse cursor, consume light points to play notes, and export the final melody as a WAV file synchronized with the game's beat.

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
  Audio:
- Eating blue or pink pellets produces different chip-style sounds (blue = short staccato, pink = warmer double-voice). Eating a big pellet plays a chordy hit and toggles the music style.
- When the level ends, the recorded melody is saved to a WAV file.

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
Summary
- Move mouse inside the canvas: left/right/up/down movement changes player velocity.
- Start button begins the game and resumes audio.

## Music system

- Beat grid: 120 BPM, quantization at 16th notes
- Live notes: small pellets emit notes mapped to the current quantized step in the A minor pentatonic scale
- Export
  - Rebuilds main melody on scale per step
  - Adds a simple bassline (root on beat 1, fifth on beat 3)
  - Adds a gentle triad pad (root, m3, 5) per bar
  - Writes to melody_export.wav and schedules playback on the next beat

## Screenshots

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

