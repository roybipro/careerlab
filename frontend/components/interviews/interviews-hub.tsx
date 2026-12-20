"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  Briefcase,
  CalendarClock,
  ChevronDown,
  Clock,
  ExternalLink,
  FlaskConical,
  History,
  MapPin,
  MessagesSquare,
  Pencil,
  SearchX,
  Users,
} from "lucide-react";
import Link from "next/link";
import { useId, useRef, useState } from "react";
import { toast } from "sonner";
import { DataState, EmptyState } from "@/components/data-state";
import { InterviewFormDialog } from "@/components/entity/interview-form";
import { Stars, WRAP, interviewCollectionPath, relativeDate } from "@/components/entity/interview-parts";
import { ListToolbar, filterValues as readFilterValues, segmentClass, useListParams, usePageClamp, type ToolbarFilter } from "@/components/list-toolbar";
import { PageHeader } from "@/components/page-header";
import { Pagination } from "@/components/pagination";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { INTERVIEW_MIN_RATINGS, INTERVIEW_OUTCOMES, INTERVIEW_PARENT_TYPES, INTERVIEW_TYPES, optionLabel, type Option } from "@/lib/enums";
import { formatDateTime, safeHttpUrl } from "@/lib/format";
import { keys } from "@/lib/keys";
import type { Interview, InterviewListItem, InterviewView, Paginated } from "@/lib/types";
import { useNow } from "@/lib/use-now";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 20;

const FILTERS: ToolbarFilter[] = [
  { type: "select", key: "parent_type", label: "Kind", options: INTERVIEW_PARENT_TYPES },
  { type: "select", key: "interview_type", label: "Type", options: INTERVIEW_TYPES },
  { type: "select", key: "outcome", label: "Outcome", options: INTERVIEW_OUTCOMES },
  { type: "select", key: "min_rating", label: "Minimum rating", options: INTERVIEW_MIN_RATINGS },
];

// Values match the API sort allowlist. Each tab's first entry is that view's backend default.
const DEFAULT_SORT_OPTIONS: Option[] = [
  { value: "-scheduled_at", label: "Date, latest" },
  { value: "scheduled_at", label: "Date, soonest" },
  { value: "-rating", label: "Highest rated" },
  { value: "rating", label: "Lowest rated" },
  { value: "-created_at", label: "Newest added" },
  { value: "created_at", label: "Oldest added" },
  { value: "-updated_at", label: "Recently updated" },
  { value: "title", label: "Round A-Z" },
  { value: "-title", label: "Round Z-A" },
];

const UPCOMING_SORT_OPTIONS: Option[] = [
  { value: "scheduled_at", label: "Date, soonest" },
  { value: "-scheduled_at", label: "Date, latest" },
  ...DEFAULT_SORT_OPTIONS.slice(2),
];

const TABS: { value: InterviewView; label: string; sortOptions: Option[] }[] = [
  { value: "all", label: "All", sortOptions: DEFAULT_SORT_OPTIONS },
  { value: "upcoming", label: "Upcoming", sortOptions: UPCOMING_SORT_OPTIONS },
  { value: "past", label: "Past", sortOptions: DEFAULT_SORT_OPTIONS },
  { value: "questions", label: "Question bank", sortOptions: DEFAULT_SORT_OPTIONS },
];

function KindBadge({ kind }: { kind: InterviewListItem["parent_type"] }) {
  if (kind === "research") {
    return (
      <Badge variant="secondary" className="border-transparent bg-tone-violet-soft text-tone-violet-fg">
        <FlaskConical aria-hidden="true" />
        Research
      </Badge>
    );
  }
  return (
    <Badge variant="secondary" className="border-transparent bg-accent text-accent-foreground">
      <Briefcase aria-hidden="true" />
      Job
    </Badge>
  );
}

function disclosureLabel(hasQuestions: boolean, hasNotes: boolean): string {
  if (hasQuestions && hasNotes) return "Questions and notes";
  return hasQuestions ? "Questions asked" : "Notes";
}

function InterviewHubRow({
  item,
  view,
  now,
  onEdit,
}: {
  item: InterviewListItem;
  view: InterviewView;
  now: Date;
  onEdit: () => void;
}) {
  const client = useQueryClient();
  const detailsId = useId();
  const [detailsOpen, setDetailsOpen] = useState(false);
  const link = safeHttpUrl(item.location);
  const parentHref = item.parent_type === "job" ? `/jobs/${item.parent_id}` : `/research/${item.parent_id}`;
  const basePath = interviewCollectionPath(item.parent_type, item.parent_id);
  const entityQueryKey = keys.entityInterviews(item.parent_type, item.parent_id);
  const mutationKey = ["interviews", "thank-you", item.id] as const;
  const counter = useRef(0);
  const rollbackRef = useRef<boolean | undefined>(undefined);
  const [optimistic, setOptimistic] = useState<boolean | null>(null);

  const thankYou = useMutation({
    mutationKey,
    mutationFn: (value: boolean) => api<Interview>(`${basePath}/${item.id}`, { method: "PATCH", body: { thank_you_sent: value } }),
    onMutate: async (value) => {
      const seq = ++counter.current;
      if (rollbackRef.current === undefined) {
        rollbackRef.current = item.thank_you_sent;
      }
      await client.cancelQueries({ queryKey: keys.interviews });
      client.setQueriesData<Paginated<InterviewListItem>>({ queryKey: ["interviews", "list"] }, (old) =>
        old ? { ...old, items: old.items.map((row) => (row.id === item.id ? { ...row, thank_you_sent: value } : row)) } : old,
      );
      return { seq };
    },
    onSuccess: (data) => {
      rollbackRef.current = data.thank_you_sent;
    },
    onError: (e, _value, context) => {
      if (counter.current === context?.seq && context !== undefined) {
        const revertTo = rollbackRef.current ?? item.thank_you_sent;
        client.setQueriesData<Paginated<InterviewListItem>>({ queryKey: ["interviews", "list"] }, (old) =>
          old ? { ...old, items: old.items.map((row) => (row.id === item.id ? { ...row, thank_you_sent: revertTo } : row)) } : old,
        );
        setOptimistic(null);
      }
      toast.error(`Could not save. ${e instanceof ApiError ? e.message : "Something went wrong."}`);
    },
    onSettled: async (_data, _error, _value, context) => {
      if (client.isMutating({ mutationKey }) > 1) return;
      rollbackRef.current = undefined;
      await Promise.all([
        client.invalidateQueries({ queryKey: keys.interviews }),
        client.invalidateQueries({ queryKey: entityQueryKey }),
      ]);
      if (counter.current === context?.seq) setOptimistic(null);
    },
  });

  const checked = optimistic ?? item.thank_you_sent;
  const hasQuestions = Boolean(item.questions);
  const hasNotes = Boolean(item.notes);
  const hasDetails = hasQuestions || hasNotes;
  const inQuestionBank = view === "questions";
  const showDetails = hasDetails && (inQuestionBank || detailsOpen);

  return (
    <li
      data-row
      tabIndex={-1}
      className="scroll-mt-20 scroll-mb-24 space-y-2.5 p-4 transition-colors outline-none focus-visible:bg-muted/50 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
    >
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <KindBadge kind={item.parent_type} />
            <Link data-row-open href={parentHref} className={cn("text-sm font-medium text-link underline-offset-4 hover:underline", WRAP)}>
              {item.parent_title}
            </Link>
          </div>
          <h2 className={cn("text-base font-medium", WRAP)}>{item.title}</h2>
          <p className="text-xs text-muted-foreground">{optionLabel(INTERVIEW_TYPES, item.interview_type)}</p>
        </div>
        <StatusBadge status={item.outcome} />
      </div>

      <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
        {item.scheduled_at ? (
          <div className="flex items-center gap-1.5">
            <dt>
              <CalendarClock className="size-3.5 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">When</span>
            </dt>
            <dd className="tabular-nums">
              {formatDateTime(item.scheduled_at)} <span className="text-xs text-muted-foreground">({relativeDate(item.scheduled_at, now)})</span>
            </dd>
          </div>
        ) : null}
        {item.duration_minutes ? (
          <div className="flex items-center gap-1.5">
            <dt>
              <Clock className="size-3.5 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Length</span>
            </dt>
            <dd>{item.duration_minutes} minutes</dd>
          </div>
        ) : null}
        {item.location ? (
          <div className="flex min-w-0 items-center gap-1.5">
            <dt>
              <MapPin className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Where</span>
            </dt>
            <dd className={cn("min-w-0", WRAP)}>
              {link ? (
                <a href={link} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-link underline-offset-4 hover:underline">
                  Join link
                  <ExternalLink className="size-3" aria-hidden="true" />
                </a>
              ) : (
                item.location
              )}
            </dd>
          </div>
        ) : null}
        {item.interviewers ? (
          <div className="flex min-w-0 items-center gap-1.5">
            <dt>
              <Users className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Interviewers</span>
            </dt>
            <dd className={WRAP}>{item.interviewers}</dd>
          </div>
        ) : null}
        {item.rating ? (
          <div className="flex items-center gap-1.5">
            <dt className="text-xs text-muted-foreground">How it went</dt>
            <dd>
              <Stars rating={item.rating} />
            </dd>
          </div>
        ) : null}
      </dl>

      {showDetails ? (
        <div id={inQuestionBank ? undefined : detailsId} className={cn("space-y-2", !inQuestionBank && "rounded-xl bg-muted/50 p-3")}>
          {item.questions ? (
            <div>
              <h3 className="text-xs font-medium text-muted-foreground">Questions asked</h3>
              {/* Rendered as text, never as markup; line breaks are kept. */}
              <p className={cn("mt-0.5 text-sm whitespace-pre-wrap", WRAP)}>{item.questions}</p>
            </div>
          ) : null}
          {item.notes ? (
            <div>
              <h3 className="text-xs font-medium text-muted-foreground">Notes</h3>
              <p className={cn("mt-0.5 text-sm whitespace-pre-wrap", WRAP)}>{item.notes}</p>
            </div>
          ) : null}
        </div>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <label className="mr-auto flex min-h-10 cursor-pointer items-center gap-2 text-sm md:min-h-0">
          <input
            type="checkbox"
            className="size-4 accent-primary"
            checked={checked}
            onChange={(e) => {
              const next = e.currentTarget.checked;
              setOptimistic(next);
              thankYou.mutate(next);
            }}
            aria-label={`Thank-you note sent for ${item.title}, ${item.parent_title}`}
          />
          Thank-you note sent
        </label>
        {!inQuestionBank && hasDetails ? (
          <Button
            type="button"
            variant="ghost"
            size="sm"
            aria-expanded={detailsOpen}
            aria-controls={detailsOpen ? detailsId : undefined}
            onClick={() => setDetailsOpen((v) => !v)}
          >
            {disclosureLabel(hasQuestions, hasNotes)}
            <ChevronDown data-icon="inline-end" className={cn("transition-transform", detailsOpen && "rotate-180")} aria-hidden="true" />
          </Button>
        ) : null}
        <Button variant="outline" size="sm" onClick={onEdit} aria-label={`Edit ${item.title}, ${item.parent_title}`}>
          <Pencil data-icon="inline-start" />
          Edit
        </Button>
      </div>
    </li>
  );
}

function HubEmptyState({ view, filtersActive, onClear }: { view: InterviewView; filtersActive: boolean; onClear: () => void }) {
  if (filtersActive) {
    return (
      <EmptyState
        icon={SearchX}
        title="No interviews match"
        description="Try different search words, or clear the filters."
        action={
          <Button variant="outline" onClick={onClear}>
            Clear filters
          </Button>
        }
      />
    );
  }
  if (view === "upcoming") {
    return (
      <EmptyState
        icon={CalendarClock}
        title="No upcoming interviews"
        description="Pending rounds scheduled in the future show up here in chronological order."
      />
    );
  }
  if (view === "past") {
    return (
      <EmptyState
        icon={History}
        title="No past interviews yet"
        description="Completed rounds and past interview dates collect here so you can review outcomes and follow-ups."
      />
    );
  }
  if (view === "questions") {
    return (
      <EmptyState
        icon={BookOpen}
        title="No interview questions recorded yet"
        description="Edit any interview round and fill in Questions asked to build your personal question bank."
      />
    );
  }
  return (
    <EmptyState
      icon={MessagesSquare}
      title="No interviews yet"
      description="Open a job application or a research opportunity and add each round as it is booked."
      action={
        <div className="flex flex-wrap justify-center gap-2">
          <Link href="/jobs" className={buttonVariants({ variant: "outline" })}>
            <Briefcase data-icon="inline-start" />
            Job applications
          </Link>
          <Link href="/research" className={buttonVariants({ variant: "outline" })}>
            <FlaskConical data-icon="inline-start" />
            Research opportunities
          </Link>
        </div>
      }
    />
  );
}

/** Unified view across all job and research interview rounds, plus a searchable question bank. */
export function InterviewsHub() {
  const { get, page, update } = useListParams();
  const tab = TABS.find((t) => t.value === get("view")) ?? TABS[0];
  const [editing, setEditing] = useState<InterviewListItem | null>(null);
  const [focusedTab, setFocusedTab] = useState<InterviewView | null>(null);
  const tablistRef = useRef<HTMLDivElement>(null);

  const filterValues = readFilterValues(get, FILTERS);
  const filtersActive = Object.values(filterValues).some(Boolean);
  const urlSort = get("sort");
  const validSort = tab.sortOptions.find((o) => o.value === urlSort)?.value ?? tab.sortOptions[0].value;
  // Omit `sort` when using the view's default so the API applies its per-view default order.
  const sortParam = validSort === tab.sortOptions[0].value ? "" : validSort;
  const params = {
    view: tab.value,
    ...filterValues,
    sort: sortParam,
    page,
    page_size: PAGE_SIZE,
  };

  const query = useQuery({
    queryKey: keys.interviewsList(params),
    queryFn: () => api<Paginated<InterviewListItem>>("/interviews", { query: params }),
    placeholderData: keepPreviousData,
  });
  usePageClamp(query, page, update);

  const nowDate = new Date(useNow());
  const activeTabStop = focusedTab && TABS.some((t) => t.value === focusedTab) ? focusedTab : tab.value;

  function focusTabAt(index: number) {
    const target = TABS[index];
    if (!target) return;
    setFocusedTab(target.value);
    const btn = tablistRef.current?.querySelector<HTMLButtonElement>(`[data-tab-value="${target.value}"]`);
    btn?.focus();
    btn?.scrollIntoView({ block: "nearest", inline: "nearest" });
  }

  function clearFilters() {
    update({ q: null, ...Object.fromEntries(FILTERS.map((f) => [f.key, null])) });
  }

  return (
    <>
      <PageHeader
        title="Interviews"
        icon={MessagesSquare}
        description="Upcoming rounds, past outcomes and your question bank across jobs and research."
      />
      <div
        ref={tablistRef}
        role="tablist"
        aria-label="Interview views"
        onBlur={(e) => {
          if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setFocusedTab(null);
        }}
        className="mb-4 flex max-w-full gap-0.5 overflow-x-auto rounded-xl bg-muted p-1 sm:w-fit"
      >
        {TABS.map((t, index) => {
          const selected = t.value === tab.value;
          return (
            <Button
              key={t.value}
              id={`interview-tab-${t.value}`}
              data-tab-value={t.value}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls="interviews-tabpanel"
              tabIndex={t.value === activeTabStop ? 0 : -1}
              variant="ghost"
              size="sm"
              className={cn(
                "relative shrink-0",
                segmentClass(selected),
                selected && "after:pointer-events-none after:absolute after:inset-x-2.5 after:bottom-0.5 after:border-b-2 after:border-primary",
              )}
              onKeyDown={(e) => {
                if (e.key === "ArrowRight") {
                  e.preventDefault();
                  focusTabAt((index + 1) % TABS.length);
                } else if (e.key === "ArrowLeft") {
                  e.preventDefault();
                  focusTabAt((index - 1 + TABS.length) % TABS.length);
                } else if (e.key === "Home") {
                  e.preventDefault();
                  focusTabAt(0);
                } else if (e.key === "End") {
                  e.preventDefault();
                  focusTabAt(TABS.length - 1);
                }
              }}
              onClick={() => {
                setFocusedTab(t.value);
                update({ view: t.value === "all" ? null : t.value, sort: null });
              }}
            >
              {t.label}
            </Button>
          );
        })}
      </div>
      <ListToolbar filters={FILTERS} searchPlaceholder="Search round, company, questions or notes" sortOptions={tab.sortOptions} />
      <div id="interviews-tabpanel" role="tabpanel" aria-labelledby={`interview-tab-${tab.value}`}>
        <DataState query={query} empty={<HubEmptyState view={tab.value} filtersActive={filtersActive} onClear={clearFilters} />}>
          {(data) => (
            <>
              <ul className="divide-y rounded-2xl border bg-card shadow-card">
                {data.items.map((item) => (
                  <InterviewHubRow key={item.id} item={item} view={tab.value} now={nowDate} onEdit={() => setEditing(item)} />
                ))}
              </ul>
              <Pagination page={data.page} pageSize={data.page_size} total={data.total} onPageChange={(p) => update({ page: String(p) })} />
            </>
          )}
        </DataState>
      </div>
      {editing ? (
        <InterviewFormDialog
          key={editing.id}
          open
          onOpenChange={(open) => !open && setEditing(null)}
          entityType={editing.parent_type}
          entityId={editing.parent_id}
          interview={editing}
        />
      ) : null}
    </>
  );
}
