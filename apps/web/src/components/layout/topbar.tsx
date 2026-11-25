import { Link, type LinkProps, useParams } from "@tanstack/react-router";
import {
  FolderOpen,
  ListOrdered,
  type LucideIcon,
  MessagesSquare,
  PanelLeft,
  Search,
} from "lucide-react";
import { useRooms } from "@/features/chat/api/queries";
import { cn } from "@/lib/utils";
import type { AppPage } from "./nav";
import { NavCount } from "./nav-count";
import { Orb } from "./orb";
import { ThemeToggle } from "./theme-toggle";

const iconButton =
  "relative grid size-9 flex-none place-items-center rounded-[10px] hover:bg-shell-hover hover:text-shell-text";

// Above the content, on the dark shell: where you are, search, and the theme.
// On a phone it also carries the brand and the page icons, since the sidebar is gone.
export function Topbar({
  page,
  sidebarOpen,
  queued,
  onToggleSidebar,
  onSearch,
}: {
  page: AppPage;
  sidebarOpen: boolean;
  queued: number;
  onToggleSidebar: () => void;
  onSearch: () => void;
}) {
  const { roomId } = useParams({ strict: false });
  const title = useRooms().data?.find((r) => r.id === roomId)?.title;
  const crumb = {
    chat: ["Chat", title],
    files: ["Sources", "Files"],
    queue: ["Sources", "Queue"],
  }[page];

  return (
    <div className="relative flex h-14 flex-none items-center gap-2 overflow-hidden pr-3.5 text-shell-mute max-md:pr-2.5 max-md:pl-4">
      <span className="mr-auto hidden items-center gap-2.5 font-[650] text-shell-text max-md:flex">
        <Orb className="size-[26px]" />
        AI Files
      </span>
      <button
        className={cn(iconButton, "max-md:hidden")}
        aria-label="Toggle sidebar"
        aria-expanded={sidebarOpen}
        onClick={onToggleSidebar}
      >
        <PanelLeft className="icon" />
      </button>
      <span className="mr-auto text-[13px] max-md:hidden">
        {crumb[0]} / <b className="font-[550] text-shell-text">{crumb[1]}</b>
      </span>
      <button
        className="flex w-[250px] items-center gap-[9px] px-1 py-[7px] text-left text-[13px] hover:text-shell-text active:transform-none max-md:hidden"
        onClick={onSearch}
      >
        <Search className="icon" />
        Search rooms or documents
        <kbd className="ml-auto rounded-md bg-shell-hover px-1.5 py-1 text-[11px] leading-none">
          ⌘K
        </kbd>
      </button>
      <button className={cn(iconButton, "md:hidden")} aria-label="Search" onClick={onSearch}>
        <Search className="icon" />
      </button>
      <ThemeToggle className={iconButton} />
      <PhoneNav to="/" icon={MessagesSquare} label="Chat" active={page === "chat"} />
      <PhoneNav to="/sources" icon={FolderOpen} label="Sources" active={page === "files"} />
      <PhoneNav to="/sources/queue" icon={ListOrdered} label="Queue" active={page === "queue"}>
        <NavCount
          n={queued}
          className="absolute top-0.5 right-0 min-w-4 bg-brand px-1 text-[10px] leading-4 text-primary-foreground"
        />
      </PhoneNav>
    </div>
  );
}

function PhoneNav({
  to,
  icon: Icon,
  label,
  active,
  children,
}: {
  to: LinkProps["to"];
  icon: LucideIcon;
  label: string;
  active: boolean;
  children?: React.ReactNode;
}) {
  return (
    <Link
      to={to}
      aria-label={label}
      data-active={active || undefined}
      className="relative hidden size-10 place-items-center rounded-xl data-active:bg-shell-on data-active:text-shell-text max-md:grid"
    >
      <Icon className="icon" />
      {children}
    </Link>
  );
}
