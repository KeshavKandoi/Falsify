"use client";

import { useEffect, useRef } from "react";

interface FluidHeroProps {
  title: string;
  subtitle?: string;
  telemetry: string;
  wordmark?: string;
}

const VERTEX_SHADER = `
attribute vec2 a_pos;
varying vec2 v_uv;
void main() {
  v_uv = a_pos * 0.5 + 0.5;
  gl_Position = vec4(a_pos, 0.0, 1.0);
}
`;

const FRAGMENT_SHADER = `
precision highp float;
varying vec2 v_uv;
uniform float u_time;
uniform vec2 u_res;
uniform vec2 u_mouse;
uniform vec2 u_vel;

float hash(vec2 p) {
  return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453123);
}

float noise(vec2 p) {
  vec2 i = floor(p);
  vec2 f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(hash(i + vec2(0.0, 0.0)), hash(i + vec2(1.0, 0.0)), u.x),
    mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), u.x),
    u.y
  );
}

float fbm(vec2 p) {
  float v = 0.0;
  float a = 0.52;
  mat2 rot = mat2(0.80, 0.60, -0.60, 0.80);
  for (int i = 0; i < 5; i++) {
    v += a * noise(p);
    p = rot * p * 2.04 + vec2(1.7, 9.2);
    a *= 0.5;
  }
  return v;
}

void main() {
  vec2 uv = v_uv;
  float aspect = u_res.x / max(u_res.y, 1.0);
  vec2 p = vec2((uv.x - 0.5) * aspect, uv.y - 0.5);
  vec2 m = vec2((u_mouse.x - 0.5) * aspect, (1.0 - u_mouse.y) - 0.5);

  float d = length(p - m);
  float swirl = exp(-d * 2.7);
  float angle = swirl * 2.4 + length(u_vel) * swirl * 6.0;
  float ca = cos(angle);
  float sa = sin(angle);
  vec2 delta = p - m;
  vec2 stirred = m + vec2(delta.x * ca - delta.y * sa, delta.x * sa + delta.y * ca);
  p = mix(p, stirred, 0.72) + u_vel * swirl * 0.45;

  float t = u_time * 0.14;
  vec2 q = vec2(
    fbm(p * 1.65 + vec2(t * 0.8, -t * 0.5)),
    fbm(p * 1.65 + vec2(5.2 - t * 0.4, 1.3 + t * 0.7))
  );
  vec2 r = vec2(
    fbm(p * 2.15 + 3.4 * q + vec2(1.7 + t * 0.6, 9.2 - t * 0.3)),
    fbm(p * 2.15 + 3.4 * q + vec2(8.3 - t * 0.5, 2.8 + t * 0.4))
  );
  float f = fbm(p * 1.85 + 2.6 * r);

  vec3 voidInk = vec3(0.035, 0.018, 0.085);
  vec3 deepIndigo = vec3(0.16, 0.06, 0.42);
  vec3 royalViolet = vec3(0.42, 0.14, 0.84);
  vec3 neonOrchid = vec3(0.76, 0.22, 0.94);
  vec3 hotMagenta = vec3(0.98, 0.24, 0.72);

  vec3 col = mix(voidInk, deepIndigo, smoothstep(0.12, 0.52, f));
  col = mix(col, royalViolet, smoothstep(0.36, 0.74, length(q)));
  col = mix(col, neonOrchid, smoothstep(0.48, 0.88, f * 0.8 + r.x * 0.38));
  col = mix(col, hotMagenta, smoothstep(0.68, 0.98, r.y * 0.8 + swirl * 0.32));

  float crest = pow(clamp(f, 0.0, 1.0), 2.2) * 0.24;
  col += vec3(0.55, 0.18, 0.88) * crest;

  float vignette = smoothstep(1.35, 0.15, length(p * vec2(0.85, 1.05)));
  col *= mix(0.45, 1.08, vignette);

  gl_FragColor = vec4(col, 1.0);
}
`;

function compileShader(gl: WebGLRenderingContext, type: number, src: string): WebGLShader | null {
  const shader = gl.createShader(type);
  if (!shader) return null;
  gl.shaderSource(shader, src);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    gl.deleteShader(shader);
    return null;
  }
  return shader;
}

export default function FluidHero({
  title,
  subtitle = "Contracts never lie.",
  telemetry,
  wordmark = "FALSIFY",
}: FluidHeroProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const container = containerRef.current;
    if (!canvas || !container || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const pointer = { x: 0.52, y: 0.48, tx: 0.52, ty: 0.48, vx: 0, vy: 0 };
    const onMove = (e: PointerEvent) => {
      const rect = container.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const nx = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const ny = Math.max(0, Math.min(1, (e.clientY - rect.top) / rect.height));
      pointer.vx = (nx - pointer.tx) * 0.8;
      pointer.vy = (ny - pointer.ty) * 0.8;
      pointer.tx = nx;
      pointer.ty = ny;
    };
    container.addEventListener("pointermove", onMove, { passive: true });

    let rafId = 0;
    const gl = canvas.getContext("webgl", { alpha: false, antialias: false, powerPreference: "low-power" });

    const resize = () => {
      const rect = container.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      if (gl) gl.viewport(0, 0, canvas.width, canvas.height);
    };
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(container);

    const start = performance.now();
    let lastFrame = -Infinity;
    const frameReady = (now: number) => {
      if (document.hidden || now - lastFrame < 1000 / 30) return false;
      lastFrame = now;
      return true;
    };

    if (gl) {
      const vs = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER);
      const fs = compileShader(gl, gl.FRAGMENT_SHADER, FRAGMENT_SHADER);
      const program = vs && fs ? gl.createProgram() : null;
      if (program && vs && fs) {
        gl.attachShader(program, vs);
        gl.attachShader(program, fs);
        gl.linkProgram(program);
      }
      if (program && gl.getProgramParameter(program, gl.LINK_STATUS)) {
        gl.useProgram(program);
        const buf = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
        const posLoc = gl.getAttribLocation(program, "a_pos");
        gl.enableVertexAttribArray(posLoc);
        gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

        const uTime = gl.getUniformLocation(program, "u_time");
        const uRes = gl.getUniformLocation(program, "u_res");
        const uMouse = gl.getUniformLocation(program, "u_mouse");
        const uVel = gl.getUniformLocation(program, "u_vel");

        const render = (now: number) => {
          rafId = requestAnimationFrame(render);
          if (!frameReady(now)) return;
          pointer.x += (pointer.tx - pointer.x) * 0.08;
          pointer.y += (pointer.ty - pointer.y) * 0.08;
          pointer.vx *= 0.92;
          pointer.vy *= 0.92;

          gl.uniform1f(uTime, (now - start) * 0.001);
          gl.uniform2f(uRes, canvas.width, canvas.height);
          gl.uniform2f(uMouse, pointer.x, pointer.y);
          gl.uniform2f(uVel, pointer.vx, pointer.vy);
          gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
        };
        rafId = requestAnimationFrame(render);

        return () => {
          cancelAnimationFrame(rafId);
          gl.deleteBuffer(buf);
          gl.deleteProgram(program);
          gl.deleteShader(vs);
          gl.deleteShader(fs);
          observer.disconnect();
          container.removeEventListener("pointermove", onMove);
        };
      }
    }

    // 2D Canvas atmospheric plasma fallback when WebGL is unavailable
    const ctx = canvas.getContext("2d");
    const render2d = (now: number) => {
      if (!ctx) return;
      rafId = requestAnimationFrame(render2d);
      if (!frameReady(now)) return;
      const t = (now - start) * 0.0007;
      pointer.x += (pointer.tx - pointer.x) * 0.08;
      pointer.y += (pointer.ty - pointer.y) * 0.08;
      const w = canvas.width;
      const h = canvas.height;
      ctx.fillStyle = "#090414";
      ctx.fillRect(0, 0, w, h);

      const blobs = [
        { cx: 0.25 + Math.sin(t) * 0.14, cy: 0.45 + Math.cos(t * 0.8) * 0.12, r: 0.65, c0: "rgba(116,44,235,0.72)", c1: "rgba(18,7,44,0)" },
        { cx: 0.72 + Math.cos(t * 0.9) * 0.12, cy: 0.35 + Math.sin(t * 1.1) * 0.14, r: 0.58, c0: "rgba(232,54,185,0.58)", c1: "rgba(25,8,54,0)" },
        { cx: pointer.x, cy: pointer.y, r: 0.48, c0: "rgba(168,72,255,0.55)", c1: "rgba(15,6,34,0)" },
      ];
      for (const b of blobs) {
        const grad = ctx.createRadialGradient(b.cx * w, b.cy * h, 0, b.cx * w, b.cy * h, b.r * Math.max(w, h));
        grad.addColorStop(0, b.c0);
        grad.addColorStop(1, b.c1);
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, w, h);
      }
    };
    rafId = requestAnimationFrame(render2d);

    return () => {
      cancelAnimationFrame(rafId);
      observer.disconnect();
      container.removeEventListener("pointermove", onMove);
    };
  }, []);

  return (
    <section className="nc-hero" ref={containerRef} aria-label="Workspace banner">
      <canvas ref={canvasRef} className="nc-fluid-canvas" aria-hidden="true" />

      {/* Giant cutout wordmark revealing the live fluid canvas inside the letters */}
      <div className="nc-wordmark-band" aria-hidden="true">
        <svg
          className="nc-wordmark-svg"
          viewBox="0 0 1200 186"
          preserveAspectRatio="none"
        >
          <defs>
            <mask id="nc-wordmark-cutout">
              <rect width="1200" height="186" fill="white" />
              <text
                x="600"
                y="162"
                textAnchor="middle"
                fill="black"
                fontFamily="Impact, 'Arial Narrow', 'Helvetica Condensed', system-ui, sans-serif"
                fontWeight="900"
                fontSize="190"
                letterSpacing="12"
                textLength="1164"
                lengthAdjust="spacingAndGlyphs"
              >
                {wordmark}
              </text>
            </mask>
          </defs>
          <rect width="1200" height="186" fill="#050408" mask="url(#nc-wordmark-cutout)" />
        </svg>
      </div>

      <div className="nc-wordmark-divider" aria-hidden="true" />

      {/* Open interactive fluid stage with bottom-center editorial headline */}
      <div className="nc-fluid-stage">
        <span className="nc-stir-hint" aria-hidden="true">Move to stir the smoke</span>
        <div className="nc-stage-copy">
          <h1>{title}</h1>
          <p className="nc-stage-sub">{subtitle}</p>
          <div className="nc-stage-meta">
            <span className="nc-meta-dot" aria-hidden="true" />
            <span>{telemetry}</span>
          </div>
        </div>
      </div>
    </section>
  );
}
