import { Star } from "lucide-react";
import { daysFromToday } from "@/lib/format";
import type { InterviewParentType } from "@/lib/types";
import { cn } from "@/lib/utils";

export const WRAP = "[overflow-wrap:anywhere]";

/** Nested collection endpoint for a job's or research opportunity's interview rounds. */
export function interviewCollectionPath(entityType: InterviewParentType, entityId: string): string {
  return `/${entityType === "job" ? "jobs" : "research"}/${entityId}/interviews`;
}

/** "in 3 days", "today", "2 days ago", by calendar day in the browser's time zone. */
export function relativeDate(iso: string, now = new Date()): string {
  const days = daysFromToday(iso, now);
  if (days === 0) return "today";
  if (days === 1) return "tomorrow";
  if (days === -1) return "yesterday";
  return days > 0 ? `in ${days} days` : `${-days} days ago`;
}

export function Stars({ rating }: { rating: number }) {
  return (
    <span className="inline-flex items-center gap-0.5" role="img" aria-label={`Rated ${rating} out of 5`}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} className={cn("size-3.5", n <= rating ? "fill-tone-amber text-tone-amber" : "text-muted-foreground/60")} aria-hidden="true" />
      ))}
    </span>
  );
}
