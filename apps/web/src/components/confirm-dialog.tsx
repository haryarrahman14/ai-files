import { useSyncExternalStore } from "react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

// One confirmation for every destructive or costly action: `if (await confirmAction({...})) ...`
// <ConfirmDialog /> is mounted once, in the app shell.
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

export function ConfirmDialog() {
  const current = useSyncExternalStore(
    subscribe,
    () => ask,
    () => null,
  );
  const answer = (yes: boolean) => {
    current?.resolve(yes);
    set(null);
  };
  return (
    <AlertDialog open={!!current} onOpenChange={(open) => !open && answer(false)}>
      {current && (
        <AlertDialogContent key={current.title}>
          <AlertDialogTitle>{current.title}</AlertDialogTitle>
          <AlertDialogDescription>{current.body}</AlertDialogDescription>
          {/* focus starts on the safe choice: it comes first */}
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction variant="danger" onClick={() => answer(true)}>
              {current.confirm}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      )}
    </AlertDialog>
  );
}
