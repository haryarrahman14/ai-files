import { Link, type LinkProps } from "@tanstack/react-router";
import {
  ChevronDown,
  Files,
  FolderOpen,
  ListOrdered,
  type LucideIcon,
  MessagesSquare,
} from "lucide-react";
import { useState } from "react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import type { AppPage } from "./nav";
import { NavCount } from "./nav-count";
import { Orb } from "./orb";
import { SidebarWaves } from "./sidebar-waves";

const item =
  "relative flex w-full items-center gap-[11px] rounded-xl px-3 py-[9px] font-medium hover:bg-shell-hover";
const label = "whitespace-nowrap transition-opacity group-data-collapsed/side:opacity-0";
// collapsed, the count floats over the icon
const collapsedCount =
  "group-data-collapsed/side:absolute group-data-collapsed/side:top-0.5 group-data-collapsed/side:left-[26px] group-data-collapsed/side:min-w-4 group-data-collapsed/side:bg-brand group-data-collapsed/side:px-1 group-data-collapsed/side:text-[10px] group-data-collapsed/side:leading-4 group-data-collapsed/side:text-primary-foreground";

// The dark sidebar: brand, Chat, and Sources as a group that opens and closes, holding Files and Queue.
// Collapsed, it is a strip of icons with their names in tooltips.
export function AppSidebar({
  page,
  collapsed,
  queued,
}: {
  page: AppPage;
  collapsed: boolean;
  queued: number;
}) {
  const [sourcesOpen, setSourcesOpen] = useState(true);
  return (
    <aside
      data-collapsed={collapsed || undefined}
      className="group/side relative flex w-[232px] flex-none flex-col gap-0.5 overflow-hidden px-3 pt-3.5 pb-4 text-shell-mute transition-[width] duration-350 ease-(--ease-out) data-collapsed:w-[66px] max-md:hidden"
    >
      <SidebarWaves />
      <div className="relative flex items-center gap-3 px-[5px] pt-0.5 pb-[22px] text-shell-text">
        <Orb />
        <span className={label}>
          <b className="block leading-[1.25] font-[650]">AI Files</b>
          <span className="text-[13px]">Customer service</span>
        </span>
      </div>
      <NavItem to="/" icon={MessagesSquare} active={page === "chat"} collapsed={collapsed}>
        Chat
      </NavItem>
      {/* a group heading opens and closes the pages under it; it is not a page itself */}
      <Collapsible open={sourcesOpen || collapsed} onOpenChange={setSourcesOpen}>
        <CollapsibleTrigger
          className={cn(
            item,
            "group-data-collapsed/side:hidden",
            page !== "chat" && "text-shell-text",
          )}
        >
          <FolderOpen className="icon" />
          <span className={label}>Sources</span>
          {!sourcesOpen && <NavCount n={queued} />}
          <ChevronDown
            className={cn(
              "size-4 transition-transform",
              !sourcesOpen && "-rotate-90",
              !sourcesOpen && queued > 0 ? "ml-2" : "ml-auto",
            )}
          />
        </CollapsibleTrigger>
        {/* the pages of a group sit on a thin guide line; collapsed, they are plain icons */}
        <CollapsibleContent className="my-0.5 ml-[21px] border-l border-white/12 pl-2 group-data-collapsed/side:m-0 group-data-collapsed/side:border-0 group-data-collapsed/side:p-0">
          <NavItem to="/sources" icon={Files} active={page === "files"} collapsed={collapsed} sub>
            Files
          </NavItem>
          <NavItem
            to="/sources/queue"
            icon={ListOrdered}
            active={page === "queue"}
            collapsed={collapsed}
            sub
            count={queued}
          >
            Queue
          </NavItem>
        </CollapsibleContent>
      </Collapsible>
    </aside>
  );
}

function NavItem({
  to,
  icon: Icon,
  active,
  collapsed,
  sub,
  count = 0,
  children,
}: {
  to: LinkProps["to"];
  icon: LucideIcon;
  active: boolean;
  collapsed: boolean;
  sub?: boolean;
  count?: number;
  children: string;
}) {
  return (
    <Tooltip>
      <TooltipTrigger
        render={
          <Link
            to={to}
            data-active={active || undefined}
            className={cn(
              item,
              "data-active:bg-shell-on data-active:text-shell-text data-active:shadow-nav-on",
              sub &&
                "px-2.5 py-[7px] text-[13.5px] group-data-collapsed/side:px-3 group-data-collapsed/side:py-[9px]",
            )}
          />
        }
      >
        <Icon className={cn("icon", sub && "size-4")} />
        <span className={label}>{children}</span>
        <NavCount n={count} className={collapsedCount} />
      </TooltipTrigger>
      {collapsed && <TooltipContent side="right">{children}</TooltipContent>}
    </Tooltip>
  );
}
