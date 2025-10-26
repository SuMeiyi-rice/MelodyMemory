// Melody Pac - minimal playable prototype with chiptune synth
const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d');
const startBtn = document.getElementById('startBtn');
const scoreEl = document.getElementById('score');
// (removed mono filter class so canvas renders sprite colors correctly)

// window dragging removed — windows are fixed positions

// visual eat feedback
const floatingTexts = [];
function addFloatingText(x,y,text){ floatingTexts.push({x,y,text,life:60,vy:-0.6}); }
let running = false;

const WIDTH = canvas.width;
const HEIGHT = canvas.height;
const GRID = 32; // tile size in pixels

// maze: 0 = empty, 1 = wall
// maze removed

// maze removed — free movement

// ghosts
const ghosts = [];
function spawnGhosts(){
  ghosts.length = 0;
  const bases = [{x:GRID*2+GRID/2,y:GRID*2+GRID/2},{x:GRID*12+GRID/2,y:GRID*2+GRID/2},{x:GRID*2+GRID/2,y:GRID*10+GRID/2}];
  for(let i=0;i<3;i++){
    ghosts.push({x:bases[i].x,y:bases[i].y,vx:0,vy:0,color: ['#f44','#4cf','#ff8'][i],state:'roam',speed:1.0});
  }
}

function updateGhosts(){
  for(const g of ghosts){
    // simple AI: if player within 120px chase, else random roam
    const dx = player.x - g.x, dy = player.y - g.y;
    const d = Math.hypot(dx,dy);
    if(g.state !== 'fright' && d < 140){
      // chase
      g.vx = (dx/d) * g.speed;
      g.vy = (dy/d) * g.speed;
    } else if(g.state === 'fright'){
      // run away from player
      g.vx = -(dx/d) * g.speed;
      g.vy = -(dy/d) * g.speed;
    } else {
      // random slight movement
      if(Math.random() < 0.02){
        const a = Math.random()*Math.PI*2; g.vx = Math.cos(a)*g.speed; g.vy = Math.sin(a)*g.speed;
      }
    }
    // attempt move, bounce off canvas edges
    g.x += g.vx; g.y += g.vy;
    if(g.x < 8){ g.x = 8; g.vx = Math.abs(g.vx); }
    if(g.x > WIDTH-8){ g.x = WIDTH-8; g.vx = -Math.abs(g.vx); }
    if(g.y < 8){ g.y = 8; g.vy = Math.abs(g.vy); }
    if(g.y > HEIGHT-8){ g.y = HEIGHT-8; g.vy = -Math.abs(g.vy); }
    // collision with player
    if(Math.hypot(player.x-g.x, player.y-g.y) < player.r + 10){
      if(g.state === 'fright'){
        // ghost eaten: respawn
        g.x = GRID*8; g.y = GRID*8; g.state='roam';
        addFloatingText(g.x,g.y,'G!');
      } else {
        // player dies: reset
        running = false; addFloatingText(player.x,player.y,'DEAD');
      }
    }
  }
}

// convert existing pellet placement to be in corridors
// pellets placed freely in open space (no maze)

// player
const player = {x: WIDTH/2, y: HEIGHT/2, r: 12, vx:0, vy:0, angle:0};
let score = 0;

// pellets
const pellets = [];
const BIG = 'big';
const SMALL = 'small';
let pelletsLeft = 0;

// audio
let audioCtx = null;
let masterGain = null;
let recordedEvents = []; // record notes for export: {freq,duration,style,timeOffset}
let currentStyle = 'chip'; // or 'alt'
let gameStartTime = 0;

// mouse tracking
let lastMouse = null;
let mouse = {x: 0, y:0};

canvas.addEventListener('mousemove', (e)=>{
  const rect = canvas.getBoundingClientRect();
  mouse.x = e.clientX - rect.left;
  mouse.y = e.clientY - rect.top;
});

function startGame(){
  score = 0; updateScore();
  running = true;
  lastMouse = {x: mouse.x, y: mouse.y};
  initAudio();
  // mark game start time for event-relative recording
  gameStartTime = audioCtx ? audioCtx.currentTime : performance.now()/1000;
  recordedEvents.length = 0;
  // generate pellets and ghosts
  generatePellets();
  spawnGhosts();
  requestAnimationFrame(loop);
}

startBtn.addEventListener('click', startGame);

// wire play export button
document.addEventListener('DOMContentLoaded', ()=>{
  const playBtn = document.getElementById('playExport');
  if(playBtn){
    playBtn.addEventListener('click', async ()=>{
      playBtn.disabled = true;
      await renderExportedMelody();
      playBtn.disabled = false;
    });
  }
  // enable window dragging immediately
  initWindowDragging();
});

function updateScore(){ scoreEl.textContent = `Score: ${score}` }

function loop(){
  if(!running) return;
  update();
  draw();
  requestAnimationFrame(loop);
}

function update(){
  // compute mouse delta
  if(lastMouse){
    const dx = mouse.x - lastMouse.x;
    const dy = mouse.y - lastMouse.y;
    // map dx to velocity
    player.vx += dx * 0.05;
    player.vy += dy * 0.05;
    // clamp
    player.vx = Math.max(Math.min(player.vx, 6), -6);
    player.vy = Math.max(Math.min(player.vy, 6), -6);
    lastMouse = {x: mouse.x, y: mouse.y};
  }

  player.x += player.vx;
  player.y += player.vy;
  // prevent player from entering walls: if collides, revert
  if(collidesWall(player.x, player.y, player.r)){
    player.x -= player.vx; player.y -= player.vy; player.vx = 0; player.vy = 0;
  }
  // simple friction
  player.vx *= 0.95; player.vy *= 0.95;

  // wrap around
  if(player.x < -player.r) player.x = WIDTH + player.r;
  if(player.x > WIDTH + player.r) player.x = -player.r;
  if(player.y < -player.r) player.y = HEIGHT + player.r;
  if(player.y > HEIGHT + player.r) player.y = -player.r;

  // move pellets
  updatePellets();

  // update ghosts
  updateGhosts();

  // check for pellet collisions and eating
  checkCollisions();
  updateFloating();
}

function drawGrid(){
  ctx.fillStyle = '#001';
  ctx.fillRect(0,0,WIDTH,HEIGHT);
  ctx.strokeStyle = '#112';
  for(let x=0;x<WIDTH;x+=GRID){
    for(let y=0;y<HEIGHT;y+=GRID){
      ctx.strokeRect(x,y,GRID,GRID);
    }
  }
}

function draw(){
  // low-res 8-bit look: scale down then up
  ctx.save();
  // background grid
  drawGrid();

  // draw player as pixel sprite
  drawSpritePlayer(Math.round(player.x), Math.round(player.y));

  // draw pellets (blue/pink static in maze)
  for(const p of pellets){
    if(p.type === SMALL) ctx.fillStyle = (p.color === 'blue') ? '#6cf' : '#f8c';
    else ctx.fillStyle = (p.color === 'pink') ? '#f88' : '#6cf';
    ctx.fillRect(p.x-3, p.y-3, 6, 6);
  }

  // draw ghosts as pixel sprites
  for(const g of ghosts){ drawSpriteGhost(Math.round(g.x), Math.round(g.y), g.color); }

  ctx.restore();

  // draw floating texts
  ctx.save();
  ctx.fillStyle = '#000';
  ctx.font = '12px monospace';
  for(const t of floatingTexts){
    ctx.fillText(t.text, Math.round(t.x), Math.round(t.y));
  }
  ctx.restore();
}

function updateFloating(){
  for(let i=floatingTexts.length-1;i>=0;i--){
    const t = floatingTexts[i];
    t.y += t.vy; t.vy *= 0.98; t.life--;
    if(t.life<=0) floatingTexts.splice(i,1);
  }
}

function generatePellets(){
  pellets.length = 0;
  const cols = Math.floor(WIDTH / GRID);
  const rows = Math.floor(HEIGHT / GRID);
  for(let i=0;i<cols;i++){
    for(let j=0;j<rows;j++){
      // skip center area
      const x = i*GRID + GRID/2;
      const y = j*GRID + GRID/2;
      if(Math.hypot(x-player.x,y-player.y) < GRID*1.5) continue;
      // random placement
      if(Math.random() < 0.25){
        // give each small pellet a small random velocity so they drift
        const angle = Math.random() * Math.PI * 2;
        const speed = 0.2 + Math.random() * 0.6;
        const color = Math.random() < 0.5 ? 'blue' : 'pink';
        pellets.push({x,y,type:SMALL,vx:Math.cos(angle)*speed,vy:Math.sin(angle)*speed,color});
      }
    }
  }
  // place a few big pellets
  for(let k=0;k<4;k++){
    const i = Math.floor(Math.random()*cols);
    const j = Math.floor(Math.random()*rows);
    const angle = Math.random() * Math.PI * 2;
    pellets.push({x:i*GRID+GRID/2,y:j*GRID+GRID/2,type:BIG,vx:Math.cos(angle)*0.3,vy:Math.sin(angle)*0.3,color:'pink'});
  }
  pelletsLeft = pellets.length;
}

// move pellets each frame and bounce off walls
function updatePellets(dt=1){
  for(const p of pellets){
    if(typeof p.vx !== 'number') p.vx = 0;
    if(typeof p.vy !== 'number') p.vy = 0;
    p.x += p.vx * dt;
    p.y += p.vy * dt;
    // bounce inside canvas
    const margin = (p.type===SMALL)?4:8;
    if(p.x < margin){ p.x = margin; p.vx = Math.abs(p.vx); }
    if(p.x > WIDTH - margin){ p.x = WIDTH - margin; p.vx = -Math.abs(p.vx); }
    if(p.y < margin){ p.y = margin; p.vy = Math.abs(p.vy); }
    if(p.y > HEIGHT - margin){ p.y = HEIGHT - margin; p.vy = -Math.abs(p.vy); }
    // small random jitter
    if(Math.random() < 0.01){ p.vx += (Math.random()-0.5)*0.4; p.vy += (Math.random()-0.5)*0.4; }
    // clamp speed
    const max = 1.2;
    const sp = Math.hypot(p.vx,p.vy);
    if(sp > max){ p.vx = (p.vx/sp)*max; p.vy = (p.vy/sp)*max; }
  }
}

function initAudio(){
  if(audioCtx) return;
  audioCtx = new (window.AudioContext || window.webkitAudioContext)();
  masterGain = audioCtx.createGain();
  masterGain.gain.value = 0.6;
  masterGain.connect(audioCtx.destination);
  // ensure context is running (some browsers require resume after user gesture)
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(()=>{/* ignore */});
  }
}

function playNote(freq, duration=0.2, style='chip', volume=1.0, startOffset=0){
  if(!audioCtx) initAudio();
  const t0 = audioCtx.currentTime + startOffset;
  // 9-bit style: use square wave and bitcrush via periodic wave approximation
  const osc = audioCtx.createOscillator();
  osc.type = (style==='chip')?'square':'sawtooth';
  osc.frequency.setValueAtTime(freq, t0);

  const g = audioCtx.createGain();
  const vol = volume * 0.08;
  g.gain.setValueAtTime(vol, t0);
  g.gain.exponentialRampToValueAtTime(0.001, t0 + duration);

  osc.connect(g);
  g.connect(masterGain);
  osc.start(t0);
  osc.stop(t0 + duration + 0.02);

  // record for export as event relative to game start
  const timeOffset = t0 - (gameStartTime || audioCtx.currentTime);
  recordedEvents.push({freq,duration,style,time:timeOffset});
}

function eatPellet(p){
  // determine pitch base from mouse x position: left=low, right=high
  const nx = mouse.x / WIDTH; // 0..1
  // map to musical scale (C major across 3 octaves)
  const scale = [0,2,4,5,7,9,11];
  const baseMidi = 48; // C3
  const degree = Math.floor(nx * 21) % 21; // up to 21 notes
  const octave = Math.floor(degree/7);
  const note = scale[degree%7] + baseMidi + octave*12;
  const freq = 440 * Math.pow(2,(note-69)/12);

  // volume from mouse y (top=high)
  const vol = 1 - (mouse.y / HEIGHT);

  // Different sound behavior based on pellet color and type
  if(p.type === BIG){
    // big pellet: special chordy hit
    playNote(freq, 0.36, 'alt', vol, 0);
    playNote(freq/2, 0.36, 'alt', vol*0.6, 0);
    playNote(freq*1.5, 0.28, 'alt', vol*0.5, 0.02);
    addFloatingText(p.x,p.y,'+50');
    return;
  }

  if(p.color === 'blue'){
    // blue: short staccato double-tone (chip, bright)
    playNote(freq, 0.12, 'chip', vol, 0);
    // octave up shortly after
    playNote(freq*2, 0.09, 'chip', vol*0.6, 0.06);
    addFloatingText(p.x,p.y,'+10');
  } else {
    // pink (or default): warmer, longer dual-voice
    playNote(freq, 0.28, 'alt', vol*0.95, 0);
    playNote(freq/2, 0.28, 'alt', vol*0.5, 0);
    addFloatingText(p.x,p.y,'+10');
  }
}

function checkCollisions(){
  for(let i=pellets.length-1;i>=0;i--){
    const p = pellets[i];
    if(Math.hypot(player.x-p.x, player.y-p.y) < player.r + (p.type===SMALL?4:8)){
      // eat
      pellets.splice(i,1);
      pelletsLeft--;
      if(p.type===SMALL){
        score += 10;
      } else {
        score += 50;
        // toggle music style
        currentStyle = (currentStyle==='chip') ? 'alt' : 'chip';
      }
      updateScore();
      eatPellet(p);
    }
  }
  if(pelletsLeft<=0){
    endGame();
  }
}

function endGame(){
  running = false;
  // simple export: render recorded notes into an offline buffer and make downloadable blob
  exportMelody();
}

async function exportMelody(){
  // deprecated: use renderExportedMelody instead
  return renderExportedMelody();
}

function quantizeTime(timeSec, tempo, qValue){
  // qValue is fraction of whole note (e.g., 0.25 = quarter note)
  // time per whole note = 60 / tempo * 4
  const wholeNoteSec = 60 / tempo * 4;
  const grid = wholeNoteSec * qValue;
  return Math.round(timeSec / grid) * grid;
}

async function renderExportedMelody(){
  if(!audioCtx) initAudio();
  const tempoEl = document.getElementById('tempo');
  const quantEl = document.getElementById('quantize');
  const tempo = tempoEl ? Number(tempoEl.value) : 120;
  const qVal = quantEl ? Number(quantEl.value) : 0.25;

  if(recordedEvents.length===0) return null;
  // compute quantized times relative to start
  const times = recordedEvents.map(e=>e.time);
  const first = Math.min(...times);
  const relEvents = recordedEvents.map(e=>({...e, rel: e.time - first}));
  // quantize rel times
  for(const e of relEvents){ e.qtime = quantizeTime(e.rel, tempo, qVal); }
  const totalDur = Math.max(...relEvents.map(e=>e.qtime + e.duration)) + 1;

  const off = new OfflineAudioContext(1, Math.ceil(totalDur * audioCtx.sampleRate), audioCtx.sampleRate);
  const og = off.createGain(); og.gain.value = 0.9; og.connect(off.destination);
  for(const e of relEvents){
    const o = off.createOscillator(); o.type = (e.style==='chip')?'square':'sawtooth';
    o.frequency.setValueAtTime(e.freq, e.qtime + 0.01);
    const g = off.createGain(); g.gain.setValueAtTime(0.08, e.qtime + 0.01);
    g.gain.exponentialRampToValueAtTime(0.001, e.qtime + 0.01 + e.duration);
    o.connect(g); g.connect(og);
    o.start(e.qtime + 0.01);
    o.stop(e.qtime + 0.01 + e.duration + 0.02);
  }
  const rendered = await off.startRendering();

  // create blob and URL
  const wav = audioBufferToWav(rendered);
  const blob = new Blob([wav], {type:'audio/wav'});
  const url = URL.createObjectURL(blob);

  // provide download link and playback element
  const ui = document.querySelector('.window.screen-window .window-body');
  // remove old if exist
  const old = document.getElementById('export-audio'); if(old) old.remove();
  const container = document.createElement('div'); container.id = 'export-audio';
  const a = document.createElement('a'); a.href = url; a.download = 'melody.wav'; a.textContent = 'Download melody';
  const audio = document.createElement('audio'); audio.controls = true; audio.src = url; audio.style.display = 'block';
  container.appendChild(a); container.appendChild(audio);
  ui.appendChild(container);
  return {url,blob,buffer:rendered};
}

// small helper to convert AudioBuffer to WAV (16-bit PCM)
function audioBufferToWav(buffer){
  const numChannels = buffer.numberOfChannels;
  const sampleRate = buffer.sampleRate;
  const format = 1; // PCM
  const samples = buffer.getChannelData(0);
  const bufferLength = 44 + samples.length * 2;
  const view = new DataView(new ArrayBuffer(bufferLength));
  function writeString(view, offset, string){
    for(let i=0;i<string.length;i++) view.setUint8(offset+i, string.charCodeAt(i));
  }
  let offset = 0;
  writeString(view, offset, 'RIFF'); offset+=4;
  view.setUint32(offset, 36 + samples.length*2, true); offset+=4;
  writeString(view, offset, 'WAVE'); offset+=4;
  writeString(view, offset, 'fmt '); offset+=4;
  view.setUint32(offset, 16, true); offset+=4;
  view.setUint16(offset, format, true); offset+=2;
  view.setUint16(offset, 1, true); offset+=2;
  view.setUint32(offset, sampleRate, true); offset+=4;
  view.setUint32(offset, sampleRate * 2, true); offset+=4;
  view.setUint16(offset, 2, true); offset+=2;
  view.setUint16(offset, 16, true); offset+=2;
  writeString(view, offset, 'data'); offset+=4;
  view.setUint32(offset, samples.length*2, true); offset+=4;
  // write samples
  let idx = 0;
  for(let i=0;i<samples.length;i++, offset+=2){
    let s = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
  }
  return view;
}


// init mouse pos center
mouse.x = WIDTH/2; mouse.y = HEIGHT/2;
updateScore();

// simple pixel sprite drawing (procedural)
// sprite sheets (offscreen)
const sprites = {player:null, ghost:null};
let spriteTick = 0;
// optional external images
const external = {playerImg: null};
// try load external player sprite
(function tryLoadExternal(){
  const img = new Image(); img.src = 'assets/player.png';
  img.onload = ()=>{ external.playerImg = img; console.log('Loaded external player sprite'); };
  img.onerror = ()=>{/* ignore if not provided */};
})();
function makePlayerSprite(){
  const w = 16, h = 16; const off = document.createElement('canvas'); off.width=w*2; off.height=h; const octx = off.getContext('2d');
  // frame 0: mouth open
  octx.fillStyle = '#ffeb3b'; octx.fillRect(0,0,w,h);
  octx.fillStyle = '#000'; octx.fillRect(6,4,4,4); // eye
  // clear mouth triangle
  octx.fillStyle = '#000'; octx.beginPath(); octx.moveTo(8,8); octx.lineTo(14,6); octx.lineTo(14,10); octx.closePath(); octx.fill();
  // frame 1: mouth closed (circle)
  octx.fillStyle = '#ffeb3b'; octx.fillRect(w,0,w,h);
  octx.fillStyle = '#000'; octx.fillRect(w+6,4,4,4);
  return off;
}

function makeGhostSprite(){
  const w=16,h=16; const off=document.createElement('canvas'); off.width=w*2; off.height=h; const octx=off.getContext('2d');
  // two frames: normal and wobble
  // frame 0
  octx.fillStyle='#f44'; octx.fillRect(0,0,w,h);
  octx.fillStyle='#fff'; octx.fillRect(4,6,2,2); octx.fillRect(10,6,2,2); // eyes
  // frame 1 slight offset
  octx.fillStyle='#f44'; octx.fillRect(w,0,w,h);
  octx.fillStyle='#fff'; octx.fillRect(w+5,7,2,2); octx.fillRect(w+9,5,2,2);
  return off;
}

function ensureSprites(){
  if(!sprites.player) sprites.player = makePlayerSprite();
  if(!sprites.ghost) sprites.ghost = makeGhostSprite();
}

function drawSpritePlayer(cx,cy){
  ensureSprites();
  if(external.playerImg){
    const w = 24, h = 24; // draw external sprite at size
    ctx.drawImage(external.playerImg, cx-w/2, cy-h/2, w, h);
    return;
  }
  const sw = sprites.player.width/2, sh = sprites.player.height;
  const frame = Math.floor((spriteTick/10)%2);
  ctx.drawImage(sprites.player, frame*sw,0,sw,sh, cx-sw/2, cy-sh/2, sw, sh);
}

function drawSpriteGhost(cx,cy,color){
  ensureSprites();
  const sw = sprites.ghost.width/2, sh = sprites.ghost.height;
  const frame = Math.floor((spriteTick/12)%2);
  // tint ghost by drawing offscreen then tinting
  const off = document.createElement('canvas'); off.width=sw; off.height=sh; const octx=off.getContext('2d');
  octx.drawImage(sprites.ghost, frame*sw,0,sw,sh,0,0,sw,sh);
  // tint
  octx.globalCompositeOperation = 'source-atop'; octx.fillStyle = color; octx.fillRect(0,0,sw,sh);
  ctx.drawImage(off, cx-sw/2, cy-sh/2);
}

// increment tick
setInterval(()=>{ spriteTick++; }, 100);
