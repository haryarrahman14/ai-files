import { useEffect, useRef } from "react";

// Three see-through bands of light, bright top edge fading down, flowing slowly.
// Height, wavelength and direction of each band are random on every load. Ported from the mock as-is.
function waves(svg: SVGSVGElement) {
  const W = 400,
    H = 200,
    r = Math.random;
  const layers = [0, 1, 2].map((i) => ({
    y: 60 + i * 34 + 10 * r(),
    a: 10 + 9.5 * r(),
    f: 0.0052 + 0.0045 * r(),
    p: r() * 6.28,
    s: (0.5 + r()) * (i % 2 ? -1 : 1),
  }));
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "none");
  svg.innerHTML = layers
    .map(
      (_, i) =>
        `<g opacity="${1 - i * 0.28}"><path fill="url(#wf)"/><path class="edge" fill="none" stroke="url(#wg)" vector-effect="non-scaling-stroke"/></g>`,
    )
    .join("");
  return (t: number) =>
    layers.forEach((l, i) => {
      let d = "";
      for (let x = -10; x <= W + 10; x += 10) {
        const y =
          l.y +
          l.a * Math.sin(x * l.f + l.p + t * l.s) +
          l.a * 0.3 * Math.sin(x * l.f * 2.2 + l.p * 1.6 - t * l.s * 0.7);
        d += (d ? "L" : "M") + x + " " + y.toFixed(1);
      }
      const [fill, edge] = svg.children[i].children;
      edge.setAttribute("d", d);
      fill.setAttribute("d", d + `V${H + 20}H-10Z`);
    });
}

// Drawn at the foot of the sidebar; still when the person prefers reduced motion.
export function SidebarWaves() {
  const ref = useRef<SVGSVGElement>(null);
  useEffect(() => {
    const draw = waves(ref.current!);
    const still = matchMedia("(prefers-reduced-motion:reduce)").matches;
    let frame = 0;
    const tick = (ms: number) => {
      draw(ms / 6000);
      if (!still) frame = requestAnimationFrame(tick);
    };
    tick(0);
    return () => cancelAnimationFrame(frame);
  }, []);
  return (
    <>
      <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
        <defs>
          <linearGradient id="wg" gradientUnits="userSpaceOnUse" x1="0" x2="400">
            <stop offset="0" style={{ stopColor: "#8b93ff", stopOpacity: 0 }} />
            <stop offset=".3" style={{ stopColor: "#8b93ff" }} />
            <stop offset=".72" style={{ stopColor: "#e3e8ff" }} />
            <stop offset="1" style={{ stopColor: "#e3e8ff", stopOpacity: 0 }} />
          </linearGradient>
          <linearGradient id="wf" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" style={{ stopColor: "#6f86ff", stopOpacity: 0.3 }} />
            <stop offset=".55" style={{ stopColor: "#6f86ff", stopOpacity: 0 }} />
          </linearGradient>
        </defs>
      </svg>
      <svg
        className="waves pointer-events-none absolute bottom-0 left-0 h-[230px] w-full opacity-75"
        ref={ref}
        aria-hidden="true"
      />
    </>
  );
}
