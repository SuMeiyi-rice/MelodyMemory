Melody Pac - 8-bit musical Pac-Man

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
