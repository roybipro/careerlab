"use client";

import { cn } from "@/lib/utils";

export type FunnelStage = {
  key: string;
  label: string;
  count: number;
  barClass: string;
};

/**
 * Accessible horizontal stage bars showing progression through sequential pipeline stages
 * (Total -> Applied -> Interviewing -> Offers / Accepted) with overall and step conversion rates.
 */
export function ConversionFunnel({ title, stages }: { title: string; stages: FunnelStage[] }) {
  const total = stages[0]?.count ?? 0;

  return (
    <ol aria-label={title} className="space-y-3.5">
      {stages.map((stage, index) => {
        const prev = index > 0 ? stages[index - 1] : null;
        const overallPct =
          index === 0
            ? total > 0
              ? "100%"
              : "0%"
            : total > 0
              ? `${Math.round((stage.count / total) * 100)}%`
              : "0%";
        const stepPct =
          prev === null || prev.count === 0 ? null : `${Math.round((stage.count / prev.count) * 100)}% of ${prev.label.toLowerCase()}`;
        const barWidth = total > 0 ? Math.min(100, Math.max(stage.count > 0 ? 4 : 0, Math.round((stage.count / total) * 100))) : 0;

        return (
          <li key={stage.key} className="space-y-1.5">
            <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
              <span className="font-medium">{stage.label}</span>
              <span className="flex items-baseline gap-2 tabular-nums">
                {stepPct !== null ? <span className="text-xs text-muted-foreground">{stepPct}</span> : null}
                <span className="rounded-md bg-muted px-1.5 py-0.5 text-xs font-medium text-muted-foreground">{overallPct}</span>
                <span className="min-w-5 text-right font-semibold text-foreground" data-testid={`funnel-count-${stage.key}`}>
                  {stage.count}
                </span>
              </span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-muted" aria-hidden="true">
              <div className={cn("h-full rounded-full transition-[width]", stage.barClass)} style={{ width: `${barWidth}%` }} />
            </div>
          </li>
        );
      })}
    </ol>
  );
}
