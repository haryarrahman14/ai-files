import { type ReactNode, useEffect, useRef, useSyncExternalStore } from "react";

type DialogProps = {
  onClose: () => void;
  className?: string;
  label: string;
  children: ReactNode;
};

// A native modal: the browser traps focus, closes on Escape and gives focus back to whatever opened it.
// It is open while mounted; a click on the backdrop closes it too.
export function Dialog({ onClose, className = "", label, children }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const close = useRef(onClose);
  close.current = onClose;
  const mounted = useRef(false);
  useEffect(() => {
    const dialog = ref.current!;
    mounted.current = true;
    dialog.showModal();
    return () => {
      mounted.current = false;
      dialog.close(); // returns focus; the close event it queues is ignored below
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={label}
      className={`sheet ${className}`}
      // Only a close by the person counts: not an unmount, nor a dev-mode remount that has opened it again.
      onClose={(e) => mounted.current && !e.currentTarget.open && close.current()}
      onClick={(e) => e.target === e.currentTarget && e.currentTarget.close()}
    >
      {children}
    </dialog>
  );
}

// One confirmation for every destructive or costly action: `if (await confirmAction({...})) ...`
type Ask = { title: string; body: string; confirm: string; resolve: (yes: boolean) => void };
let ask: Ask | null = null;
const listeners = new Set<() => void>();
const set = (next: Ask | null) => {
  ask = next;
  listeners.forEach((l) => l());
};
const subscribe = (l: () => void) => (listeners.add(l), () => listeners.delete(l));

export const confirmAction = (opts: Omit<Ask, "resolve">) =>
  new Promise<boolean>((resolve) => {
    ask?.resolve(false);
    set({ ...opts, resolve });
  });

export function ConfirmHost() {
  const current = useSyncExternalStore(
    subscribe,
    () => ask,
    () => null,
  );
  if (!current) return null;
  const answer = (yes: boolean) => {
    current.resolve(yes);
    set(null);
  };
  return (
    <Dialog key={current.title} label={current.title} onClose={() => answer(false)}>
      <form
        method="dialog"
        className="ask"
        onSubmit={(e) => {
          e.preventDefault();
          answer(true);
        }}
      >
        <h2>{current.title}</h2>
        <p className="mute">{current.body}</p>
        <div className="acts">
          {/* focus starts on the safe choice */}
          <button type="button" className="btn soft" autoFocus onClick={() => answer(false)}>
            Cancel
          </button>
          <button className="btn danger">{current.confirm}</button>
        </div>
      </form>
    </Dialog>
  );
}
