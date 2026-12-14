import { createContext, useContext, useEffect, useRef, type ReactNode } from 'react';
import { LayoutGroup, motion, useReducedMotion } from 'framer-motion';
import './intelligence-symbol.css';

export type IntelligenceState = 'idle' | 'focused' | 'researching' | 'complete' | 'unavailable';
const initial = () => ({ angle: 0, speed: 5, scale: 1, core: 1, glow: .16, opacity: 1 });
const MotionMemory = createContext<{ current: ReturnType<typeof initial> } | null>(null);
/** Preserve motion phase as the symbol travels between Home and the header. */
export function IntelligenceSymbolProvider({ children }: { children: ReactNode }) {
  const memory = useRef(initial());
  return <MotionMemory.Provider value={memory}><LayoutGroup id="research-intelligence">{children}</LayoutGroup></MotionMemory.Provider>;
}
const targets = {
  idle: { speed: 5, scale: 1, core: 1, glow: .16, opacity: 1 },
  focused: { speed: 18, scale: .89, core: 1.18, glow: .34, opacity: 1 },
  researching: { speed: 150, scale: 1.04, core: 1.12, glow: .52, opacity: 1 },
  complete: { speed: 0, scale: 1, core: 1, glow: .25, opacity: 1 },
  unavailable: { speed: 0, scale: .96, core: .85, glow: .04, opacity: .45 },
};
export function IntelligenceSymbol({ state = 'idle', small = false, activityKey = '' }: {
  state?: IntelligenceState; small?: boolean; activityKey?: string;
}) {
  const reduced = useReducedMotion(), memory = useContext(MotionMemory);
  const fallback = useRef(initial()), dynamics = memory ?? fallback;
  const svg = useRef<SVGSVGElement>(null), button = useRef<HTMLButtonElement>(null);
  const current = useRef(state), pulse = useRef(0), settle = useRef(0);
  const redraw = useRef<() => void>(() => {});
  const drag = useRef({ x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0, held: false, sx: 0, sy: 0, moved: false });
  useEffect(() => {
    if (current.current !== state) { current.current = state; pulse.current = 1; settle.current = Math.ceil(dynamics.current.angle / 120) * 120; }
    redraw.current();
  }, [state, dynamics]);
  useEffect(() => { if (activityKey && current.current === 'focused') { pulse.current = .65; redraw.current(); } }, [activityKey]);
  useEffect(() => {
    const el = svg.current;
    if (!el) return;
    const orbit = el.querySelector<SVGGElement>('.source-orbit')!, core = el.querySelector<SVGPathElement>('.source-core')!;
    const aperture = el.querySelector<SVGCircleElement>('.source-aperture')!, wave = el.querySelector<SVGCircleElement>('.source-wave')!;
    const particles = [...el.querySelectorAll<SVGGElement>('.source-particle')];
    let frame = 0, last = 0, visible = true, disposed = false;
    function paint(now: number) {
      if (!el || disposed) return;
      const dt = Math.min((now - (last || now)) / 1000, .04); last = now;
      const mode = current.current, t = targets[mode], d = dynamics.current;
      const blend = reduced ? 1 : 1 - Math.exp(-dt * 9);
      for (const key of ['speed', 'scale', 'core', 'glow', 'opacity'] as const) d[key] += (t[key] - d[key]) * blend;
      pulse.current = reduced ? 0 : Math.max(0, pulse.current - dt * 1.25);
      if (reduced) d.angle = 0;
      else if (mode === 'complete' || mode === 'unavailable') d.angle += (settle.current - d.angle) * (1 - Math.exp(-dt * 7));
      else d.angle += d.speed * dt;
      const breath = reduced ? 0 : Math.sin(now / 750) * (mode === 'researching' ? .035 : .012);
      const kick = Math.sin((1 - pulse.current) * Math.PI) * pulse.current;
      orbit.style.transform = `rotate(${d.angle}deg) scale(${d.scale + breath + kick * .07})`;
      orbit.style.opacity = String(d.opacity);
      core.style.transform = `rotate(${-d.angle * .65}deg) scale(${d.core + kick * .25})`;
      core.style.opacity = String(d.opacity);
      aperture.style.transform = `scale(${1 + breath * 2 + kick * .16})`;
      el.style.setProperty('--source-glow', String(d.glow));
      wave.style.transform = `scale(${.85 + (1 - pulse.current) * .85})`;
      wave.style.opacity = String(mode === 'complete' ? pulse.current * .6 : 0);
      const pull = drag.current;
      if (reduced) { pull.x = pull.held ? pull.tx : 0; pull.y = pull.held ? pull.ty : 0; pull.vx = pull.vy = 0; }
      else {
        const spring = pull.held ? 190 : 110, damping = pull.held ? 24 : 12;
        pull.vx += ((pull.tx - pull.x) * spring - pull.vx * damping) * dt;
        pull.vy += ((pull.ty - pull.y) * spring - pull.vy * damping) * dt;
        pull.x += pull.vx * dt; pull.y += pull.vy * dt;
      }
      const direction = Math.atan2(pull.y, pull.x) * 180 / Math.PI;
      const stretch = reduced ? 0 : Math.min(.24, Math.hypot(pull.x, pull.y) / (small ? 28 : 70));
      el.style.transform = `translate(${pull.x}px,${pull.y}px) rotate(${direction}deg) scale(${1 + stretch},${1 - stretch * .65}) rotate(${-direction}deg)`;
      particles.forEach((particle, i) => {
        const active = mode === 'researching', completion = mode === 'complete' ? pulse.current : 0;
        const phase = now / (active ? 1400 : 3200) + i * Math.PI * 2 / 9;
        const twinkle = .4 + .6 * Math.pow((Math.sin(now / 230 + i * 2.4) + 1) / 2, 2);
        const radius = active ? 48 + Math.sin(now / 600 + i) * 9 : 52 + completion * 18;
        const intensity = active ? .85 : mode === 'focused' ? .3 : completion * .9;
        particle.style.transform = `translate(${60 + Math.cos(phase) * radius}px,${60 + Math.sin(phase) * radius}px) rotate(${reduced ? 0 : now / 18 + i * 30}deg) scale(${reduced ? .7 : .6 + twinkle * .5})`;
        particle.style.opacity = String(reduced ? (active ? .35 : 0) : intensity * twinkle);
      });
    }
    function tick(now: number) { paint(now); if (!reduced && visible && !document.hidden) frame = requestAnimationFrame(tick); }
    function resume() { cancelAnimationFrame(frame); last = 0; if (!document.hidden && visible) { paint(performance.now()); if (!reduced) frame = requestAnimationFrame(tick); } }
    redraw.current = () => { if (reduced) paint(performance.now()); };
    const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; resume(); });
    observer.observe(el);
    const release = () => { drag.current.held = false; drag.current.tx = drag.current.ty = 0; button.current?.removeAttribute('data-dragging'); redraw.current(); };
    document.addEventListener('visibilitychange', resume); window.addEventListener('blur', release); resume();
    return () => { disposed = true; cancelAnimationFrame(frame); observer.disconnect(); redraw.current = () => {}; document.removeEventListener('visibilitychange', resume); window.removeEventListener('blur', release); };
  }, [reduced, small, dynamics]);
  function release() { drag.current.held = false; drag.current.tx = drag.current.ty = 0; button.current?.removeAttribute('data-dragging'); redraw.current(); }
  return <motion.span layout layoutId="source-circle" className={`intelligence-symbol source-circle ${small ? 'intelligence-small' : ''}`} data-state={state}
    transition={{ layout: reduced ? { duration: 0 } : { type: 'spring', stiffness: 180, damping: 27 } }}>
    <button ref={button} type="button" className="source-interaction" aria-label="Animate research symbol" aria-description="Drag and release to stretch the symbol. Arrow keys move it; Enter pulses. Animation shows activity, not verification."
      onPointerDown={event => { if (event.button !== 0) return; const p = drag.current; p.held = true; p.moved = false; p.sx = event.clientX; p.sy = event.clientY; event.currentTarget.dataset.dragging = 'true'; event.currentTarget.setPointerCapture(event.pointerId); pulse.current = .8; }}
      onPointerMove={event => { const p = drag.current; if (p.held) { const x = event.clientX - p.sx, y = event.clientY - p.sy; p.moved ||= Math.hypot(x, y) > 4; const limit = small ? 7 : 20; p.tx = Math.tanh(x / (small ? 35 : 65)) * limit; p.ty = Math.tanh(y / (small ? 35 : 65)) * limit; } else if (event.pointerType === 'mouse') { const box = event.currentTarget.getBoundingClientRect(); p.tx = (event.clientX - box.left - box.width / 2) * .045; p.ty = (event.clientY - box.top - box.height / 2) * .045; } redraw.current(); }}
      onPointerUp={event => { release(); if (event.currentTarget.hasPointerCapture(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId); }} onPointerCancel={release} onLostPointerCapture={release}
      onPointerLeave={() => { if (!drag.current.held) release(); }} onBlur={release}
      onClick={() => { if (!drag.current.moved) { pulse.current = 1; redraw.current(); } drag.current.moved = false; }}
      onKeyDown={event => { const directions: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }; if (directions[event.key]) { event.preventDefault(); const [x, y] = directions[event.key]; drag.current.held = true; drag.current.tx = x * (small ? 6 : 16); drag.current.ty = y * (small ? 6 : 16); redraw.current(); } }} onKeyUp={event => { if (event.key.startsWith('Arrow')) release(); }}>
      <svg ref={svg} viewBox="0 0 120 120" aria-hidden="true" focusable="false">
        <g className="source-particles">{Array.from({ length: 9 }, (_, i) => <g key={i} className="source-particle">{i % 3 === 0 ? <path d="M0-3Q.6-.6 3 0Q.6.6 0 3Q-.6.6-3 0Q-.6-.6 0-3Z"/> : <circle r="1.5"/>}</g>)}</g>
        <circle className="source-disc" cx="60" cy="60" r="39"/><circle className="source-wave" cx="60" cy="60" r="34"/>
        <g className="source-orbit"><path className="source-arc source-arc-a" d="M60 15A45 45 0 0 1 104.3 67.8"/><path className="source-arc source-arc-b" d="M99 82.5A45 45 0 0 1 31.1 94.5"/><path className="source-arc source-arc-c" d="M21 82.5A45 45 0 0 1 44.6 17.7"/></g>
        <circle className="source-aperture" cx="60" cy="60" r="22"/>
        <path className="source-core" d="M60 46C69 46 74 51 74 60C74 69 69 74 60 74C51 74 46 69 46 60C46 51 51 46 60 46Z"/><circle className="source-centre" cx="60" cy="60" r="5"/>
      </svg>
    </button>
  </motion.span>;
}
