// Rendu SVG de la timeline multipiste (éditeur de montage).
//
// Pistes conceptuelles (conception de l'interface, section 5.6) :
//   0. Génériques  — blocs Dark Amethyst avec symbole de verrou (protégés)
//   1. Voix off    — blocs Indigo Velvet, interventions numérotées
//   2. Chants      — blocs Wisteria à contour Lavender Purple + enveloppe de ducking
//   3. Fond dédié  — surface claire à contour Lavender Purple
//
// La couleur ne porte jamais l'information seule : chaque bloc affiche son
// libellé, les génériques portent le symbole de verrou.

import { el, formatDuration } from "./format.js";

const LANE_HEIGHT = 62;
const RULER_HEIGHT = 30;
const COLORS = {
  laneBackgrounds: ["#fbf9fd", "#fbf9fd", "#fbf9fd", "#fbf9fd"],
  jingle: "#2f184b",
  voice: "#532b88",
  song: "#c8b1e4",
  songBorder: "#9b72cf",
  songText: "#2f184b",
  bed: "#f4effa",
  bedBorder: "#9b72cf",
  bedText: "#2f184b",
  ruler: "#e7def0",
  playhead: "#9b72cf",
  text: "#2f184b",
};

export class TimelineView {
  constructor(container, options = {}) {
    this.container = container;
    this.pxPerSecond = options.pxPerSecond ?? 12;
    this.onSegmentClick = options.onSegmentClick ?? (() => {});
    this.onSeek = options.onSeek ?? (() => {});
    this.segments = [];
    this.totalMs = 0;
    this.selectedId = null;
    this.svg = null;
    this.playheadLine = null;
    this.playheadGroup = null;
  }

  setData(timeline) {
    this.segments = timeline.segments ?? [];
    this.totalMs = timeline.total_duration_ms ?? 0;
    this.render();
  }

  setZoom(pxPerSecond) {
    this.pxPerSecond = Math.max(2, Math.min(400, pxPerSecond));
    this.render();
  }

  setSelected(label) {
    this.selectedId = label;
    this.render();
  }

  durationSeconds() {
    return this.totalMs / 1000;
  }

  width() {
    return Math.max(600, this.durationSeconds() * this.pxPerSecond + 24);
  }

  render() {
    const width = this.width();
    const height = RULER_HEIGHT + LANE_HEIGHT * 4 + 8;
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Timeline multipiste du montage");
    svg.classList.add("timeline-svg");

    // Règle temporelle cliquable (recherche temporelle).
    const ruler = document.createElementNS(ns, "rect");
    ruler.setAttribute("x", 0); ruler.setAttribute("y", 0);
    ruler.setAttribute("width", width); ruler.setAttribute("height", RULER_HEIGHT);
    ruler.setAttribute("fill", "#ffffff");
    ruler.classList.add("timeline-ruler-hit");
    ruler.addEventListener("click", (event) => {
      const rect = svg.getBoundingClientRect();
      const x = (event.clientX - rect.left) * (width / rect.width);
      this.onSeek(x / this.pxPerSecond);
    });
    svg.append(ruler);
    this._drawRulerTicks(svg, width);

    // Pistes.
    const lanes = [
      { title: "Génériques", kinds: ["jingle_in", "jingle_out"] },
      { title: "Voix off", kinds: ["voice"] },
      { title: "Chants", kinds: ["song"] },
      { title: "Fond dédié", kinds: ["bed"] },
    ];
    lanes.forEach((lane, index) => {
      const y = RULER_HEIGHT + index * LANE_HEIGHT;
      const background = document.createElementNS(ns, "rect");
      background.setAttribute("x", 0); background.setAttribute("y", y);
      background.setAttribute("width", width); background.setAttribute("height", LANE_HEIGHT);
      background.setAttribute("fill", index % 2 === 0 ? "#ffffff" : "#fbf9fd");
      background.setAttribute("stroke", COLORS.ruler);
      svg.append(background);

      const label = document.createElementNS(ns, "text");
      label.setAttribute("x", 8); label.setAttribute("y", y + 16);
      label.setAttribute("class", "timeline-lane-label");
      label.setAttribute("fill", "#655a72");
      label.textContent = lane.title;
      svg.append(label);
    });

    // Séparateurs de pistes.
    for (let index = 0; index <= 4; index += 1) {
      const line = document.createElementNS(ns, "line");
      const y = RULER_HEIGHT + index * LANE_HEIGHT;
      line.setAttribute("x1", 0); line.setAttribute("x2", width);
      line.setAttribute("y1", y); line.setAttribute("y2", y);
      line.setAttribute("stroke", COLORS.ruler);
      svg.append(line);
    }

    // Blocs.
    for (const segment of this.segments) {
      const laneIndex = lanes.findIndex((lane) => lane.kinds.includes(segment.kind));
      if (laneIndex < 0) continue;
      this._drawBlock(svg, ns, segment, RULER_HEIGHT + laneIndex * LANE_HEIGHT, width);
    }

    // Tête de lecture.
    this.playheadGroup = document.createElementNS(ns, "g");
    const playheadLine = document.createElementNS(ns, "line");
    playheadLine.setAttribute("y1", 0);
    playheadLine.setAttribute("y2", height);
    playheadLine.setAttribute("stroke", COLORS.playhead);
    playheadLine.setAttribute("stroke-width", 2);
    this.playheadLine = playheadLine;
    this.playheadGroup.append(playheadLine);
    svg.append(this.playheadGroup);

    this.container.replaceChildren(svg);
    this.svg = svg;
  }

  _drawRulerTicks(svg, width) {
    const ns = "http://www.w3.org/2000/svg";
    const totalSeconds = this.durationSeconds();
    const candidates = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800];
    const step = candidates.find((value) => value * this.pxPerSecond >= 70) ?? 1800;
    for (let second = 0; second <= totalSeconds + step; second += step) {
      const x = second * this.pxPerSecond;
      if (x > width) break;
      const tick = document.createElementNS(ns, "line");
      tick.setAttribute("x1", x); tick.setAttribute("x2", x);
      tick.setAttribute("y1", RULER_HEIGHT - 8); tick.setAttribute("y2", RULER_HEIGHT);
      tick.setAttribute("stroke", "#756982");
      svg.append(tick);
      const text = document.createElementNS(ns, "text");
      text.setAttribute("x", x + 4); text.setAttribute("y", 12);
      text.setAttribute("class", "timeline-tick-label");
      text.textContent = this._tickLabel(second, step);
      svg.append(text);
    }
  }

  _tickLabel(second, step) {
    if (second === 0) return "0:00";
    if (step < 60) {
      const minutes = Math.floor(second / 60);
      const rest = second % 60;
      return `${minutes}:${String(rest).padStart(2, "0")}`;
    }
    const minutes = Math.floor(second / 60);
    return `${minutes} min`;
  }

  _drawBlock(svg, ns, segment, laneY, width) {
    const x = segment.start_ms / 1000 * this.pxPerSecond;
    const blockWidth = Math.max(3, segment.duration_ms / 1000 * this.pxPerSecond);
    const y = laneY + 12;
    const height = LANE_HEIGHT - 24;
    const isSong = segment.kind === "song";
    const isBed = segment.kind === "bed";
    const isJingle = segment.kind === "jingle_in" || segment.kind === "jingle_out";

    const group = document.createElementNS(ns, "g");
    group.classList.add("timeline-block");
    if (this.selectedId === segment.label) group.classList.add("selected");

    const rect = document.createElementNS(ns, "rect");
    rect.setAttribute("x", x); rect.setAttribute("y", y);
    rect.setAttribute("width", blockWidth); rect.setAttribute("height", height);
    rect.setAttribute("rx", 6);
    rect.setAttribute("fill", isSong ? COLORS.song : isBed ? COLORS.bed : isJingle ? COLORS.jingle : COLORS.voice);
    rect.setAttribute("stroke", isSong || isBed ? COLORS.songBorder : "none");
    rect.setAttribute("stroke-width", isSong || isBed ? 1.5 : 0);
    rect.classList.add("timeline-block-rect");
    group.append(rect);

    if (isJingle && blockWidth > 30) {
      // Symbole de verrou dessiné : élément protégé (repère visuel + libellé).
      const lockX = x + 8;
      const lockY = y + height - 16;
      const lockBody = document.createElementNS(ns, "rect");
      lockBody.setAttribute("x", lockX); lockBody.setAttribute("y", lockY + 4);
      lockBody.setAttribute("width", 10); lockBody.setAttribute("height", 8);
      lockBody.setAttribute("rx", 2);
      lockBody.setAttribute("fill", "#c8b1e4");
      const lockShackle = document.createElementNS(ns, "path");
      lockShackle.setAttribute("d", `M ${lockX + 2} ${lockY + 4} v -3 a 3 3 0 0 1 6 0 v 3`);
      lockShackle.setAttribute("fill", "none");
      lockShackle.setAttribute("stroke", "#c8b1e4");
      lockShackle.setAttribute("stroke-width", 1.6);
      group.append(lockShackle, lockBody);
    }

    if (isSong && blockWidth > 60) {
      // Enveloppe de volume : ducking sous les voix, remontée ensuite.
      const envelope = this._songEnvelopePoints(segment);
      const path = document.createElementNS(ns, "path");
      const points = envelope.map(([timeMs, gain]) => {
        const px = segment.start_ms / 1000 * this.pxPerSecond + (timeMs - segment.start_ms) / 1000 * this.pxPerSecond;
        const py = y + height - 4 - gain * (height - 8);
        return `${px.toFixed(1)},${py.toFixed(1)}`;
      });
      path.setAttribute("d", `M ${points.join(" L ")}`);
      path.setAttribute("fill", "none");
      path.setAttribute("stroke", "#532b88");
      path.setAttribute("stroke-width", 1.4);
      path.setAttribute("opacity", 0.85);
      group.append(path);
    }

    if (blockWidth > 34) {
      const text = document.createElementNS(ns, "text");
      text.setAttribute("x", x + (isJingle && blockWidth > 30 ? 28 : 8));
      text.setAttribute("y", y + 16);
      text.setAttribute("class", "timeline-block-label");
      text.setAttribute("fill", isJingle ? "#f4effa" : COLORS.songText);
      text.textContent = segment.label;
      group.append(text);
      const duration = document.createElementNS(ns, "text");
      duration.setAttribute("x", x + (isJingle && blockWidth > 30 ? 28 : 8));
      duration.setAttribute("y", y + 30);
      duration.setAttribute("class", "timeline-block-duration");
      duration.setAttribute("fill", isJingle ? "#c8b1e4" : "#655a72");
      duration.textContent = formatDuration(segment.duration_ms);
      group.append(duration);
    }

    const hit = document.createElementNS(ns, "rect");
    hit.setAttribute("x", x); hit.setAttribute("y", y);
    hit.setAttribute("width", blockWidth); hit.setAttribute("height", height);
    hit.setAttribute("fill", "transparent");
    hit.classList.add("timeline-hit");
    hit.addEventListener("click", () => this.onSegmentClick(segment));
    group.append(hit);

    svg.append(group);
  }

  _songEnvelopePoints(segment) {
    // Points de l'enveloppe affichée : ducking sous les voix (règle G).
    const points = [[segment.start_ms, 0], [segment.start_ms + 200, 1]];
    for (const [start, end] of segment.duck_intervals_ms ?? []) {
      points.push([start, 1], [start + 500, 0.25], [end, 0.25], [end + 1500, 1]);
    }
    points.push([segment.end_ms - 200, 1], [segment.end_ms, 0]);
    return points.filter(([time]) => time >= segment.start_ms && time <= segment.end_ms);
  }

  setPlayheadSeconds(seconds) {
    if (!this.playheadLine) return;
    const x = Math.max(0, seconds * this.pxPerSecond);
    this.playheadLine.setAttribute("x1", x);
    this.playheadLine.setAttribute("x2", x);
    this.playheadGroup.setAttribute("transform", "");
  }
}

export function timelineLegend() {
  const legend = el("div", { className: "timeline-legend" });
  const items = [
    [" Générique protégé (verrou)", "legend-jingle"],
    [" Intervention vocale", "legend-voice"],
    [" Chant (avec enveloppe de ducking)", "legend-song"],
    [" Fond dédié", "legend-bed"],
  ];
  for (const [label, className] of items) {
    legend.append(el("span", { className: `legend-item ${className}` }, label));
  }
  return legend;
}
