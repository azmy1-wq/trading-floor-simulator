import { useEffect, useRef, useState } from "react";
import type { BellScene } from "./scene";

const isCalm = () => window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** Shown until the 3D bell is ready, and instead of it where the browser cannot draw it. */
function FlatBell({ isRinging }: { isRinging: boolean }) {
  return (
    <svg className={isRinging ? "bell-flat bell-swing" : "bell-flat"} viewBox="0 0 200 200" aria-hidden="true">
      <defs>
        <linearGradient id="brass" x1="0" x2="1">
          <stop offset="0" stopColor="#8a5200" /><stop offset="0.3" stopColor="#ffd078" />
          <stop offset="0.55" stopColor="#f7a600" /><stop offset="1" stopColor="#7a4700" />
        </linearGradient>
      </defs>
      <path d="M30 28h140" stroke="#4a505a" strokeWidth="9" strokeLinecap="round" />
      <circle cx="100" cy="150" r="11" fill="#4a505a" />
      <path d="M100 32c-24 0-32 18-33 44-1 34-12 50-28 62-5 4-3 10 4 10h114c7 0 9-6 4-10-16-12-27-28-28-62-1-26-9-44-33-44Z" fill="url(#brass)" />
      <path d="M66 84h68M52 126h96" stroke="#7a4700" strokeWidth="2.5" />
    </svg>
  );
}

/** The bell itself: one large button. */
export function Bell({ isRinging, onRing, label = "Ring the opening bell" }: { isRinging: boolean; onRing: () => void; label?: string }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const scene = useRef<BellScene | null>(null);
  const [isReady, setIsReady] = useState(false);

  useEffect(() => {
    let isGone = false;
    import("./scene")
      .then(({ createBell }) => {
        if (isGone || !canvas.current) return;
        scene.current = createBell(canvas.current, isCalm());
        setIsReady(true);
      })
      // Without WebGL, the flat drawing stays.
      .catch(() => undefined);
    return () => {
      isGone = true;
      scene.current?.dispose();
      scene.current = null;
    };
  }, []);

  useEffect(() => {
    if (isRinging) scene.current?.ring();
  }, [isRinging]);

  useEffect(() => {
    const move = ({ clientX, clientY }: PointerEvent) =>
      scene.current?.look((clientX / window.innerWidth) * 2 - 1, (clientY / window.innerHeight) * 2 - 1);
    window.addEventListener("pointermove", move);
    return () => window.removeEventListener("pointermove", move);
  }, []);

  return (
    <button type="button" className={isRinging ? "bell bell-ringing" : "bell"} aria-label={label} disabled={isRinging} onClick={onRing}>
      <span className="bell-rings" aria-hidden="true"><i /><i /><i /></span>
      {!isReady && <FlatBell isRinging={isRinging} />}
      <canvas ref={canvas} aria-hidden="true" className={isReady ? "is-ready" : undefined} />
    </button>
  );
}
