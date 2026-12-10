// Moniteur de niveau sonore temps réel (vumètre dBFS) réutilisable.
//
// Mesure le signal RÉELLEMENT lu par un élément <audio> du navigateur via
// Web Audio API (MediaElementAudioSourceNode + AnalyserNode). Le dBFS est
// une mesure numérique relative au maximum représentable (0 dBFS) : ce
// moniteur n'est PAS un sonomètre acoustique et ne prétend rien mesurer
// côté backend : seules les données du flux lu sont affichées.
//
// Affichage :
// - deux barres horizontales (gauche / droite) pour une source stéréo,
//   une barre unique pour une source mono ;
// - niveau instantané RMS (ballistique douce) et crête (peak hold) ;
// - échelle graduée -60 … 0 dBFS avec zones normale / élevée / saturation ;
// - indicateur de crête bloquant (LED "clip", réinitialisable au clic) ;
// - historique visuel récent (~10 s) du niveau ;
// - état "à l'arrêt" honnête : aucune fausse valeur quand le lecteur est
//   arrêté (barres vides, mesures à -∞).
//
// Détection mono/stéréo : certains navigateurs annoncent 2 canaux même
// pour une source mono ; la classification se fait par trame sur les
// données réelles (R strictement silencieux pendant que L est actif =
// mono). La classification se corrige d'elle-même si la source change.
//
// Le contexte audio n'est créé qu'à la première lecture (politique
// autoplay des navigateurs) ; destruction propre via destroy().

const FLOOR_DB = -60;
const CEIL_DB = 0;
const SCALE_TICKS = [-60, -48, -36, -24, -18, -12, -6, 0];
const CLIP_LEVEL = 0.999;             // ≈ -0,01 dBFS : écrêtage numérique réel
const PEAK_HOLD_MS = 1400;            // maintien du marqueur de crête
const HISTORY_SECONDS = 10;

function dbFromAmplitude(value) {
  if (value <= 0 || !Number.isFinite(value)) return -Infinity;
  return 20 * Math.log10(value);
}

function clampDb(db) {
  if (!Number.isFinite(db) || db < FLOOR_DB) return FLOOR_DB;
  return Math.min(db, CEIL_DB);
}

function dbFraction(db) {
  return (clampDb(db) - FLOOR_DB) / (CEIL_DB - FLOOR_DB);
}

function zoneClass(db) {
  if (db > -6) return "hot";
  if (db > -12) return "elevated";
  return "normal";
}

const dpr = () => window.devicePixelRatio || 1;

export class LevelMeter {
  constructor(audioEl, { label = "Niveau de lecture" } = {}) {
    this.audio = audioEl;
    this.label = label;
    this.ctx = null;
    this.sourceNode = null;
    this.analysers = [];          // 2 analyseurs (gauche / droite)
    this.channels = 2;
    this.raf = null;
    this.peak = [-Infinity, -Infinity];     // niveaux affichés (ballistique)
    this.peakHold = [-Infinity, -Infinity]; // marqueurs de crête maintenus
    this.peakHoldAt = [0, 0];
    this.clipAt = 0;
    this.clipDetected = false;
    this.history = [];            // [niveauL, niveauR]
    this.buffers = [null, null];
    this.readouts = {};
    this._buildDom();
    this._bindAudio();
  }

  // ---------------------------------------------------------------- DOM
  _buildDom() {
    this.root = document.createElement("section");
    this.root.className = "level-meter";
    this.root.setAttribute("aria-label", this.label);
    this.root.setAttribute("role", "status");

    // Échelle graduée au-dessus des barres.
    const scale = document.createElement("div");
    scale.className = "meter-scale mono";
    for (const tick of SCALE_TICKS) {
      const cell = document.createElement("span");
      cell.textContent = String(tick);
      scale.append(cell);
    }

    // Barres L / R dessinées sur canvas (fluide, sans reflow DOM).
    this.barsCanvas = document.createElement("canvas");
    this.barsCanvas.className = "meter-bars";
    this.barsCanvas.setAttribute("aria-hidden", "true");

    // Historique récent.
    this.historyCanvas = document.createElement("canvas");
    this.historyCanvas.className = "meter-history";
    this.historyCanvas.setAttribute("aria-hidden", "true");

    // Bandeau : état, mesures de niveau et crête, LED de crête.
    const foot = document.createElement("div");
    foot.className = "meter-foot";
    this.statusEl = document.createElement("span");
    this.statusEl.className = "meter-status";
    this.statusEl.textContent = "À l'arrêt — démarrez la lecture";
    const values = document.createElement("div");
    values.className = "meter-values mono";
    this.readouts.rmsL = document.createElement("span");
    this.readouts.rmsR = document.createElement("span");
    this.readouts.peak = document.createElement("span");
    values.append(this.readouts.rmsL, this.readouts.rmsR, this.readouts.peak);
    this.clipLed = document.createElement("button");
    this.clipLed.type = "button";
    this.clipLed.className = "meter-clip";
    this.clipLed.title = "Indicateur de crête (écrêtage à 0 dBFS) — cliquer pour réarmer";
    this.clipLed.setAttribute("aria-label", "Indicateur d'écrêtage — cliquer pour réarmer");
    this.clipLed.append(document.createTextNode("CLIP"));
    this.clipLed.addEventListener("click", () => this.resetClip());
    foot.append(this.statusEl, values, this.clipLed);

    this.root.append(scale, this.barsCanvas, this.historyCanvas, foot);
    this.drawIdle();
    this._resizeCanvases();

    this.resizeObserver = new ResizeObserver(() => this._resizeCanvases());
    this.resizeObserver.observe(this.root);
  }

  _resizeCanvases() {
    for (const canvas of [this.barsCanvas, this.historyCanvas]) {
      const ratio = dpr();
      const width = Math.max(80, canvas.clientWidth);
      canvas.width = Math.round(width * ratio);
      canvas.height = Math.round(canvas.clientHeight * ratio);
    }
    this._redrawAll();
  }

  _bindAudio() {
    // Création du graphe audio à la première lecture (geste utilisateur).
    this._onPlay = () => this._ensureGraph();
    this.audio.addEventListener("play", this._onPlay);
    this.audio.addEventListener("playing", () => this._startLoop());
    this.audio.addEventListener("pause", () => this._stopLoop());
    this.audio.addEventListener("ended", () => this._stopLoop());
    this.audio.addEventListener("emptied", () => this._stopLoop());
  }

  _ensureGraph() {
    if (this.ctx) {
      if (this.ctx.state === "suspended") this.ctx.resume();
      return;
    }
    const AudioContextCtor = window.AudioContext ?? window.webkitAudioContext;
    if (!AudioContextCtor) {
      this.statusEl.textContent = "Web Audio non disponible dans ce navigateur";
      return;
    }
    try {
      this.ctx = new AudioContextCtor();
      this.sourceNode = this.ctx.createMediaElementSource(this.audio);
      const splitter = this.ctx.createChannelSplitter(2);
      this.sourceNode.connect(splitter);
      for (let index = 0; index < 2; index += 1) {
        const analyser = this.ctx.createAnalyser();
        analyser.fftSize = 2048;
        analyser.smoothingTimeConstant = 0;   // mesures brutes, ballistique maison
        splitter.connect(analyser, index);
        this.analysers.push(analyser);
        this.buffers[index] = new Float32Array(analyser.fftSize);
      }
      // Le son doit continuer d'être audible après passage dans le graphe.
      this.sourceNode.connect(this.ctx.destination);
      this.ctx.resume();
      this.statusEl.textContent = "Lecture en cours — mesure du flux";
    } catch {
      this.ctx = null;
      this.statusEl.textContent = "Mesure indisponible : la lecture reste utilisable";
    }
  }

  _startLoop() {
    if (!this.raf) {
      const tick = () => {
        this._measure();
        this._redrawAll();
        this.raf = requestAnimationFrame(tick);
      };
      this.raf = requestAnimationFrame(tick);
    }
  }

  _stopLoop() {
    if (this.raf) {
      cancelAnimationFrame(this.raf);
      this.raf = null;
    }
    // Honnêteté : lecteur arrêté = aucune valeur prétendue.
    this.peak = [-Infinity, -Infinity];
    this.peakHold = [-Infinity, -Infinity];
    this.history = [];
    this.statusEl.textContent = "À l'arrêt — démarrez la lecture";
    this.readouts.rmsL.textContent = "Niveau : —";
    this.readouts.rmsR.textContent = "";
    this.readouts.peak.textContent = "Crête : —";
    this.drawIdle();
  }

  // ------------------------------------------------------------ mesures
  _measure() {
    if (!this.ctx || this.analysers.length === 0) return;
    const now = performance.now();
    const frameMax = [0, 0];
    for (let channel = 0; channel < 2; channel += 1) {
      const analyser = this.analysers[channel];
      analyser.getFloatTimeDomainData(this.buffers[channel]);
      const data = this.buffers[channel];
      let peakAmplitude = 0;
      let sumSquares = 0;
      for (let i = 0; i < data.length; i += 1) {
        const value = data[i];
        const magnitude = value < 0 ? -value : value;
        if (magnitude > peakAmplitude) peakAmplitude = magnitude;
        sumSquares += value * value;
      }
      frameMax[channel] = peakAmplitude;

      const rmsDb = dbFromAmplitude(Math.sqrt(sumSquares / data.length));
      const peakDb = dbFromAmplitude(peakAmplitude);

      if (peakAmplitude >= CLIP_LEVEL) {
        this.clipDetected = true;
        this.clipAt = now;
      }
      // Attaque immédiate, relâchement doux (lisibilité, sans clignotement).
      if (rmsDb > this.peak[channel]) this.peak[channel] = rmsDb;
      else this.peak[channel] += (rmsDb - this.peak[channel]) * 0.18;
      // Marqueur de crête maintenu puis décroissant.
      if (peakDb >= this.peakHold[channel] || now - this.peakHoldAt[channel] > PEAK_HOLD_MS) {
        this.peakHold[channel] = peakDb;
        this.peakHoldAt[channel] = now;
      }
    }

    // Mono/stéréo sur les données réelles : le navigateur livre le mono sur
    // le canal gauche et un canal droit strictement silencieux.
    const stereo = !(frameMax[0] > 0 && frameMax[1] === 0);
    if (stereo !== (this.channels === 2)) {
      this.channels = stereo ? 2 : 1;
      if (!stereo) {
        this.peak[1] = -Infinity;
        this.peakHold[1] = -Infinity;
      }
    }

    this.history.push([this.peak[0], this.peak[1]]);
    if (this.history.length > HISTORY_SECONDS * 60) this.history.shift();

    const label = this.channels === 2 ? "Stéréo" : "Mono";
    this.readouts.rmsL.textContent = this.channels === 2
      ? `Niveau L : ${formatDb(this.peak[0])}`
      : `Niveau : ${formatDb(this.peak[0])}`;
    this.readouts.rmsR.textContent = this.channels === 2 ? `Niveau R : ${formatDb(this.peak[1])}` : "";
    const holdDb = Math.max(...this.peakHold);
    this.readouts.peak.textContent = `Crête : ${formatDb(holdDb)}`;
    this.clipLed.classList.toggle("is-clip", this.clipDetected);
    this.statusEl.textContent = this.clipDetected
      ? `${label} — écrêtage détecté`
      : `${label} — lecture en cours`;
  }

  // ------------------------------------------------------------ dessins
  drawIdle() {
    this._drawBars(null, null);
    this._drawHistory([]);
  }

  _redrawAll() {
    const playing = this.ctx !== null && !this.audio.paused && !this.audio.ended;
    this._drawBars(playing ? this.peak : null, playing ? this.peakHold : null);
    this._drawHistory(playing ? this.history : []);
  }

  _drawBars(current, holds) {
    const canvas = this.barsCanvas;
    const context = this._context2d(canvas);
    if (!context) return;
    const width = canvas.width;
    const height = canvas.height;
    context.clearRect(0, 0, width, height);

    const channels = Math.max(1, this.channels);
    const gap = 6 * dpr();
    const barHeight = (height - gap * (channels - 1)) / channels;
    const names = channels === 2 ? ["L", "R"] : ["Mono"];

    // Zones de fond : normale (< -12), élevée (-12 → -6), proche saturation (> -6).
    const fraction12 = dbFraction(-12);
    const fraction6 = dbFraction(-6);
    for (let channel = 0; channel < channels; channel += 1) {
      const y = channel * (barHeight + gap);
      context.fillStyle = "rgba(200, 177, 228, 0.18)";
      context.fillRect(0, y, width * fraction12, barHeight);
      context.fillStyle = "rgba(155, 114, 207, 0.22)";
      context.fillRect(width * fraction12, y, width * (fraction6 - fraction12), barHeight);
      context.fillStyle = "rgba(186, 26, 26, 0.22)";
      context.fillRect(width * fraction6, y, width * (1 - fraction6), barHeight);

      // Graduations verticales.
      context.strokeStyle = "rgba(101, 90, 114, 0.35)";
      context.lineWidth = 1;
      for (const tick of SCALE_TICKS) {
        const x = Math.round(width * dbFraction(tick)) + 0.5;
        context.beginPath();
        context.moveTo(x, y);
        context.lineTo(x, y + barHeight);
        context.stroke();
      }

      if (current) {
        const db = current[channel] ?? -Infinity;
        const value = dbFraction(db);
        const color = zoneClass(db) === "hot" ? "#ba1a1a"
          : zoneClass(db) === "elevated" ? "#9b4500"
            : "#532b88";
        context.fillStyle = color;
        context.fillRect(0, y + 1, Math.max(1, width * value), barHeight - 2);

        // Marqueur de crête maintenu.
        const hold = holds?.[channel];
        if (Number.isFinite(hold)) {
          const hx = Math.round(width * dbFraction(hold)) + 0.5;
          context.strokeStyle = "#2f184b";
          context.lineWidth = 2;
          context.beginPath();
          context.moveTo(hx, y);
          context.lineTo(hx, y + barHeight);
          context.stroke();
        }
      }

      // Libellé du canal.
      context.fillStyle = "rgba(47, 24, 75, 0.75)";
      context.font = `${10 * dpr()}px system-ui, sans-serif`;
      context.textBaseline = "top";
      context.fillText(names[channel], 4 * dpr(), y + 2);
    }
  }

  _drawHistory(history) {
    const canvas = this.historyCanvas;
    const context = this._context2d(canvas);
    if (!context) return;
    const width = canvas.width;
    const height = canvas.height;
    context.clearRect(0, 0, width, height);
    context.fillStyle = "rgba(200, 177, 228, 0.12)";
    context.fillRect(0, 0, width, height);
    if (!history.length) {
      context.fillStyle = "rgba(101, 90, 114, 0.8)";
      context.font = `${10 * dpr()}px system-ui, sans-serif`;
      context.textAlign = "center";
      context.fillText("Historique du niveau (10 s)", width / 2, height / 2 + 4 * dpr());
      context.textAlign = "left";
      return;
    }
    const columns = history.length;
    const columnWidth = width / (HISTORY_SECONDS * 60);
    const half = this.channels === 2 ? 0.5 : 1;
    for (let index = 0; index < columns; index += 1) {
      const [l, r] = history[index];
      const x = width - (columns - index) * columnWidth;
      if (this.channels === 2) {
        const lh = Math.max(1, height * dbFraction(l) * half);
        const rh = Math.max(1, height * dbFraction(r) * half);
        context.fillStyle = zoneClass(l) === "hot" ? "#ba1a1a"
          : zoneClass(l) === "elevated" ? "#9b4500" : "#532b88";
        context.fillRect(x, height / 2 - lh, columnWidth * 0.8, lh);
        context.fillStyle = "rgba(155, 114, 207, 0.75)";
        context.fillRect(x, height / 2, columnWidth * 0.8, rh);
      } else {
        context.fillStyle = zoneClass(l) === "hot" ? "#ba1a1a"
          : zoneClass(l) === "elevated" ? "#9b4500" : "#532b88";
        const lh = Math.max(1, height * dbFraction(l));
        context.fillRect(x, height - lh, columnWidth * 0.8, lh);
      }
    }
  }

  _context2d(canvas) {
    if (!canvas.width || !canvas.height) return null;
    return canvas.getContext("2d");
  }

  resetClip() {
    this.clipDetected = false;
    this.clipLed.classList.remove("is-clip");
  }

  destroy() {
    if (this.destroyed) return;   // idempotent : l'écran ET la navigation peuvent le demander
    this.destroyed = true;
    this.resizeObserver.disconnect();
    if (this.raf) cancelAnimationFrame(this.raf);
    this.audio.removeEventListener("play", this._onPlay);
    try {
      this.sourceNode?.disconnect();
      this.analysers.forEach((a) => a.disconnect());
      // close() rejette si le contexte est déjà fermé : on neutralise la promesse.
      this.ctx?.close().catch(() => {});
    } catch { /* élément déjà démonté */ }
  }
}

function formatDb(db) {
  if (!Number.isFinite(db)) return "-∞ dBFS";
  return `${db <= FLOOR_DB ? "-60" : db.toFixed(1)} dBFS`;
}

// Fabrique pratique : attache le vumètre à un lecteur et retourne
// l'élément à insérer dans la vue (destroy() reste accessible via
// element.meterApi.destroy()).
export function createLevelMeter(audioEl, options = {}) {
  const meter = new LevelMeter(audioEl, options);
  meter.root.dataset.meter = "1";
  meter.root.meterApi = meter;
  return meter.root;
}
