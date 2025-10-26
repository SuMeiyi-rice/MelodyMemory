"""
Melody Pac - pygame port
Features:
- Mouse-controlled player movement (delta-based)
- Pellets and big pellets
- Ghosts with simple AI
- Procedural 9-bit style tones on pellet eat (synth via numpy -> sounddevice or pygame.mixer)
- Export recorded notes to WAV

Run:
pip install -r requirements.txt
python main.py

Place optional sprite at assets/player.png (24x24)
"""
import os
import sys
import math
import time
import random
import pygame
import numpy as np
from pygame import mixer
from pygame.locals import *

# Overall screen (desktop) size
SCREEN_W, SCREEN_H = 800, 600
GAME_W, GAME_H = 480, 320 # The actual game area, enlarged as requested
GRID = 32
FPS = 60

# Player control tuning
MOUSE_GAIN = 0.4      # how much mouse-delta turns into velocity
PLAYER_MAX_SPEED = 4.0  # clamp player speed (pixels/frame)
PLAYER_DAMPING = 0.93   # inertia damping per frame
PLAYER_SPEED = 3.5      # uniform speed (pixels/frame) when moving

# Enemy tuning and difficulty
ENEMY_BASE_SPEED = 120.0
ENEMY_FRIGHT_FACTOR = 0.6
ENEMY_STEER_BLEND = 0.15   # 0..1, higher = turns more sharply
DIFF_GROWTH_PER_SEC = 0.003  # difficulty per second (0.3 after 100s)
DIFF_MAX_MULTIPLIER = 2.0
# Crowd/flow tuning
FLOW_BLEND = 0.25   # 0..1, how much to bias ghost paths by hidden flow field
SEP_RADIUS = 36.0   # pixels, minimum comfortable distance between ghosts
SEP_WEIGHT = 0.8    # strength of separation steering

# Ghost visuals and collisions
GHOST_RENDER_SIZE = 24   # pixel size of ghost sprite box
GHOST_COLLISION_R = 12   # radius for player collision checks
GHOST_BOUNCE_R = 10      # radius used for wall/edge bounces

# Background beat settings
BEAT_BARS = 4
BEAT_VOLUME = 0.20

# Musical key/scale
KEY_ROOT_HZ = 220.0  # A3
SCALE_NAME = "A minor pent"
# Minor pentatonic intervals in semitones
MINOR_PENT = [0, 3, 5, 7, 10]

def scale_freq_for_step(step_index, root_hz=KEY_ROOT_HZ, scale=MINOR_PENT, octave_span=2):
    """Pick a musical note frequency from a scale based on a step index.
    Distributes notes across octave_span octaves.
    """
    if step_index < 0:
        step_index = 0
    deg = scale[step_index % len(scale)]
    octave = (step_index // len(scale)) % max(1, octave_span)
    semitones = deg + 12 * octave
    return root_hz * (2.0 ** (semitones / 12.0))

# Hidden flow field to diversify ghost paths (retro "corridor" vibe)
def flow_vector(x, y, seed):
    # Create a curl-like pseudo flow using sin/cos; produces lanes and loops
    sx = (x + seed*17.0) * 0.02
    sy = (y + seed*11.0) * 0.02
    fx = math.sin(sx) + math.cos(2*sy)
    fy = math.cos(sy) - math.sin(2*sx)
    mag = math.hypot(fx, fy)
    if mag < 1e-5:
        return 0.0, 0.0
    return fx/mag, fy/mag

# Colors and Fonts
C_WHITE = (255, 255, 255)
C_BLACK = (0, 0, 0)
C_GRAY_LIGHT = (204, 204, 204)
C_GRAY_DARK = (136, 136, 136)
# Ark-style panel colors
C_PANEL_BLUE = (58, 118, 198)
C_PANEL_BLUE_DARK = (34, 78, 150)
C_PANEL_BLUE_LIGHT = (94, 156, 232)
CHICAGO_FONT = None # Will be loaded later
CHICAGO_FONT_BIG = None
PIXEL_FONT = None
PIXEL_FONT_BIG = None

def load_assets():
    global CHICAGO_FONT, CHICAGO_FONT_BIG, PIXEL_FONT, PIXEL_FONT_BIG
    # In a real scenario, you'd bundle a font file. We'll try to find a system font
    # that looks similar, like 'Chicago' or a fallback.
    font_names = ['Chicago', 'Geneva', 'Arial']
    chosen = None
    for name in font_names:
        if name in pygame.font.get_fonts():
            CHICAGO_FONT = pygame.font.SysFont(name, 12)
            CHICAGO_FONT_BIG = pygame.font.SysFont(name, 18)
            chosen = name
            break
    if CHICAGO_FONT is None:
        CHICAGO_FONT = pygame.font.SysFont(None, 16)
        CHICAGO_FONT_BIG = pygame.font.SysFont(None, 22)

    # Try to load a pixel font if provided in assets
    pixel_candidates = [
        os.path.join(ASSETS_DIR, 'ArkPixelFont.ttf'),
        os.path.join(ASSETS_DIR, 'ark-pixel.ttf'),
        os.path.join(ASSETS_DIR, 'ark-pixel-12px-mono.ttf'),
    ]
    for p in pixel_candidates:
        if os.path.exists(p):
            try:
                PIXEL_FONT = pygame.font.Font(p, 12)
                PIXEL_FONT_BIG = pygame.font.Font(p, 20)
                break
            except Exception:
                PIXEL_FONT = None
                PIXEL_FONT_BIG = None

def create_dither_background(width, height, c1, c2):
    """Creates a 2x2 checkerboard pattern tiled over a surface."""
    bg = pygame.Surface((width, height))
    tile = pygame.Surface((2, 2))
    tile.set_at((0, 0), c1); tile.set_at((1, 0), c2)
    tile.set_at((0, 1), c2); tile.set_at((1, 1), c1)
    for y in range(0, height, 2):
        for x in range(0, width, 2):
            bg.blit(tile, (x, y))
    return bg

def draw_mac_window(surface, rect, title, is_active=False):
    """Draws a classic Mac OS-style window with title bar and shadow."""
    title_bar_height = 19
    # Shadow
    pygame.draw.rect(surface, C_BLACK, rect.move(2, 2))
    # Main window body
    pygame.draw.rect(surface, C_WHITE, rect)
    pygame.draw.rect(surface, C_BLACK, rect, 1)
    # Title bar
    title_bar_rect = pygame.Rect(rect.x + 1, rect.y + 1, rect.width - 2, title_bar_height)
    if is_active:
        pygame.draw.rect(surface, C_BLACK, title_bar_rect)
        title_surf = CHICAGO_FONT.render(title, True, C_WHITE)
    else:
        pygame.draw.rect(surface, C_WHITE, title_bar_rect)
        title_surf = CHICAGO_FONT.render(title, True, C_BLACK)
        # Inactive window title bar lines
        for i in range(1, 6):
            y = title_bar_rect.y + 3 + i * 2
            pygame.draw.line(surface, C_GRAY_LIGHT, (rect.left + 5, y), (rect.right - 5, y))

    # Place title text to the right of the go-away box so the first letter isn't overlapped
    surface.blit(title_surf, (rect.x + 20, rect.y + 5))
    # Go-away box
    go_away_rect = pygame.Rect(rect.x + 5, rect.y + 5, 10, 10)
    pygame.draw.rect(surface, C_WHITE, go_away_rect)
    pygame.draw.rect(surface, C_BLACK, go_away_rect, 1)
    # Active window gets special border inside
    if is_active:
        pygame.draw.line(surface, C_BLACK, (rect.left, rect.top + title_bar_height+1), (rect.right, rect.top + title_bar_height+1))

MENU_ITEMS = ["File", "Edit", "View", "Special"]
# Menu state
menu_item_rects = []
menu_hover_index = -1
menu_pressed_index = -1
menu_open_index = -1  # 0 => File menu open
file_menu_items = ["Play Melody", "Restart"]
file_menu_item_rects = []
file_menu_hover_index = -1
file_menu_pressed_index = -1

def draw_menu_bar(surface):
    """Draws the top menu bar and stores clickable rects for hover/press."""
    global menu_item_rects
    bar_rect = pygame.Rect(0, 0, SCREEN_W, 20)
    pygame.draw.rect(surface, C_WHITE, bar_rect)
    pygame.draw.line(surface, C_BLACK, (0, 19), (SCREEN_W, 19))
    # Simple Apple logo using a character if the font supports it, otherwise a fallback.
    try:
        apple_logo_surf = CHICAGO_FONT.render("", True, C_BLACK)
        surface.blit(apple_logo_surf, (8, 4))
    except pygame.error:
        pygame.draw.rect(surface, C_BLACK, (8,4,12,12)) # Fallback square
        pygame.draw.rect(surface, C_WHITE, (9,5,10,10))

    menu_item_rects = []
    x_pos = 30
    for i, item in enumerate(MENU_ITEMS):
        # compute rect
        text_surf = CHICAGO_FONT.render(item, True, C_BLACK)
        item_rect = pygame.Rect(x_pos - 6, 2, text_surf.get_width() + 12, 16)
        # draw background for hover/open/pressed
        highlight = (i == menu_hover_index) or (i == menu_pressed_index) or (i == menu_open_index)
        if highlight:
            pygame.draw.rect(surface, C_BLACK, item_rect)
            txt = CHICAGO_FONT.render(item, True, C_WHITE)
            surface.blit(txt, (x_pos, 4))
        else:
            pygame.draw.rect(surface, C_WHITE, item_rect)
            surface.blit(text_surf, (x_pos, 4))
        pygame.draw.rect(surface, C_BLACK, item_rect, 1)
        menu_item_rects.append(item_rect)
        x_pos += text_surf.get_width() + 20

def draw_file_menu(surface):
    """Draws the File dropdown menu when open and stores item rects."""
    global file_menu_item_rects
    file_menu_item_rects = []
    if menu_open_index != 0:
        return
    # Anchor below the 'File' item
    anchor = menu_item_rects[0] if menu_item_rects else pygame.Rect(30, 2, 40, 16)
    item_h = 18
    width = max(120, max(CHICAGO_FONT.size(s)[0] for s in file_menu_items) + 16)
    menu_rect = pygame.Rect(anchor.x, 20, width, item_h * len(file_menu_items) + 4)
    # body
    pygame.draw.rect(surface, C_WHITE, menu_rect)
    pygame.draw.rect(surface, C_BLACK, menu_rect, 1)
    # items
    for idx, label in enumerate(file_menu_items):
        ir = pygame.Rect(menu_rect.x + 2, menu_rect.y + 2 + idx*item_h, width - 4, item_h)
        highlighted = (idx == file_menu_hover_index) or (idx == file_menu_pressed_index)
        if highlighted:
            pygame.draw.rect(surface, C_BLACK, ir)
            txt = CHICAGO_FONT.render(label, True, C_WHITE)
        else:
            pygame.draw.rect(surface, C_WHITE, ir)
            txt = CHICAGO_FONT.render(label, True, C_BLACK)
        surface.blit(txt, (ir.x + 6, ir.y + 2))
        pygame.draw.rect(surface, C_BLACK, ir, 1)
        file_menu_item_rects.append(ir)



ASSETS_DIR = os.path.join(os.path.dirname(__file__), 'assets')
PLAYER_PNG = os.path.join(ASSETS_DIR, 'player.png')

# Audio export helper
import wave

def synth_square(frequency, duration, sample_rate=44100, volume=0.2):
    t = np.linspace(0, duration, int(sample_rate*duration), False)
    # square wave
    sig = 0.5 * np.sign(np.sin(2*np.pi*frequency*t))
    return (sig * volume).astype(np.float32)

def write_wav(path, samples, sample_rate=44100):
    # samples: numpy float32 mono in -1..1
    samples_i16 = np.int16(samples * 32767)
    with wave.open(path, 'w') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(samples_i16.tobytes())

# (Screenshot/GIF helpers removed to restore normal gameplay without media capture.)

# --- Background beat synthesis ---
def _sine(freq, dur, sr):
    t = np.linspace(0, dur, int(sr*dur), False)
    return np.sin(2*np.pi*freq*t).astype(np.float32)

def _noise(dur, sr):
    n = int(sr*dur)
    return (np.random.rand(n).astype(np.float32) * 2.0 - 1.0)

def build_beat_sound(bpm, bars=4, sample_rate=44100):
    """Create a simple 4/4 retro beat loop as a Sound buffer.
    Kick on 1 & 3, Snare on 2 & 4, Hat on 8ths.
    """
    sec_per_beat = 60.0 / bpm
    total_sec = bars * 4 * sec_per_beat
    total_samples = int(total_sec * sample_rate)
    buf = np.zeros(total_samples, dtype=np.float32)

    def add(buf, start_s, wave, vol=1.0):
        start = int(start_s * sample_rate)
        end = min(len(buf), start + len(wave))
        if end > start:
            buf[start:end] += wave[:end-start] * vol

    # Kick
    kick_len = 0.12
    t = np.linspace(0, kick_len, int(sample_rate*kick_len), False, dtype=np.float32)
    kick = _sine(60, kick_len, sample_rate) * np.exp(-t*18).astype(np.float32)
    # Snare
    sn_len = 0.12
    t2 = np.linspace(0, sn_len, int(sample_rate*sn_len), False, dtype=np.float32)
    snare = _noise(sn_len, sample_rate) * np.exp(-t2*20).astype(np.float32)
    # Hat
    hat_len = 0.03
    t3 = np.linspace(0, hat_len, int(sample_rate*hat_len), False, dtype=np.float32)
    hat = _noise(hat_len, sample_rate) * np.exp(-t3*60).astype(np.float32)

    # Schedule per bar
    for b in range(bars):
        bar_start = b * 4 * sec_per_beat
        # beats 0..3
        add(buf, bar_start + 0 * sec_per_beat, kick, 0.7)
        add(buf, bar_start + 1 * sec_per_beat, snare, 0.5)
        add(buf, bar_start + 2 * sec_per_beat, kick, 0.7)
        add(buf, bar_start + 3 * sec_per_beat, snare, 0.5)
        # hats on 8ths: every half beat
        steps = int(4 * 2)
        for i in range(steps):
            add(buf, bar_start + (i * 0.5) * sec_per_beat, hat, 0.25)

    # Prevent clipping
    mx = np.max(np.abs(buf))
    if mx > 1.0:
        buf /= mx
    # Convert to int16 for pygame
    return mixer.Sound(buffer=(buf * 32767).astype(np.int16))

# --- Melody playback alignment to beat ---
scheduled_music_start_time = None

def schedule_aligned_music_play(fname, align_to='beat'):
    """Load a WAV file and schedule pygame.mixer.music to start on the next beat/bar.
    align_to: 'beat' or 'bar'
    """
    global scheduled_music_start_time
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
    except Exception:
        pass
    pygame.mixer.music.load(fname)
    sec_per_beat = 60.0 / BPM
    period = sec_per_beat if align_to == 'beat' else sec_per_beat * 4.0
    now = time.time()
    # If beat_start_time is not yet defined, start immediately
    phase = 0.0
    try:
        phase = (now - beat_start_time) % period
    except Exception:
        phase = 0.0
    wait = period - phase if phase > 1e-6 else 0.0
    scheduled_music_start_time = now + wait
    print(f"Melody scheduled to start in {int(wait*1000)} ms on next {align_to}.")

# --- UI helpers: retro button ---
def draw_button(surface, rect, label, hovered=False, pressed=False):
    """Draw a retro-styled monochrome button with hover/pressed states."""
    # Base fill depending on pressed state (pressed = inverted)
    if pressed:
        pygame.draw.rect(surface, C_BLACK, rect)
        pygame.draw.rect(surface, C_BLACK, rect, 1)
    else:
        pygame.draw.rect(surface, C_WHITE, rect)
        pygame.draw.rect(surface, C_BLACK, rect, 1)

    # Hover focus ring (inner rectangle)
    if hovered and not pressed:
        inner = rect.inflate(-4, -4)
        pygame.draw.rect(surface, C_BLACK, inner, 1)

    # Label
    lbl = CHICAGO_FONT.render(label, True, (C_WHITE if pressed else C_BLACK))
    surface.blit(lbl, (rect.x + (rect.width - lbl.get_width())//2,
                       rect.y + (rect.height - lbl.get_height())//2 + (1 if pressed else 0)))

# --- Sprite drawers: ghosts and big pellets ---
def draw_ghost_sprite(surface, x, y, body_color, frightened=False):
    """Draw a simple retro ghost centered at (x,y), sized by GHOST_RENDER_SIZE."""
    ix, iy = int(x), int(y)
    size = GHOST_RENDER_SIZE
    r = max(6, int(size * 0.42))
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    cx, cy = size // 2, max(6, int(size * 0.38))
    body_h = max(8, int(size * 0.45))
    # Body
    pygame.draw.circle(s, body_color, (cx, cy), r)
    pygame.draw.rect(s, body_color, pygame.Rect(cx - r, cy, r * 2, body_h))
    # Feet scallops
    foot_r = max(3, size // 8)
    foot_y = size - max(3, size // 8)
    foot_dx = max(6, size // 3)
    for fx in (cx - foot_dx, cx, cx + foot_dx):
        pygame.draw.circle(s, body_color, (fx, foot_y), foot_r)
    # Outline
    pygame.draw.circle(s, C_BLACK, (cx, cy), r, 1)
    pygame.draw.rect(s, C_BLACK, pygame.Rect(cx - r, cy, r * 2, body_h), 1)
    for fx in (cx - foot_dx, cx, cx + foot_dx):
        pygame.draw.circle(s, C_BLACK, (fx, foot_y), foot_r, 1)
    # Eyes
    eye_col = C_WHITE
    pupil_col = C_BLACK
    eye_off_x = max(3, size // 8)
    eye_r = max(2, size // 12)
    pygame.draw.circle(s, eye_col, (cx - eye_off_x, cy), eye_r)
    pygame.draw.circle(s, eye_col, (cx + eye_off_x, cy), eye_r)
    # Pupils jitter slightly when frightened
    off = 0 if not frightened else 1
    pygame.draw.circle(s, pupil_col, (cx - eye_off_x + off, cy + off), max(1, eye_r - 1))
    pygame.draw.circle(s, pupil_col, (cx + eye_off_x + off, cy + off), max(1, eye_r - 1))
    surface.blit(s, (ix - size // 2, iy - size // 2))

def draw_big_pellet_sprite(surface, x, y, size, color):
    """Draw a big pellet as a round orb with outline and a highlight, pulsing on the beat."""
    ix, iy = int(x), int(y)
    # Beat-synced pulse
    beat_dur = 60.0 / BPM
    phase = ((time.time() - start_time) / beat_dur) % 1.0
    pulse = 0.88 + 0.18 * math.sin(2*math.pi*phase)
    base_r = max(6, size//2)
    r = max(5, int(base_r * pulse))
    # Body
    pygame.draw.circle(surface, color, (ix, iy), r)
    pygame.draw.circle(surface, C_BLACK, (ix, iy), r, 1)
    # Highlight (also pulses a bit)
    hl_r = max(2, int(r*0.33))
    pygame.draw.circle(surface, C_WHITE, (ix - r//3, iy - r//3), hl_r)

def draw_small_pellet_sprite(surface, x, y, size, color):
    """Draw a small pellet with outline and a tiny highlight dot."""
    ix, iy = int(x), int(y)
    r = max(2, size//2)
    pygame.draw.circle(surface, color, (ix, iy), r)
    pygame.draw.circle(surface, C_BLACK, (ix, iy), r, 1)
    # tiny highlight
    pygame.draw.circle(surface, C_WHITE, (ix - max(1, r//3), iy - max(1, r//3)), 1)

# --- Ark-style title panel ---
def draw_ark_title_panel(surface, rect, title, subtitle=None, footer=None):
    """Draw a rounded blue pixel-style panel with screws and shadow."""
    # Shadow
    shadow = rect.move(3, 3)
    pygame.draw.rect(surface, C_GRAY_DARK, shadow, border_radius=8)
    # Panel fill and border
    pygame.draw.rect(surface, C_PANEL_BLUE, rect, border_radius=8)
    pygame.draw.rect(surface, C_PANEL_BLUE_DARK, rect, width=2, border_radius=8)
    # Inner highlight line
    inner = rect.inflate(-6, -6)
    pygame.draw.rect(surface, C_PANEL_BLUE_LIGHT, inner, width=1, border_radius=6)
    # Screws (small circles with highlight) at corners
    screw_r = 5
    for cx, cy in [
        (rect.left + 10, rect.top + 10),
        (rect.right - 10, rect.top + 10),
        (rect.left + 10, rect.bottom - 10),
        (rect.right - 10, rect.bottom - 10),
    ]:
        pygame.draw.circle(surface, C_BLACK, (cx, cy), screw_r, 1)
        pygame.draw.circle(surface, C_WHITE, (cx - 1, cy - 1), 1)
    # Text
    title_font = PIXEL_FONT_BIG or CHICAGO_FONT_BIG or CHICAGO_FONT
    body_font = PIXEL_FONT or CHICAGO_FONT
    if title:
        ts = title_font.render(title, True, C_WHITE)
        surface.blit(ts, (rect.x + (rect.w - ts.get_width())//2, rect.y + 18))
    if subtitle:
        ss = body_font.render(subtitle, True, C_WHITE)
        surface.blit(ss, (rect.x + (rect.w - ss.get_width())//2, rect.y + 48))
    # Decorative stars (drawn as shapes to avoid missing glyphs)
    def draw_star(cx, cy, r, color):
        pts = []
        for i in range(10):
            ang = -math.pi/2 + i * math.pi/5
            rr = r if i % 2 == 0 else r * 0.45
            pts.append((cx + math.cos(ang) * rr, cy + math.sin(ang) * rr))
        pygame.draw.polygon(surface, color, pts)
        pygame.draw.polygon(surface, C_BLACK, pts, 1)
    star_y = rect.y + 72
    spacing = 36
    mid_x = rect.x + rect.w // 2
    for dx in (-spacing, 0, spacing):
        draw_star(mid_x + dx, star_y, 7, C_WHITE)
    if footer:
        fs = body_font.render(footer, True, C_WHITE)
        surface.blit(fs, (rect.x + (rect.w - fs.get_width())//2, rect.bottom - 28))

# --- Maze helpers ---
def build_maze(cols, rows):
    """Return a 2D list maze[gy][gx] = 1 for wall, 0 for corridor."""
    m = [[0 for _ in range(cols)] for _ in range(rows)]
    # Border walls with wrap tunnels at center left/right
    mid_r = rows // 2
    for x in range(cols):
        m[0][x] = 1
        m[rows-1][x] = 1
    for y in range(rows):
        if y != mid_r:
            m[y][0] = 1
            m[y][cols-1] = 1
    # A few vertical bars
    for gx in range(2, cols-2, 2):
        for gy in range(1, rows-1):
            if gy % 4 != 0:
                m[gy][gx] = 1
    # Horizontal stripes
    for gy in range(3, rows-3, 4):
        for gx in range(2, cols-2):
            if gx % 6 != 0:
                m[gy][gx] = 1
    # Ensure start and a few corridors open
    for gx in range(1, cols-1):
        m[mid_r][gx] = 0
    m[1][1] = 0
    m[rows-2][cols-2] = 0
    return m

def is_wall(maze, gx, gy):
    rows = len(maze)
    cols = len(maze[0])
    if gx < 0 or gy < 0 or gx >= cols or gy >= rows:
        return True
    return maze[gy][gx] == 1

def circle_rect_collides(cx, cy, cr, rx, ry, rw, rh):
    # clamp point
    nx = max(rx, min(cx, rx+rw))
    ny = max(ry, min(cy, ry+rh))
    dx = cx - nx
    dy = cy - ny
    return (dx*dx + dy*dy) <= (cr*cr)

# Audio export and playback
BPM = 120.0
QUANTIZE = 4 # 16th notes
EXPORT_FILENAME = "melody_export.wav"

def export_and_play_melody(events):
    if not events:
        print("No notes recorded to export.")
        return

    print("Quantizing and exporting melody...")
    sample_rate = 44100
    beat_duration = 60.0 / BPM
    quantize_duration = beat_duration / QUANTIZE

    # Find total duration
    max_time = 0
    for _, _, t in events:
        max_time = max(max_time, t)
    
    total_duration_seconds = math.ceil(max_time / beat_duration) * beat_duration + beat_duration
    total_samples = int(total_duration_seconds * sample_rate)
    output_buffer = np.zeros(total_samples, dtype=np.float32)

    # Melody: map events to scale and quantized steps
    for _, duration, timestamp in events:
        quantized_step = round(timestamp / quantize_duration)
        start_sample = int(quantized_step * quantize_duration * sample_rate)
        freq = scale_freq_for_step(int(quantized_step))
        note_samples = synth_square(freq, duration, sample_rate)
        end_sample = start_sample + len(note_samples)
        if end_sample < len(output_buffer):
            output_buffer[start_sample:end_sample] += note_samples * 0.9

    # Add simple bassline on beats: root (beat 1), fifth (beat 3)
    beats_total = int(total_duration_seconds / beat_duration)
    for b in range(beats_total):
        is_downbeat = (b % 4 == 0)
        is_third = (b % 4 == 2)
        if is_downbeat or is_third:
            # Root for downbeat, fifth for third beat
            semitone = 0 if is_downbeat else 7
            bass_freq = KEY_ROOT_HZ * (2.0 ** (semitone / 12.0))
            bass_dur = min(0.28, total_duration_seconds - b * beat_duration)
            bass = synth_square(bass_freq, bass_dur, sample_rate, volume=0.15)
            bs = int(b * beat_duration * sample_rate)
            be = min(len(output_buffer), bs + len(bass))
            output_buffer[bs:be] += bass[:be-bs]

    # Soft chord pad per bar (minor triad: root, minor third, fifth)
    bars_total = int(math.ceil(total_duration_seconds / (4 * beat_duration)))
    triad_semitones = [0, 3, 7]
    for bar in range(bars_total):
        start_t = bar * 4 * beat_duration
        dur = min(4 * beat_duration, total_duration_seconds - start_t)
        if dur <= 0:
            continue
        pad = np.zeros(int(dur * sample_rate), dtype=np.float32)
        for semi in triad_semitones:
            f = KEY_ROOT_HZ * (2.0 ** (semi / 12.0))
            pad += synth_square(f, dur, sample_rate, volume=0.05)
        ps = int(start_t * sample_rate)
        pe = min(len(output_buffer), ps + len(pad))
        output_buffer[ps:pe] += pad[:pe-ps]

    # Normalize
    max_amp = np.max(np.abs(output_buffer))
    if max_amp > 1.0:
        output_buffer /= max_amp

    # Stop/unload any currently playing music to avoid file lock on Windows
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
        # unload releases file handles in pygame 2+
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
    except Exception:
        pass

    # Write and play (handle Windows PermissionError by falling back to timestamped filename)
    fname = EXPORT_FILENAME
    try:
        write_wav(fname, output_buffer, sample_rate)
    except PermissionError:
        ts = int(time.time())
        fname = f"melody_export_{ts}.wav"
        write_wav(fname, output_buffer, sample_rate)

    print(f"Melody exported to {fname}")
    # Schedule playback aligned to next beat
    schedule_aligned_music_play(fname, align_to='beat')
    return fname

# Game classes
class Player:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.r = 12

    def update(self, dt, maze):
        # Open arena: enforce uniform speed when moving
        if abs(self.vx) > 1e-6 or abs(self.vy) > 1e-6:
            mag = math.hypot(self.vx, self.vy)
            if mag > 1e-6:
                self.vx = (self.vx / mag) * PLAYER_SPEED
                self.vy = (self.vy / mag) * PLAYER_SPEED
        self.x += self.vx
        self.y += self.vy

        # Screen wrap within game area
        if self.x < -self.r:
            self.x = GAME_W + self.r
        if self.x > GAME_W + self.r:
            self.x = -self.r
        if self.y < -self.r:
            self.y = GAME_H + self.r
        if self.y > GAME_H + self.r:
            self.y = -self.r

class Ghost:
    def __init__(self, x, y, color=(255,0,0)):
        # Open-arena chaser with edge bounce
        self.x = x
        self.y = y
        self.base_speed = ENEMY_BASE_SPEED
        self.color = color
        self.fright_until = 0.0
        self.was_frightened = False
        self.jitter_anchor = None
    # per-ghost flow bias seed
        self.lane_seed = random.random() * 1000.0
        # start with a small random velocity
        ang = random.random() * math.tau
        self.vx = math.cos(ang) * self.base_speed
        self.vy = math.sin(ang) * self.base_speed

    def update(self, dt, player_xy, neighbors):
        frightened = time.time() < self.fright_until
        tx, ty = player_xy
        dx = tx - self.x
        dy = ty - self.y
        dist = math.hypot(dx, dy)
        if dist < 1e-3:
            desiredx, desiredy = 0.0, 0.0
        else:
            desiredx = dx / dist
            desiredy = dy / dist
        if frightened:
            # Jitter in place: no directional desire
            desiredx, desiredy = 0.0, 0.0
            if not self.was_frightened:
                self.jitter_anchor = (self.x, self.y)
                self.was_frightened = True
        else:
            if self.was_frightened:
                self.was_frightened = False
                self.jitter_anchor = None
            # Blend in hidden flow field when not frightened
            fx, fy = flow_vector(self.x, self.y, self.lane_seed)
            desiredx = (1.0 - FLOW_BLEND) * desiredx + FLOW_BLEND * fx
            desiredy = (1.0 - FLOW_BLEND) * desiredy + FLOW_BLEND * fy

        # Separation: steer away from nearby ghosts to avoid overlap
        sep_x = 0.0
        sep_y = 0.0
        r2 = SEP_RADIUS * SEP_RADIUS
        for n in neighbors:
            if n is self:
                continue
            ddx = self.x - n.x
            ddy = self.y - n.y
            d2 = ddx*ddx + ddy*ddy
            if 1e-6 < d2 < r2:
                inv = 1.0 / d2
                sep_x += ddx * inv
                sep_y += ddy * inv
        desiredx += SEP_WEIGHT * sep_x
        desiredy += SEP_WEIGHT * sep_y
        dmag = math.hypot(desiredx, desiredy)
        if dmag > 1e-5:
            desiredx /= dmag
            desiredy /= dmag
        # If pushing outward into a boundary, reflect that component inward so ghosts don't stick
        wall_margin = 8
        if self.x <= wall_margin + 0.5 and desiredx < 0:
            desiredx = abs(desiredx)
        if self.x >= GAME_W - wall_margin - 0.5 and desiredx > 0:
            desiredx = -abs(desiredx)
        if self.y <= wall_margin + 0.5 and desiredy < 0:
            desiredy = abs(desiredy)
        if self.y >= GAME_H - wall_margin - 0.5 and desiredy > 0:
            desiredy = -abs(desiredy)
        # difficulty scaling
        elapsed = max(0.0, time.time() - start_time)
        diff_mult = min(DIFF_MAX_MULTIPLIER, 1.0 + DIFF_GROWTH_PER_SEC * elapsed)
        spd_now = self.base_speed * diff_mult * (ENEMY_FRIGHT_FACTOR if frightened else 1.0)
        desired_vx = desiredx * spd_now
        desired_vy = desiredy * spd_now
        # blend current velocity toward desired (simple steering)
        blend = ENEMY_STEER_BLEND
        self.vx = (1 - blend) * self.vx + blend * desired_vx
        self.vy = (1 - blend) * self.vy + blend * desired_vy
        # Add jitter behavior while frightened: small random shake around anchor
        if frightened:
            # strong damping to keep near anchor
            self.vx *= 0.7
            self.vy *= 0.7
            jitter_acc = 220.0
            self.vx += (random.random() - 0.5) * jitter_acc * dt
            self.vy += (random.random() - 0.5) * jitter_acc * dt
            if self.jitter_anchor is not None:
                k = 6.0  # spring back to anchor
                self.vx += (self.jitter_anchor[0] - self.x) * k * dt
                self.vy += (self.jitter_anchor[1] - self.y) * k * dt
            # cap to modest jitter speed
            vmag = math.hypot(self.vx, self.vy)
            jitter_max = 60.0
            if vmag > jitter_max and vmag > 1e-4:
                s = jitter_max / vmag
                self.vx *= s
                self.vy *= s
        # cap speed
        vmag = math.hypot(self.vx, self.vy)
        max_spd = spd_now
        if vmag > max_spd and vmag > 1e-4:
            scale = max_spd / vmag
            self.vx *= scale
            self.vy *= scale

        # integrate
        self.x += self.vx * dt
        self.y += self.vy * dt

        # bounce on edges
        r = GHOST_BOUNCE_R
        corner_before = (self.x <= r+0.5 or self.x >= GAME_W - r - 0.5) and (self.y <= r+0.5 or self.y >= GAME_H - r - 0.5)
        if self.x < r:
            self.x = r
            self.vx *= -1
        if self.x > GAME_W - r:
            self.x = GAME_W - r
            self.vx *= -1
        if self.y < r:
            self.y = r
            self.vy *= -1
        if self.y > GAME_H - r:
            self.y = GAME_H - r
            self.vy *= -1
        # Subtle jitter when hitting corners for retro flair
        if corner_before:
            jitter_ang = (random.random() - 0.5) * 0.6  # +/- ~34 degrees
            ca = math.cos(jitter_ang)
            sa = math.sin(jitter_ang)
            vx, vy = self.vx, self.vy
            self.vx = vx * ca - vy * sa
            self.vy = vx * sa + vy * ca
            # tiny positional nudge to escape exact corner
            self.x = min(max(self.x + (random.random()-0.5)*1.0, r), GAME_W - r)
            self.y = min(max(self.y + (random.random()-0.5)*1.0, r), GAME_H - r)

class Pellet:
    def __init__(self, x, y, kind='small', color=(255,255,255)):
        self.x = x
        self.y = y
        self.kind = kind
        self.color = color
        self.size = 14 if kind == 'big' else 6
        # movement for big pellets
        if kind == 'big':
            ang = random.random() * math.tau
            spd = 80
            self.vx = math.cos(ang) * spd
            self.vy = math.sin(ang) * spd
        else:
            self.vx = 0.0
            self.vy = 0.0

    def update(self, dt):
        if self.kind == 'big':
            self.x += self.vx * dt
            self.y += self.vy * dt
            # bounce on edges
            half = self.size // 2
            if self.x < half:
                self.x = half
                self.vx *= -1
            if self.x > GAME_W - half:
                self.x = GAME_W - half
                self.vx *= -1
            if self.y < half:
                self.y = half
                self.vy *= -1
            if self.y > GAME_H - half:
                self.y = GAME_H - half
                self.vy *= -1

# Init pygame
pygame.init()
load_assets() # Load fonts
screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
clock = pygame.time.Clock()
pygame.display.set_caption('Melody Memory (Classic Mac Style)')

# Create a dithered background for the desktop
desktop_bg = create_dither_background(SCREEN_W, SCREEN_H, C_GRAY_DARK, C_GRAY_LIGHT)

# Mixer
mixer.init(frequency=44100)
pygame.mixer.set_num_channels(16)

# Build and start background beat
beat_sound = build_beat_sound(BPM, bars=BEAT_BARS)
beat_channel = pygame.mixer.Channel(0)
beat_channel.set_volume(BEAT_VOLUME)
beat_start_time = time.time()
beat_channel.play(beat_sound, loops=-1)

# Load player sprite if exists
player_img = None
if os.path.exists(PLAYER_PNG):
    player_img = pygame.image.load(PLAYER_PNG).convert_alpha()
else:
    # Build a simple pixel surface as fallback
    player_img = pygame.Surface((24,24), pygame.SRCALPHA)
    pygame.draw.rect(player_img, (255,235,59), (0,0,24,24))
    pygame.draw.rect(player_img, (0,0,0), (8,6,4,4))

# Game state
player = Player(GAME_W // 2, GAME_H // 2)
# Spawn enemies at pixel positions near corners (3 total)
ghosts = [
    Ghost(24, 24, (255, 80, 80)),            # red-ish
    Ghost(GAME_W - 24, 24, (80, 200, 255)),  # cyan-ish
    Ghost(24, GAME_H - 24, (255, 200, 80)),  # orange-ish
]
pellets = []
played_events = []  # {freq,duration,time}
last_export_at = 0.0  # debounce for export key
score = 0
lives = 1
game_over = False
exported_on_game_over = False
last_exported_file = None
high_score = 0

# Pellets across open arena
num_small = 120
margin = 16
for _ in range(num_small):
    x = random.randint(margin, GAME_W - margin)
    y = random.randint(margin, GAME_H - margin)
    color = (108,204,255) if random.random()<0.5 else (248,204,255)
    pellets.append(Pellet(x, y, 'small', color))

# Big pellets at four corners, now moving and larger
big_positions_px = [
    (margin, margin),
    (GAME_W - margin, margin),
    (margin, GAME_H - margin),
    (GAME_W - margin, GAME_H - margin),
]
for x, y in big_positions_px:
    pellets.append(Pellet(x, y, 'big', (255,160,160)))

mouse_last = None
running = True
game_started = False
start_time = time.time()

# Prepare an offscreen surface for the game area.
game_surf = pygame.Surface((GAME_W, GAME_H))

# Define window rects
# Move the main game window down a bit to leave a visible gap above
MAIN_GAME_Y_OFFSET = 30
main_game_rect = pygame.Rect((SCREEN_W - GAME_W) // 2, (SCREEN_H - GAME_H) // 2 + MAIN_GAME_Y_OFFSET, GAME_W, GAME_H)
puzzle_rect = pygame.Rect(40, 200, 160, 180)
notepad_rect = pygame.Rect(450, 60, 280, 150)
system_folder_rect = pygame.Rect(150, 40, 320, 120)

# Button/UI state and cursors
puzzle_play_hovered = False
puzzle_play_pressed = False
restart_hovered = False
restart_pressed = False
start_hovered = False
start_pressed = False

# System cursor setup (retro arrow/hand); fall back gracefully if unsupported
use_system_cursors = False
current_cursor = 'arrow'
try:
    DEFAULT_CURSOR = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_ARROW)
    HAND_CURSOR = pygame.cursors.Cursor(pygame.SYSTEM_CURSOR_HAND)
    pygame.mouse.set_cursor(DEFAULT_CURSOR)
    use_system_cursors = True
except Exception:
    use_system_cursors = False

# Helper: compute Note Pad Play button rect based on text lines so it won't overlap
def get_notepad_play_button_rect():
    btn_w, btn_h = 120, 24
    note_lines = [
        "Rules & Controls:",
        " - Move mouse to steer",
        " - Dodge enemies",
        " - Big pellet = fright",
        " - P: Export+Play",
    ]
    x = notepad_rect.x + 16
    y = notepad_rect.y + 24 + len(note_lines) * 14 + 8
    return pygame.Rect(x, y, btn_w, btn_h)

# Helper: compute Puzzle window Play button rect based on its text
def get_puzzle_play_button_rect():
    btn_w, btn_h = 120, 24
    p_lines = [
        "Tips:",
        " - Fright slows foes",
        " - Difficulty grows",
        " - Corners: big pellets",
    ]
    x = puzzle_rect.x + 16
    y = puzzle_rect.y + 24 + len(p_lines) * 14 + 8
    return pygame.Rect(x, y, btn_w, btn_h)
# Helper: Restart button rect inside the game content surface
def get_restart_button_rect():
    btn_w, btn_h = 120, 28
    return pygame.Rect((GAME_W - btn_w)//2, (GAME_H)//2 + 40, btn_w, btn_h)

# Helper: Start screen panel rect (keep in one place so layout stays consistent)
def get_start_panel_rect():
    panel_w, panel_h = 360, 190
    return pygame.Rect((GAME_W - panel_w)//2, (GAME_H - panel_h)//2 - 10, panel_w, panel_h)

# Helper: Start button rect (placed below the panel to avoid overlapping footer)
def get_start_button_rect():
    btn_w, btn_h = 140, 32
    panel_rect = get_start_panel_rect()
    x = (GAME_W - btn_w)//2
    # Place inside the panel above the footer area
    y = panel_rect.bottom - 70
    return pygame.Rect(x, y, btn_w, btn_h)

# Helper: start session (from title screen)
def start_session():
    global game_started, start_time, played_events, exported_on_game_over, game_over
    game_started = True
    game_over = False
    exported_on_game_over = False
    played_events = []
    start_time = time.time()
    # (Removed auto GIF recording)

# Helper: restart game state
def restart_game():
    global score, lives, game_over, exported_on_game_over, last_exported_file
    global player, ghosts, pellets, played_events, start_time
    # Stop audio
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
    except Exception:
        pass
    score = 0
    lives = 1
    game_over = False
    exported_on_game_over = False
    last_exported_file = None
    player.x, player.y = GAME_W // 2, GAME_H // 2
    player.vx = player.vy = 0.0
    ghosts = [
        Ghost(24, 24, (255, 80, 80)),
        Ghost(GAME_W - 24, 24, (80, 200, 255)),
        Ghost(24, GAME_H - 24, (255, 200, 80)),
    ]
    pellets = []
    margin = 16
    for _ in range(120):
        x = random.randint(margin, GAME_W - margin)
        y = random.randint(margin, GAME_H - margin)
        color = (108,204,255) if random.random()<0.5 else (248,204,255)
        pellets.append(Pellet(x, y, 'small', color))
    for x,y in [(margin, margin), (GAME_W - margin, margin), (margin, GAME_H - margin), (GAME_W - margin, GAME_H - margin)]:
        pellets.append(Pellet(x, y, 'big', (255,160,160)))
    played_events = []
    start_time = time.time()

# Main loop
while running:
    dt = clock.tick(FPS) / 1000.0
    # Handle scheduled melody start aligned to beat
    if scheduled_music_start_time is not None and time.time() >= scheduled_music_start_time:
        try:
            pygame.mixer.music.play()
            print("Aligned melody playback started.")
        except Exception:
            pass
        scheduled_music_start_time = None
    # Auto-capture triggers are handled after rendering
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            elif not game_started and (event.key == pygame.K_RETURN or event.key == pygame.K_SPACE):
                start_session()
            elif event.key == pygame.K_p:
                # Debounce export to avoid repeated writes/locks
                now_t = time.time()
                if now_t - last_export_at > 0.5:
                    last_exported_file = export_and_play_melody(played_events)
                    last_export_at = now_t
            # (F8 GIF capture disabled)
        if event.type == pygame.MOUSEMOTION and game_started and not game_over:
            # Translate mouse to game-surface coordinates
            mx, my = event.pos
            content_off_x = main_game_rect.x + 1
            content_off_y = main_game_rect.y + 20
            game_mx = mx - content_off_x
            game_my = my - content_off_y
            # Initialize last position on first motion
            if mouse_last is None:
                mouse_last = (game_mx, game_my)
            dx = game_mx - mouse_last[0]
            dy = game_my - mouse_last[1]
            # Only apply when cursor is inside the game window
            if 0 <= game_mx < GAME_W and 0 <= game_my < GAME_H:
                # Set velocity to a fixed-magnitude vector in mouse move direction
                mag = math.hypot(dx, dy)
                if mag > 0.25:  # small threshold to avoid jitter
                    player.vx = (dx / mag) * PLAYER_SPEED
                    player.vy = (dy / mag) * PLAYER_SPEED
            mouse_last = (game_mx, game_my)
        # Menu hover updates (always track)
        if event.type == pygame.MOUSEMOTION:
            mx, my = event.pos
            menu_hover_index = -1
            for i, r in enumerate(menu_item_rects):
                if r.collidepoint(mx, my):
                    menu_hover_index = i
                    break
            # File dropdown
            if menu_open_index == 0:
                file_menu_hover_index = -1
                for i, ir in enumerate(file_menu_item_rects):
                    if ir.collidepoint(mx, my):
                        file_menu_hover_index = i
                        break
            else:
                file_menu_hover_index = -1
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            # Prepare coordinates
            mx, my = event.pos
            content_off_x = main_game_rect.x + 1
            content_off_y = main_game_rect.y + 20
            game_mx = mx - content_off_x
            game_my = my - content_off_y
            # Press states
            if game_over and get_restart_button_rect().collidepoint(game_mx, game_my):
                restart_pressed = True
            if not game_started and get_start_button_rect().collidepoint(game_mx, game_my):
                start_pressed = True
            if get_puzzle_play_button_rect().collidepoint(mx, my):
                puzzle_play_pressed = True
            # Menu press logic
            # If clicking outside menu bar and dropdown, close
            clicked_menu_item = False
            for i, r in enumerate(menu_item_rects):
                if r.collidepoint(mx, my):
                    clicked_menu_item = True
                    menu_pressed_index = i
                    # Open File menu on mouse down for immediacy; others just highlight
                    if i == 0:
                        menu_open_index = 0
                    break
            if menu_open_index == 0:
                for i, ir in enumerate(file_menu_item_rects):
                    if ir.collidepoint(mx, my):
                        file_menu_pressed_index = i
                        clicked_menu_item = True
                        break
            if not clicked_menu_item and menu_open_index != -1:
                # Clicked elsewhere -> close menu
                menu_open_index = -1
                menu_pressed_index = -1
                file_menu_pressed_index = -1
        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            mx, my = event.pos
            content_off_x = main_game_rect.x + 1
            content_off_y = main_game_rect.y + 20
            game_mx = mx - content_off_x
            game_my = my - content_off_y
            # Activate actions only if still hovering the same button on release
            if game_over and restart_pressed and get_restart_button_rect().collidepoint(game_mx, game_my):
                # Restart the game: reset all state (preserve high_score)
                restart_game()
            if (not game_started) and start_pressed and get_start_button_rect().collidepoint(game_mx, game_my):
                start_session()
            if puzzle_play_pressed and get_puzzle_play_button_rect().collidepoint(mx, my):
                if last_exported_file and os.path.exists(last_exported_file):
                    schedule_aligned_music_play(last_exported_file, align_to='beat')
                else:
                    last_exported_file = export_and_play_melody(played_events)
            # Menu release logic
            if menu_pressed_index != -1 and menu_pressed_index < len(menu_item_rects):
                if menu_item_rects[menu_pressed_index].collidepoint(mx, my):
                    # Toggle File menu on click
                    if menu_pressed_index == 0:
                        menu_open_index = (0 if menu_open_index != 0 else -1)
                menu_pressed_index = -1
            if file_menu_pressed_index != -1 and menu_open_index == 0:
                if file_menu_item_rects and file_menu_pressed_index < len(file_menu_item_rects) and file_menu_item_rects[file_menu_pressed_index].collidepoint(mx, my):
                    # Execute File menu action
                    if file_menu_pressed_index == 0:
                        # Play Melody
                        if last_exported_file and os.path.exists(last_exported_file):
                            schedule_aligned_music_play(last_exported_file, align_to='beat')
                        else:
                            last_exported_file = export_and_play_melody(played_events)
                    elif file_menu_pressed_index == 1:
                        # Restart
                        restart_game()
                # After a selection, close the menu
                menu_open_index = -1
                file_menu_pressed_index = -1
            # Reset pressed states on mouse up
            restart_pressed = False
            start_pressed = False
            puzzle_play_pressed = False

    # Update gameplay only if not game over
    if game_started and not game_over:
        # Update player (open arena)
        player.update(dt, None)

        # update enemies: open-space chasing
        for g in ghosts:
            g.update(dt, (player.x, player.y), ghosts)

    # simple lose condition and lives: only when not game over
    if game_started and not game_over:
        now_time = time.time()
        got_hit = False
        for g in ghosts:
            if now_time >= g.fright_until:
                if math.hypot(player.x - g.x, player.y - g.y) < (player.r + GHOST_COLLISION_R):
                    got_hit = True
                    break
        if got_hit:
            # play a low buzz and lose a life or end game
            freq = 110
            duration = 0.3
            samples = synth_square(freq, duration)
            mixer.Sound(buffer=(samples*32767).astype(np.int16)).play()
            lives -= 1
            if lives <= 0:
                game_over = True
                if not exported_on_game_over:
                    last_exported_file = export_and_play_melody(played_events)
                    exported_on_game_over = True
                # update high score
                if score > high_score:
                    high_score = score
            else:
                player.x, player.y = GAME_W // 2, GAME_H // 2
                player.vx = player.vy = 0.0

    # pellet collisions only when not game over
    if game_started and not game_over:
        for i in range(len(pellets)-1, -1, -1):
            p = pellets[i]
            if math.hypot(player.x-p.x, player.y-p.y) < player.r + (12 if p.kind=='big' else 4):
                # eat
                if p.kind == 'small':
                    # Map to musical scale based on current quantized step
                    beat_duration = 60.0 / BPM
                    quantize_duration = beat_duration / QUANTIZE
                    step_index = int((time.time() - start_time) / quantize_duration)
                    freq = scale_freq_for_step(step_index)
                    duration = 0.18
                    samples = synth_square(freq, duration)
                    s = mixer.Sound(buffer=(samples*32767).astype(np.int16))
                    s.play()
                    played_events.append((freq, duration, time.time()-start_time))
                    score += 10
                else:
                    # big pellet -> frighten ghosts
                    freq = 220
                    duration = 0.4
                    samples = synth_square(freq, duration)
                    s = mixer.Sound(buffer=(samples*32767).astype(np.int16))
                    s.play()
                    played_events.append((freq,duration,time.time()-start_time))
                    score += 50
                    # Frighten all ghosts for a few seconds
                    fright_secs = 2.0
                    until = time.time() + fright_secs
                    for g in ghosts:
                        g.fright_until = until
                pellets.pop(i)

    # Update hover states and mouse cursor each frame
    mx_now, my_now = pygame.mouse.get_pos()
    # Puzzle button hover in screen coords
    puzzle_play_hovered = get_puzzle_play_button_rect().collidepoint(mx_now, my_now)
    # Restart hover only when game over (in game content coords)
    content_off_x = main_game_rect.x + 1
    content_off_y = main_game_rect.y + 20
    game_mx_now = mx_now - content_off_x
    game_my_now = my_now - content_off_y
    restart_hovered = game_over and get_restart_button_rect().collidepoint(game_mx_now, game_my_now)
    start_hovered = (not game_started) and get_start_button_rect().collidepoint(game_mx_now, game_my_now)
    # Set mouse cursor style
    hovered_any = bool(puzzle_play_hovered or restart_hovered or start_hovered or menu_hover_index != -1 or file_menu_hover_index != -1)
    if use_system_cursors:
        try:
            if hovered_any and current_cursor != 'hand':
                pygame.mouse.set_cursor(HAND_CURSOR)
                current_cursor = 'hand'
            elif not hovered_any and current_cursor != 'arrow':
                pygame.mouse.set_cursor(DEFAULT_CURSOR)
                current_cursor = 'arrow'
        except Exception:
            pass

    # --- Render game into game_surf ---
    game_surf.fill(C_WHITE)
    # subtle grid
    for x in range(0, GAME_W, GRID):
        pygame.draw.line(game_surf, (230,230,230), (x,0),(x,GAME_H))
    for y in range(0, GAME_H, GRID):
        pygame.draw.line(game_surf, (230,230,230), (0,y),(GAME_W,y))

    # no walls in open arena

    # pellets (update big pellets only if not game over)
    for p in pellets:
        if not game_over:
            p.update(dt)
        # custom visuals for pellets
        if p.kind == 'big':
            draw_big_pellet_sprite(game_surf, p.x, p.y, p.size, p.color)
        else:
            # Pixel-style small pellet (square)
            pygame.draw.rect(game_surf, p.color, pygame.Rect(int(p.x - p.size//2), int(p.y - p.size//2), p.size, p.size))
    # ghosts
    now = time.time()
    for g in ghosts:
        frightened = now < g.fright_until
        col = (80, 120, 255) if frightened else g.color
        draw_ghost_sprite(game_surf, g.x, g.y, col, frightened)
    # HUD: score, lives, difficulty
    elapsed = max(0.0, time.time() - start_time) if game_started else 0.0
    diff_mult = min(DIFF_MAX_MULTIPLIER, 1.0 + DIFF_GROWTH_PER_SEC * elapsed) if game_started else 1.0
    hud_text = f"Score: {score}   Lives: {lives}   Difficulty x{diff_mult:.2f}"
    hud_surf = CHICAGO_FONT.render(hud_text, True, C_BLACK)
    game_surf.blit(hud_surf, (8, 4))

    # player
    game_surf.blit(player_img, (player.x-12, player.y-12))

    # Start screen overlay
    if not game_started:
        overlay = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        overlay.fill((255,255,255, 210))
        game_surf.blit(overlay, (0,0))
        # Centered Ark-style panel
        panel_rect = get_start_panel_rect()
        draw_ark_title_panel(
            game_surf, panel_rect,
            title="MELODY MEMORY",
            subtitle="Retro Rhythm Maze",
            footer="Press Enter / Click Start"
        )
        # Start button placed below the panel
        btn_rect = get_start_button_rect()
        draw_button(game_surf, btn_rect, "Start", hovered=start_hovered, pressed=start_pressed)
    # Game Over overlay and Restart button; also show score/high score
    elif game_over:
        overlay = pygame.Surface((GAME_W, GAME_H), pygame.SRCALPHA)
        overlay.fill((255,255,255, 210))
        game_surf.blit(overlay, (0,0))
        go_text = "GAME OVER"
        go_surf = CHICAGO_FONT.render(go_text, True, C_BLACK)
        game_surf.blit(go_surf, ((GAME_W - go_surf.get_width())//2, (GAME_H)//2 - 10))
        # current and high score
        score_text = CHICAGO_FONT.render(f"Score: {score}", True, C_BLACK)
        hs_text = CHICAGO_FONT.render(f"High Score: {high_score}", True, C_BLACK)
        game_surf.blit(score_text, ((GAME_W - score_text.get_width())//2, (GAME_H)//2 + 4))
        game_surf.blit(hs_text, ((GAME_W - hs_text.get_width())//2, (GAME_H)//2 + 18))
        # Restart button with hover/pressed styling (only when game over)
        btn_restart_rect = get_restart_button_rect()
        draw_button(game_surf, btn_restart_rect, "Restart", hovered=restart_hovered, pressed=restart_pressed)

    # --- Draw Desktop ---
    screen.blit(desktop_bg, (0, 0))
    draw_menu_bar(screen)

    # Draw windows (inactive first, active last)
    draw_mac_window(screen, system_folder_rect, "System Folder")
    draw_mac_window(screen, notepad_rect, "Note Pad")
    draw_mac_window(screen, puzzle_rect, "Puzzle")
    # Populate side windows with helpful content and controls
    # System Folder: tuning info
    sys_x, sys_y = system_folder_rect.x + 8, system_folder_rect.y + 24
    sys_lines = [
        "Tuning:",
        f" Base Speed: {ENEMY_BASE_SPEED:.0f}",
        f" Fright x: {ENEMY_FRIGHT_FACTOR}",
        f" Steer: {ENEMY_STEER_BLEND}",
        f" Diff/sec: {DIFF_GROWTH_PER_SEC}",
        f" Diff max: {DIFF_MAX_MULTIPLIER}",
        f" Move: uniform",
        f" Player spd: {PLAYER_SPEED:.1f}/f",
        f" Ghost R: {GHOST_COLLISION_R}",
        f" Beat: ON @{int(BPM)} BPM",
        f" Key: {SCALE_NAME}",
    ]
    for i, line in enumerate(sys_lines):
        surf = CHICAGO_FONT.render(line, True, C_BLACK)
        screen.blit(surf, (sys_x, sys_y + i*14))

    # Note Pad: rules
    note_x, note_y = notepad_rect.x + 8, notepad_rect.y + 24
    note_lines = [
        "Rules & Controls:",
        " - Move mouse to steer",
        " - Dodge enemies",
        " - Big pellet = fright",
        " - P: Export+Play",
    ]
    for i, line in enumerate(note_lines):
        surf = CHICAGO_FONT.render(line, True, C_BLACK)
        screen.blit(surf, (note_x, note_y + i*14))

    # Puzzle: tips
    p_x, p_y = puzzle_rect.x + 8, puzzle_rect.y + 24
    p_lines = [
        "Tips:",
        " - Fright slows foes",
        " - Difficulty grows",
        " - Corners: big pellets",
    ]
    for i, line in enumerate(p_lines):
        surf = CHICAGO_FONT.render(line, True, C_BLACK)
        screen.blit(surf, (p_x, p_y + i*14))
    p_btn_rect = get_puzzle_play_button_rect()
    draw_button(screen, p_btn_rect, "Play Melody", hovered=puzzle_play_hovered, pressed=puzzle_play_pressed)
    
    # Draw the main game window (active)
    draw_mac_window(screen, main_game_rect, "Control Panel", is_active=True)
    
    # Blit the rendered game into its window
    screen.blit(game_surf, (main_game_rect.x + 1, main_game_rect.y + 20))

    # Draw dropdown menus last so they appear on top
    draw_file_menu(screen)

    # (Screenshot and GIF capture disabled)

    pygame.display.flip()

# On exit, write recorded events into a simple WAV by concatenation
if played_events:
    # stop/unload music to avoid file lock
    try:
        if pygame.mixer.music.get_busy():
            pygame.mixer.music.stop()
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
    except Exception:
        pass
    sample_rate = 44100
    out = np.zeros(1, dtype=np.float32)
    for f,d,t in played_events:
        s = synth_square(f, d, sample_rate)
        out = np.concatenate([out, s])
    # write to a different filename to avoid clobbering the playback file
    concat_name = 'melody_export_concat.wav'
    try:
        write_wav(concat_name, out, sample_rate)
    except PermissionError:
        ts = int(time.time())
        concat_name = f'melody_export_concat_{ts}.wav'
        write_wav(concat_name, out, sample_rate)

pygame.quit()
sys.exit()
