/**
 * The drop: a small ball of glass with moving color inside, drawn on the graphics card.
 *
 * It is the assistant. It turns slowly while it waits, faster while it works, and its outline
 * follows the voice. A browser without WebGL shows the round gradient of the stylesheet.
 */

import { reducedMotion } from "./settings";

export type Mood = "calm" | "listen" | "work" | "speak";

export interface DropState {
  mood: Mood;
  /** Loudness of the voice, from 0 to 1. */
  level: number;
}

/** How fast the color moves, and how much the drop moves by itself. */
const MOODS: Record<Mood, { speed: number; own: number }> = {
  calm: { speed: 0.16, own: 0 },
  listen: { speed: 0.3, own: 0.05 },
  work: { speed: 0.85, own: 0.1 },
  speak: { speed: 0.5, own: 0.45 },
};
/** Drawn larger than it stands, because it grows while it flies. */
const DETAIL = 1.5;

const CORNERS = "attribute vec2 at; void main() { gl_Position = vec4(at, 0.0, 1.0); }";

const DROP = `
precision highp float;
uniform vec2 size;
uniform float phase;
uniform float level;

float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}
float noise(vec2 p) {
  vec2 cell = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(cell), hash(cell + vec2(1.0, 0.0)), f.x),
    mix(hash(cell + vec2(0.0, 1.0)), hash(cell + vec2(1.0, 1.0)), f.x), f.y);
}
float clouds(vec2 p) {
  return 0.72 * noise(p) + 0.28 * noise(p * 2.1 + 7.3);
}

void main() {
  vec2 p = (gl_FragCoord.xy * 2.0 - size) / min(size.x, size.y);
  vec2 way = normalize(p + 1e-5);
  float wave = noise(way * 1.7 + vec2(phase * 0.9, -phase * 0.7)) - 0.5;
  float fine = noise(way * 4.0 - phase * 1.6) - 0.5;
  float radius = 0.76 + wave * (0.05 + level * 0.34) + fine * level * 0.1 + level * 0.06;
  float d = length(p) / radius;
  float edge = 3.0 / min(size.x, size.y);
  float shape = 1.0 - smoothstep(1.0 - edge, 1.0 + edge, d);
  if (shape <= 0.0) { gl_FragColor = vec4(0.0); return; }

  float height = sqrt(max(0.0, 1.0 - d * d));
  vec3 normal = normalize(vec3(p / radius, height + 0.02));
  // The curve of the glass pulls the color together towards the rim.
  vec2 q = (p / radius) * mix(1.35, 0.5, height) + 3.0;
  vec2 stir = vec2(clouds(q + phase * 0.6), clouds(q + vec2(5.2, 1.3) - phase * 0.5));
  float flow = clouds(q * 1.1 + 1.9 * stir + phase * 0.25);

  vec3 deep = vec3(0.01, 0.20, 0.34);
  vec3 petrol = vec3(0.00, 0.47, 0.60);
  vec3 aqua = vec3(0.40, 0.92, 0.93);
  vec3 blue = vec3(0.16, 0.42, 0.98);
  vec3 marker = vec3(1.00, 0.88, 0.36);
  vec3 color = mix(deep, petrol, smoothstep(0.1, 0.45, flow));
  color = mix(color, blue, smoothstep(0.35, 0.85, stir.x) * 0.9);
  color = mix(color, aqua, smoothstep(0.38, 0.85, flow));
  color = mix(color, marker, smoothstep(0.52, 0.9, stir.y) * 0.9);

  float rim = pow(1.0 - height, 2.6);
  color += rim * vec3(0.55, 0.85, 0.95) * (0.55 + 0.45 * normal.y);
  color += pow(max(0.0, -normal.y), 2.0) * (1.0 - rim) * vec3(0.05, 0.22, 0.24);
  // The light of a window above, soft, and the small hard point of a lamp.
  float window = smoothstep(0.30, 0.95, dot(normal, normalize(vec3(-0.35, 0.75, 0.56))));
  color = mix(color, vec3(1.0), window * window * 0.42);
  color += pow(max(dot(normal, normalize(vec3(-0.45, 0.6, 0.66))), 0.0), 90.0) * 0.9;

  float alpha = shape * mix(0.9, 1.0, rim);
  gl_FragColor = vec4(min(color, 1.0) * alpha, alpha);
}`;

function program(gl: WebGLRenderingContext): WebGLProgram | null {
  const made = gl.createProgram();
  for (const [kind, source] of [
    [gl.VERTEX_SHADER, CORNERS],
    [gl.FRAGMENT_SHADER, DROP],
  ] as const) {
    const shader = gl.createShader(kind)!;
    gl.shaderSource(shader, source);
    gl.compileShader(shader);
    gl.attachShader(made, shader);
  }
  gl.linkProgram(made);
  return gl.getProgramParameter(made, gl.LINK_STATUS) ? made : null;
}

/** Draws the drop inside `host` until the returned function is called. */
export function startDrop(host: HTMLElement, read: () => DropState): () => void {
  if (typeof WebGLRenderingContext === "undefined") return () => undefined;
  const canvas = document.createElement("canvas");
  const pixels = Math.min(devicePixelRatio, 2) * DETAIL;
  canvas.width = Math.round(host.clientWidth * pixels);
  canvas.height = Math.round(host.clientHeight * pixels);
  const gl = canvas.getContext("webgl", { alpha: true, antialias: false });
  const made = gl && program(gl);
  if (!gl || !made) return () => undefined;
  host.append(canvas);

  gl.useProgram(made);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const corner = gl.getAttribLocation(made, "at");
  gl.enableVertexAttribArray(corner);
  gl.vertexAttribPointer(corner, 2, gl.FLOAT, false, 0, 0);
  gl.viewport(0, 0, canvas.width, canvas.height);
  gl.uniform2f(gl.getUniformLocation(made, "size"), canvas.width, canvas.height);
  const phaseAt = gl.getUniformLocation(made, "phase");
  const levelAt = gl.getUniformLocation(made, "level");

  const still = reducedMotion();
  let frame = 0;
  let before = performance.now();
  let phase = 12;
  let speed = MOODS[read().mood].speed;
  let level = 0;
  const draw = (now: number) => {
    const passed = Math.min(0.05, (now - before) / 1000);
    before = now;
    const state = read();
    const mood = MOODS[state.mood];
    // Added up, because time multiplied by a changing speed would jump.
    speed += (mood.speed - speed) * Math.min(1, passed * 4);
    phase += passed * speed;
    const own = mood.own * (0.5 + 0.3 * Math.sin(now / 170) + 0.2 * Math.sin(now / 71));
    const wanted = Math.max(state.level, own);
    level += (wanted - level) * Math.min(1, passed * (wanted > level ? 18 : 7));
    gl.uniform1f(phaseAt, phase);
    gl.uniform1f(levelAt, level);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    if (!still) frame = requestAnimationFrame(draw);
  };
  draw(before);
  return () => {
    cancelAnimationFrame(frame);
    gl.getExtension("WEBGL_lose_context")?.loseContext();
    canvas.remove();
  };
}
