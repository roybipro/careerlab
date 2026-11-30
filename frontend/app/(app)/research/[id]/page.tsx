"use client";

import { Banknote, Building2, CalendarClock, Coins, FlaskConical, Globe, GraduationCap, Info, Link2, Mail, MapPin, Microscope, Send, Tag } from "lucide-react";
import { use } from "react";
import { ActivityTimeline } from "@/components/entity/activity-timeline";
import { Field, TextSection, UrlValue } from "@/components/entity/detail-parts";
import { EntityDetailPage } from "@/components/entity/entity-detail-page";
import { InterviewsPanel } from "@/components/entity/interviews-panel";
import { LinkedContacts } from "@/components/entity/linked-contacts";
import { NotesPanel } from "@/components/entity/notes-panel";
import { RemindersPanel } from "@/components/entity/reminders-panel";
import { DocumentChecklist } from "@/components/research/document-checklist";
import { PublicationLinks } from "@/components/research/publication-links";
import { ResearchFormDialog } from "@/components/research/research-form";
import { StatusBadge } from "@/components/status-badge";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { FUNDING_STATUSES, OPPORTUNITY_TYPES, optionLabel } from "@/lib/enums";
import { formatDateOnly } from "@/lib/format";
import type { Research } from "@/lib/types";

function ResearchDetails({ item }: { item: Research }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <Info aria-hidden="true" />
          Details
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-6">
        <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Type" icon={Tag}>{optionLabel(OPPORTUNITY_TYPES, item.opportunity_type)}</Field>
          <Field label="Funding" icon={Banknote}>{optionLabel(FUNDING_STATUSES, item.funding_status)}</Field>
          <Field label="Funding amount" icon={Coins}>{item.funding_amount}</Field>
          <Field label="Country" icon={MapPin}>{item.country}</Field>
          <Field label="Department" icon={Building2}>{item.department}</Field>
          <Field label="Laboratory" icon={FlaskConical}>{item.laboratory}</Field>
          <Field label="Research area" icon={Microscope}>{item.research_area}</Field>
          <Field label="Application date" icon={Send}>{formatDateOnly(item.application_date)}</Field>
          <Field label="Deadline" icon={CalendarClock}>{formatDateOnly(item.deadline)}</Field>
          <Field label="Professor" icon={GraduationCap}>{item.professor_name}</Field>
          <Field label="Professor email" icon={Mail}>{item.professor_email}</Field>
          <Field label="Professor website" icon={Globe}>{item.professor_website ? <UrlValue value={item.professor_website} /> : null}</Field>
          <Field label="Website" icon={Globe}>{item.website ? <UrlValue value={item.website} /> : null}</Field>
          <Field label="Application URL" icon={Link2}>{item.application_url ? <UrlValue value={item.application_url} /> : null}</Field>
        </dl>
        {item.research_interests.length > 0 ? (
          <section>
            <h3 className="mb-1.5 text-xs text-muted-foreground">Research interests</h3>
            <ul className="flex flex-wrap gap-1.5">
              {item.research_interests.map((tag) => (
                <li key={tag}>
                  <Badge variant="secondary" className="max-w-full break-all whitespace-normal">
                    {tag}
                  </Badge>
                </li>
              ))}
            </ul>
          </section>
        ) : null}
        <TextSection title="Description" value={item.description} />
        <TextSection title="Eligibility" value={item.eligibility} />
        <TextSection title="Language test requirements" value={item.language_test_requirements} />
        <TextSection title="Notes" value={item.notes} />
      </CardContent>
    </Card>
  );
}

export default function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  return (
    <EntityDetailPage<Research>
      type="research"
      id={id}
      path="/research"
      noun="research opportunity"
      backLabel="Research opportunities"
      title={(item) => item.title}
      description={(item) => item.organization}
      deleteDescription="This deletes the opportunity together with its interview rounds, notes and reminders. Linked contacts are kept. This cannot be undone."
      badges={(item) => <StatusBadge status={item.status} />}
      renderEdit={(item, open, onOpenChange) => <ResearchFormDialog open={open} onOpenChange={onOpenChange} research={item} />}
    >
      {(item) => (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <div className="lg:col-span-2">
            <ResearchDetails item={item} />
          </div>
          <div className="lg:col-span-2">
            <InterviewsPanel entityType="research" entityId={item.id} />
          </div>
          <div className="space-y-6">
            <DocumentChecklist research={item} />
            <PublicationLinks research={item} />
            <NotesPanel entityType="research" entityId={item.id} />
          </div>
          <div className="space-y-6">
            <LinkedContacts entityType="research" entityId={item.id} />
            <RemindersPanel relatedType="research" relatedId={item.id} />
            <ActivityTimeline entityType="research" entityId={item.id} />
          </div>
        </div>
      )}
    </EntityDetailPage>
  );
}
