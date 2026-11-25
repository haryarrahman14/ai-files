import { spark } from "../lib/pipeline";

// 24 hourly counts as a soft area under a line, edge to edge along the bottom of its card.
export function Sparkline({ values, label }: { values: number[]; label: string }) {
  const line = spark(values, 100, 32);
  return (
    <svg
      className="mx-[-18px] mt-auto block h-10 w-[calc(100%+36px)] max-md:mx-[-14px] max-md:h-8 max-md:w-[calc(100%+28px)]"
      viewBox="0 -2 100 36"
      preserveAspectRatio="none"
      role="img"
      aria-label={label}
    >
      <title>{label}</title>
      <path className="fill-brand/14" d={`${line}V34H0Z`} />
      <path
        className="fill-none stroke-brand stroke-[1.5] [stroke-linejoin:round]"
        d={line}
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
