import { useRouterState } from "@tanstack/react-router";
import { type ReactNode, useCallback, useState } from "react";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { Toaster } from "@/components/ui/sonner";
import { CommandPalette } from "@/features/search/components/command-palette";
import { useCommandShortcut } from "@/features/search/hooks/use-command-shortcut";
import { useSources } from "@/features/sources/api/queries";
import { queueOf } from "@/features/sources/lib/view";
import { AppSidebar } from "./app-sidebar";
import { pageOf } from "./nav";
import { Topbar } from "./topbar";

// The frame around every page: the dark shell with its faint grid (.app-grid in globals.css), the sidebar, the
// topbar, and the white content area. The ⌘K palette, the confirmation dialog and the toasts live here once.
export function AppShell({ children }: { children: ReactNode }) {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [searching, setSearching] = useState(false);
  const page = useRouterState({ select: (s) => pageOf(s.location.pathname) });
  const queued = queueOf(useSources().data ?? []).length;
  useCommandShortcut(useCallback(() => setSearching(true), []));

  return (
    <div className="app-grid relative z-0 flex h-dvh">
      <AppSidebar page={page} collapsed={!sidebarOpen} queued={queued} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          page={page}
          sidebarOpen={sidebarOpen}
          queued={queued}
          onToggleSidebar={() => setSidebarOpen(!sidebarOpen)}
          onSearch={() => setSearching(true)}
        />
        <main className="flex min-h-0 flex-1 overflow-hidden rounded-tl-main bg-background shadow-sheet max-md:rounded-t-main">
          {children}
        </main>
      </div>
      {searching && <CommandPalette onClose={() => setSearching(false)} />}
      <ConfirmDialog />
      <Toaster />
    </div>
  );
}
