import { Link, useParams, useRouterState } from "@tanstack/react-router";
import {
  ChevronDown,
  Files,
  FolderOpen,
  ListOrdered,
  MessagesSquare,
  Moon,
  PanelLeft,
  Search,
  Sun,
} from "lucide-react";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { useRooms } from "../chat/rooms";
import { useSources } from "../sources/api";
import { queueOf } from "../sources/view";
import { ConfirmHost } from "./dialog";
import { Palette } from "./search";
import { toggleTheme } from "./theme";
import { Toasts } from "./toast";

// The faint grid with its moving highlight is CSS only: .app::before and .app::after in styles.css.
// Flip the theme in one step. Colour transitions are off while the new colours are applied: with them on, every
// nested element restarted its own fade and the text in the rooms list flickered.
function switchTheme() {
  const root = document.documentElement;
  root.classList.add("switching");
  toggleTheme();
  void root.offsetHeight; // apply the new colours now, while transitions are still off
  root.classList.remove("switching");
}

export function Shell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(true);
  const [sourcesOpen, setSourcesOpen] = useState(true);
  const page = useRouterState({
    select: ({ location: { pathname: p } }) =>
      p.startsWith("/sources/queue") ? "queue" : p.startsWith("/sources") ? "sources" : "chat",
  });
  const { roomId } = useParams({ strict: false });
  const title = useRooms().data?.find((r) => r.id === roomId)?.title;
  const waiting = queueOf(useSources().data ?? []).length;
  const [searching, setSearching] = useState(false);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        setSearching(true);
      }
    };
    addEventListener("keydown", onKey);
    return () => removeEventListener("keydown", onKey);
  }, []);
  const badge = waiting > 0 && (
    <span className="badge" aria-label={`${waiting} in the queue`}>
      {waiting}
    </span>
  );

  return (
    <div className="app" data-page={page} data-side={open ? "open" : "closed"}>
      <aside className="side">
        <Wave />
        <div className="brand">
          <Orb />
          <span className="lbl">
            <b>AI Files</b>
            <span className="sm">Customer service</span>
          </span>
        </div>
        <Link to="/" className="nav" data-go="chat">
          <MessagesSquare className="i" />
          <span className="lbl">Chat</span>
        </Link>
        {/* Sources is a group, like a folder in the sidebar: its files, and the queue they wait in first */}
        <button
          className="nav group"
          aria-expanded={sourcesOpen}
          aria-controls="sources-pages"
          onClick={() => setSourcesOpen(!sourcesOpen)}
        >
          <FolderOpen className="i" />
          <span className="lbl">Sources</span>
          {!sourcesOpen && badge}
          <ChevronDown className="i chev" />
        </button>
        <div className="sub" id="sources-pages" data-open={sourcesOpen}>
          <Link to="/sources" className="nav" data-go="sources">
            <Files className="i" />
            <span className="lbl">Files</span>
          </Link>
          <Link to="/sources/queue" className="nav" data-go="queue">
            <ListOrdered className="i" />
            <span className="lbl">Queue</span>
            {badge}
          </Link>
        </div>
        <div className="status">
          <i className="dot" />
          <span className="lbl">Model online</span>
        </div>
      </aside>

      <div className="col">
        <div className="topbar">
          <span className="tbrand">
            <Orb />
            AI Files
          </span>
          <button
            className="ib"
            id="collapse"
            aria-label="Toggle sidebar"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            <PanelLeft className="i" />
          </button>
          <span className="crumb">
            {page === "chat" ? (
              <>
                Chat / <b>{title}</b>
              </>
            ) : page === "queue" ? (
              <>
                Sources / <b>Queue</b>
              </>
            ) : (
              <>
                Sources / <b>Files</b>
              </>
            )}
          </span>
          <button className="search" onClick={() => setSearching(true)}>
            <Search className="i" />
            Search rooms or documents<kbd>⌘K</kbd>
          </button>
          <button className="ib tsearch" aria-label="Search" onClick={() => setSearching(true)}>
            <Search className="i" />
          </button>
          <button className="ib" aria-label="Toggle light or dark mode" onClick={switchTheme}>
            <Moon className="i i-moon" />
            <Sun className="i i-sun" />
          </button>
          <Link to="/" className="tnav" data-go="chat" aria-label="Chat">
            <MessagesSquare className="i" />
          </Link>
          <Link to="/sources" className="tnav" data-go="sources" aria-label="Sources">
            <FolderOpen className="i" />
          </Link>
          <Link to="/sources/queue" className="tnav" data-go="queue" aria-label="Queue">
            <ListOrdered className="i" />
            {badge}
          </Link>
        </div>
        <main>{children}</main>
      </div>
      {searching && <Palette onClose={() => setSearching(false)} />}
      <ConfirmHost />
      <Toasts />
    </div>
  );
}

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

// The logo: a dark sphere with two bands of light flowing through it. Each path is two wave periods wide and
// slides left by exactly one period, so the loop has no seam.
function Orb() {
  const band = (
    <path d="M0 16Q8 9 16 16T32 16T48 16T64 16V34H0Z" vectorEffect="non-scaling-stroke" />
  );
  return (
    <i className="orb">
      <svg viewBox="0 0 64 32" preserveAspectRatio="none" aria-hidden="true">
        {band}
      </svg>
      <svg viewBox="0 0 64 32" preserveAspectRatio="none" aria-hidden="true">
        {band}
      </svg>
    </i>
  );
}

function Wave() {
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
      <svg className="waves" ref={ref} aria-hidden="true" />
    </>
  );
}
