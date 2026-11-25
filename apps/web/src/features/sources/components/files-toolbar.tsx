import { LayoutGrid, List, Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import type { Layout } from "../hooks/use-layout-preference";
import type { Sort, Status } from "../lib/view";

const FILTERS: { value: Status; label: string }[] = [
  { value: "all", label: "All" },
  { value: "indexed", label: "Indexed" },
  { value: "indexing", label: "Processing" },
  { value: "failed", label: "Failed" },
];
const SORTS: { value: Sort; label: string }[] = [
  { value: "new", label: "Newest" },
  { value: "name", label: "Name" },
  { value: "size", label: "Size" },
  { value: "kind", label: "Type" },
];

type Props = {
  query: string;
  status: Status;
  sort: Sort;
  layout: Layout;
  onQuery: (query: string) => void;
  onStatus: (status: Status) => void;
  onSort: (sort: Sort) => void;
  onLayout: (layout: Layout) => void;
};

// Search, status filter, sort, and list or grid.
export function FilesToolbar({ query, status, sort, layout, ...on }: Props) {
  return (
    <div className="mt-5 flex flex-wrap items-center gap-2">
      <label className="flex min-w-0 flex-[1_1_200px] items-center gap-[9px] rounded-full border bg-card px-3.5 py-[7px] text-muted-foreground shadow-[0_1px_2px_rgba(14,18,48,0.06)] transition-colors focus-within:border-ring">
        <Search className="icon" />
        <Input
          variant="bare"
          type="search"
          className="text-sm"
          placeholder="Search documents"
          aria-label="Search documents"
          value={query}
          onChange={(e) => on.onQuery(e.target.value)}
        />
      </label>
      <ToggleGroup
        aria-label="Status"
        className="max-md:overflow-x-auto max-md:[scrollbar-width:none]"
        value={[status]}
        onValueChange={([next]) => next && on.onStatus(next as Status)}
      >
        {FILTERS.map((f) => (
          <ToggleGroupItem key={f.value} value={f.value}>
            {f.label}
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
      <Select items={SORTS} value={sort} onValueChange={(next) => next && on.onSort(next)}>
        <SelectTrigger aria-label="Sort">
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {SORTS.map((s) => (
            <SelectItem key={s.value} value={s.value}>
              {s.label}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      <ToggleGroup
        aria-label="Layout"
        value={[layout]}
        onValueChange={([next]) => next && on.onLayout(next as Layout)}
      >
        <ToggleGroupItem value="list" aria-label="List">
          <List className="size-4" />
        </ToggleGroupItem>
        <ToggleGroupItem value="grid" aria-label="Grid">
          <LayoutGrid className="size-4" />
        </ToggleGroupItem>
      </ToggleGroup>
    </div>
  );
}
