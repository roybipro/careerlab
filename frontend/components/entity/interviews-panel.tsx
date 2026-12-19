"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Clock, ExternalLink, MapPin, MessagesSquare, Pencil, Plus, Trash2, Users } from "lucide-react";
import { useRef, useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "@/components/confirm-dialog";
import { DataState } from "@/components/data-state";
import { InterviewFormDialog } from "@/components/entity/interview-form";
import { Stars, WRAP, interviewCollectionPath, relativeDate } from "@/components/entity/interview-parts";
import { StatusBadge } from "@/components/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api, ApiError } from "@/lib/api";
import { INTERVIEW_TYPES, optionLabel } from "@/lib/enums";
import { formatDateTime, safeHttpUrl } from "@/lib/format";
import { invalidateEntity, keys } from "@/lib/keys";
import type { Interview, InterviewParentType } from "@/lib/types";
import { useNow } from "@/lib/use-now";
import { cn } from "@/lib/utils";

function InterviewRow({
  entityType,
  entityId,
  interview,
  isNext,
  now,
  onEdit,
  onDelete,
}: {
  entityType: InterviewParentType;
  entityId: string;
  interview: Interview;
  isNext: boolean;
  now: Date;
  onEdit: () => void;
  onDelete: () => void;
}) {
  const client = useQueryClient();
  const link = safeHttpUrl(interview.location);
  const basePath = interviewCollectionPath(entityType, entityId);
  const queryKey = keys.entityInterviews(entityType, entityId);
  const mutationKey = [...queryKey, "thank-you"] as const;
  const counter = useRef(0);
  const rollbackRef = useRef<boolean | undefined>(undefined);
  const [optimistic, setOptimistic] = useState<boolean | null>(null);

  const thankYou = useMutation({
    mutationKey,
    mutationFn: (value: boolean) => api<Interview>(`${basePath}/${interview.id}`, { method: "PATCH", body: { thank_you_sent: value } }),
    onMutate: async (value) => {
      const seq = ++counter.current;
      if (rollbackRef.current === undefined) {
        rollbackRef.current = client.getQueryData<Interview[]>(queryKey)?.find((i) => i.id === interview.id)?.thank_you_sent ?? interview.thank_you_sent;
      }
      await client.cancelQueries({ queryKey });
      client.setQueryData<Interview[]>(queryKey, (old) => old?.map((i) => (i.id === interview.id ? { ...i, thank_you_sent: value } : i)));
      return { seq };
    },
    onSuccess: (data) => {
      rollbackRef.current = data.thank_you_sent;
    },
    onError: (e, _value, context) => {
      if (counter.current === context?.seq && context !== undefined) {
        const revertTo = rollbackRef.current ?? interview.thank_you_sent;
        client.setQueryData<Interview[]>(queryKey, (old) => old?.map((i) => (i.id === interview.id ? { ...i, thank_you_sent: revertTo } : i)));
        setOptimistic(null);
      }
      toast.error(`Could not save. ${e instanceof ApiError ? e.message : "Something went wrong."}`);
    },
    onSettled: async (_data, _error, _value, context) => {
      if (client.isMutating({ mutationKey }) > 1) return;
      rollbackRef.current = undefined;
      await Promise.all([
        client.invalidateQueries({ queryKey }),
        client.invalidateQueries({ queryKey: keys.interviews }),
      ]);
      if (counter.current === context?.seq) setOptimistic(null);
    },
  });
  const checked = optimistic ?? interview.thank_you_sent;

  return (
    <li className={cn("space-y-2 py-4 first:pt-0 last:pb-0", isNext && "-mx-3 rounded-lg bg-accent/40 px-3 first:pt-3 last:pb-3")}>
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
        <div className="min-w-0 flex-1">
          <p className={cn("font-medium", WRAP)}>
            {interview.title}
            {isNext ? <span className="ml-2 rounded-full bg-primary px-2 py-0.5 text-[0.6875rem] font-medium text-primary-foreground align-middle">Next</span> : null}
          </p>
          <p className="text-xs text-muted-foreground">{optionLabel(INTERVIEW_TYPES, interview.interview_type)}</p>
        </div>
        <StatusBadge status={interview.outcome} />
      </div>

      <dl className="grid grid-cols-1 gap-x-4 gap-y-1 text-sm sm:grid-cols-2">
        {interview.scheduled_at ? (
          <div className="flex items-center gap-1.5">
            <dt>
              <CalendarClock className="size-3.5 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">When</span>
            </dt>
            <dd className="tabular-nums">
              {formatDateTime(interview.scheduled_at)} <span className="text-xs text-muted-foreground">({relativeDate(interview.scheduled_at, now)})</span>
            </dd>
          </div>
        ) : null}
        {interview.duration_minutes ? (
          <div className="flex items-center gap-1.5">
            <dt>
              <Clock className="size-3.5 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Length</span>
            </dt>
            <dd>{interview.duration_minutes} minutes</dd>
          </div>
        ) : null}
        {interview.location ? (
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
                interview.location
              )}
            </dd>
          </div>
        ) : null}
        {interview.interviewers ? (
          <div className="flex min-w-0 items-center gap-1.5">
            <dt>
              <Users className="size-3.5 shrink-0 text-muted-foreground" aria-hidden="true" />
              <span className="sr-only">Interviewers</span>
            </dt>
            <dd className={WRAP}>{interview.interviewers}</dd>
          </div>
        ) : null}
        {interview.rating ? (
          <div className="flex items-center gap-1.5">
            <dt className="text-xs text-muted-foreground">How it went</dt>
            <dd>
              <Stars rating={interview.rating} />
            </dd>
          </div>
        ) : null}
      </dl>

      {interview.questions ? (
        <div>
          <h4 className="text-xs font-medium text-muted-foreground">Questions asked</h4>
          {/* Rendered as text, never as markup; line breaks are kept. */}
          <p className={cn("mt-0.5 text-sm whitespace-pre-wrap", WRAP)}>{interview.questions}</p>
        </div>
      ) : null}
      {interview.notes ? (
        <div>
          <h4 className="text-xs font-medium text-muted-foreground">Notes</h4>
          <p className={cn("mt-0.5 text-sm whitespace-pre-wrap", WRAP)}>{interview.notes}</p>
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
          />
          Thank-you note sent
        </label>
        <Button variant="outline" size="sm" onClick={onEdit} aria-label={`Edit ${interview.title}`}>
          <Pencil data-icon="inline-start" />
          Edit
        </Button>
        <Button variant="ghost" size="sm" className="text-destructive hover:bg-destructive-soft hover:text-destructive" onClick={onDelete} aria-label={`Delete ${interview.title}`}>
          <Trash2 data-icon="inline-start" />
          Delete
        </Button>
      </div>
    </li>
  );
}

/** The interview rounds of a job or research opportunity, in date order, with the next upcoming one marked. */
export function InterviewsPanel({ entityType, entityId }: { entityType: InterviewParentType; entityId: string }) {
  const client = useQueryClient();
  const basePath = interviewCollectionPath(entityType, entityId);
  const query = useQuery({
    queryKey: keys.entityInterviews(entityType, entityId),
    queryFn: () => api<Interview[]>(basePath),
  });
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<Interview | null>(null);
  const [deleting, setDeleting] = useState<Interview | null>(null);

  const remove = useMutation({
    mutationFn: (i: Interview) => api<void>(`${basePath}/${i.id}`, { method: "DELETE" }),
    onSuccess: async () => {
      setDeleting(null);
      await invalidateEntity(client, entityType, entityId);
      toast.success("Interview deleted");
    },
    onError: (e) => {
      setDeleting(null);
      toast.error(e instanceof ApiError ? e.message : "Could not delete the interview.");
    },
  });

  // Ticks every minute so relative labels and "next" stay right across midnight.
  const now = useNow();
  const nowDate = new Date(now);
  const next = query.data?.find((i) => i.outcome === "pending" && i.scheduled_at && new Date(i.scheduled_at).getTime() >= now);

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <MessagesSquare aria-hidden="true" />
          Interviews
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <Button size="sm" variant="outline" onClick={() => setAdding(true)}>
          <Plus data-icon="inline-start" />
          Add interview
        </Button>
        <DataState query={query} isEmpty={(d) => d.length === 0} empty={<p className="text-sm text-muted-foreground">No interviews yet. Add each round as it is booked: the date goes on your calendar feed, and you can note the questions and how it went.</p>}>
          {(data) => (
            <ul className="divide-y">
              {data.map((i) => (
                <InterviewRow
                  key={i.id}
                  entityType={entityType}
                  entityId={entityId}
                  interview={i}
                  isNext={i.id === next?.id}
                  now={nowDate}
                  onEdit={() => setEditing(i)}
                  onDelete={() => setDeleting(i)}
                />
              ))}
            </ul>
          )}
        </DataState>
      </CardContent>
      <InterviewFormDialog open={adding} onOpenChange={setAdding} entityType={entityType} entityId={entityId} />
      {editing ? <InterviewFormDialog key={editing.id} open onOpenChange={(open) => !open && setEditing(null)} entityType={entityType} entityId={entityId} interview={editing} /> : null}
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete the ${deleting?.title ?? ""} interview?`}
        description="Its notes and questions are deleted too. This cannot be undone."
        confirmLabel="Delete interview"
        pending={remove.isPending}
        onConfirm={() => deleting && remove.mutate(deleting)}
      />
    </Card>
  );
}
