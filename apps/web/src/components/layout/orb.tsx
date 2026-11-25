import { cn } from "@/lib/utils";

// The logo: a dark sphere with two bands of light flowing through it (styles: .orb in globals.css).
// Each path is two wave periods wide and slides left by exactly one period, so the loop has no seam.
export function Orb({ className }: { className?: string }) {
  const band = (
    <path d="M0 16Q8 9 16 16T32 16T48 16T64 16V34H0Z" vectorEffect="non-scaling-stroke" />
  );
  return (
    <i className={cn("orb size-8", className)}>
      <svg viewBox="0 0 64 32" preserveAspectRatio="none" aria-hidden="true">
        {band}
      </svg>
      <svg viewBox="0 0 64 32" preserveAspectRatio="none" aria-hidden="true">
        {band}
      </svg>
    </i>
  );
}
