import { useEffect, useRef, useSyncExternalStore } from "react";

// A quiet note after an action: `toast("Document deleted")`, or `toast("Couldn't delete", "bad")`.
type Toast = { id: number; text: string; tone: "ok" | "bad" };
let toasts: Toast[] = [];
let nextId = 0;
const listeners = new Set<() => void>();
const set = (next: Toast[]) => {
  toasts = next;
  listeners.forEach((l) => l());
};
const subscribe = (l: () => void) => (listeners.add(l), () => listeners.delete(l));
const none: Toast[] = [];

export function toast(text: string, tone: Toast["tone"] = "ok") {
  const id = nextId++;
  set([...toasts.slice(-2), { id, text, tone }]);
  setTimeout(() => set(toasts.filter((t) => t.id !== id)), 3200);
}

export function Toasts() {
  const list = useSyncExternalStore(
    subscribe,
    () => toasts,
    () => none,
  );
  const ref = useRef<HTMLDivElement>(null);
  // A popover sits in the top layer; showing it again puts it above any open dialog.
  useEffect(() => {
    const el = ref.current!;
    if (el.matches(":popover-open")) el.hidePopover();
    if (list.length) el.showPopover();
  }, [list]);
  return (
    <div ref={ref} popover="manual" className="toasts" role="status" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.tone}`}>
          <i />
          {t.text}
        </div>
      ))}
    </div>
  );
}
