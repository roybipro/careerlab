"use client";

import { useQuery } from "@tanstack/react-query";
import { BarChart3, Briefcase, CalendarRange, Filter, FlaskConical, Megaphone, MessagesSquare } from "lucide-react";
import { ConversionFunnel } from "@/components/charts/conversion-funnel";
import { MonthlyActivity } from "@/components/charts/monthly-activity";
import { StatusDistribution } from "@/components/charts/status-distribution";
import { DataState, EmptyState } from "@/components/data-state";
import { PageHeader } from "@/components/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { INTERVIEW_TYPES, JOB_SOURCES, optionLabel, statusLabel } from "@/lib/enums";
import { keys } from "@/lib/keys";
import type { Analytics } from "@/lib/types";

function formatSourceLabel(raw: string): string {
  const match = JOB_SOURCES.find((o) => o.value === raw.toLowerCase());
  return match?.label ?? optionLabel(JOB_SOURCES, raw) ?? raw;
}

export default function AnalyticsPage() {
  const query = useQuery({ queryKey: keys.dashboardPart("analytics"), queryFn: () => api<Analytics>("/dashboard/analytics") });

  return (
    <>
      <PageHeader title="Analytics" description="How your search is going." icon={BarChart3} />
      <DataState query={query} isEmpty={() => false}>
        {(data) => {
          const decidedRounds = data.interviews.passed + data.interviews.not_passed;
          const passRate = decidedRounds > 0 ? `${Math.round((data.interviews.passed / decidedRounds) * 100)}%` : "—";
          const avgRating = data.interviews.average_rating !== null ? `${data.interviews.average_rating.toFixed(1)} / 5` : "—";

          return (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>
                    <Filter aria-hidden="true" />
                    Job conversion funnel
                  </CardTitle>
                  <CardDescription>How tracked job applications progress through interviews and offers.</CardDescription>
                </CardHeader>
                <CardContent>
                  <ConversionFunnel
                    title="Job conversion funnel"
                    stages={[
                      { key: "total", label: "Total", count: data.funnel.jobs_total, barClass: "bg-tone-slate" },
                      { key: "applied", label: "Applied", count: data.funnel.jobs_applied, barClass: "bg-tone-blue" },
                      { key: "interviewing", label: "Interviewing", count: data.funnel.jobs_interviewing, barClass: "bg-tone-amber" },
                      { key: "offers", label: "Offers", count: data.funnel.jobs_offers, barClass: "bg-tone-green" },
                    ]}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>
                    <Filter aria-hidden="true" />
                    Research conversion funnel
                  </CardTitle>
                  <CardDescription>How tracked research opportunities move from application to acceptance.</CardDescription>
                </CardHeader>
                <CardContent>
                  <ConversionFunnel
                    title="Research conversion funnel"
                    stages={[
                      { key: "total", label: "Total", count: data.funnel.research_total, barClass: "bg-tone-slate" },
                      { key: "applied", label: "Applied", count: data.funnel.research_applied, barClass: "bg-tone-blue" },
                      { key: "interviewing", label: "Interviewing", count: data.funnel.research_interviewing, barClass: "bg-tone-amber" },
                      { key: "accepted", label: "Accepted", count: data.funnel.research_accepted, barClass: "bg-tone-green" },
                    ]}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>
                    <MessagesSquare aria-hidden="true" />
                    Interview performance
                  </CardTitle>
                  <CardDescription>Outcomes, self-ratings and round formats across jobs and research.</CardDescription>
                </CardHeader>
                <CardContent className="space-y-5">
                  <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-xl border bg-muted/40 p-3">
                      <dt className="text-xs text-muted-foreground">Total rounds</dt>
                      <dd className="mt-1 text-xl font-semibold tracking-tight tabular-nums">{data.interviews.total}</dd>
                    </div>
                    <div className="rounded-xl border bg-muted/40 p-3">
                      <dt className="text-xs text-muted-foreground">Upcoming</dt>
                      <dd className="mt-1 text-xl font-semibold tracking-tight tabular-nums">{data.interviews.upcoming}</dd>
                    </div>
                    <div className="rounded-xl border bg-muted/40 p-3">
                      <dt className="text-xs text-muted-foreground">Pass rate</dt>
                      <dd className="mt-1 text-xl font-semibold tracking-tight tabular-nums">{passRate}</dd>
                    </div>
                    <div className="rounded-xl border bg-muted/40 p-3">
                      <dt className="text-xs text-muted-foreground">Average rating</dt>
                      <dd className="mt-1 text-xl font-semibold tracking-tight tabular-nums">{avgRating}</dd>
                    </div>
                  </dl>
                  <StatusDistribution
                    title="Interview rounds by type"
                    data={data.interviews.by_type}
                    formatLabel={(s) => optionLabel(INTERVIEW_TYPES, s) ?? statusLabel(s)}
                    emptyHint="Add an interview round on a job or research opportunity and its type shows up here."
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>
                    <Megaphone aria-hidden="true" />
                    Job applications by source
                  </CardTitle>
                  <CardDescription>Where your applications, interviews and offers come from.</CardDescription>
                </CardHeader>
                <CardContent>
                  {data.job_sources.length === 0 ? (
                    <EmptyState
                      title="No job sources recorded yet"
                      description="Set a Source on your job applications (such as Referral or LinkedIn) to compare where interviews and offers come from."
                    />
                  ) : (
                    <div
                      tabIndex={0}
                      role="region"
                      aria-label="Job applications by source"
                      className="overflow-x-auto rounded-xl border focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
                    >
                      <table className="w-full border-separate border-spacing-0 text-sm">
                        <caption className="sr-only">Job applications by source</caption>
                        <thead className="sticky top-0 z-10 bg-muted/60">
                          <tr>
                            <th scope="col" className="h-10 border-b px-3.5 text-left text-xs font-medium whitespace-nowrap text-muted-foreground">
                              Source
                            </th>
                            <th scope="col" className="h-10 border-b px-3.5 text-right text-xs font-medium whitespace-nowrap text-muted-foreground">
                              Applications
                            </th>
                            <th scope="col" className="h-10 border-b px-3.5 text-right text-xs font-medium whitespace-nowrap text-muted-foreground">
                              Interviewing
                            </th>
                            <th scope="col" className="h-10 border-b px-3.5 text-right text-xs font-medium whitespace-nowrap text-muted-foreground">
                              Offers
                            </th>
                          </tr>
                        </thead>
                        <tbody className="[&_tr:last-child>*]:border-b-0">
                          {data.job_sources.map((row) => (
                            <tr key={row.source} className="transition-colors hover:bg-muted/50">
                              <th scope="row" className="sticky left-0 border-b bg-card px-3.5 py-2.5 text-left font-medium whitespace-nowrap">
                                {formatSourceLabel(row.source)}
                              </th>
                              <td className="border-b px-3.5 py-2.5 text-right tabular-nums">{row.total}</td>
                              <td className="border-b px-3.5 py-2.5 text-right tabular-nums">{row.interviewing}</td>
                              <td className="border-b px-3.5 py-2.5 text-right tabular-nums">{row.offers}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>
                    <Briefcase aria-hidden="true" />
                    Job applications by status
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <StatusDistribution title="Job applications by status" data={data.job_status} emptyHint="Add a job application and its status shows up here." />
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>
                    <FlaskConical aria-hidden="true" />
                    Research opportunities by status
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <StatusDistribution title="Research opportunities by status" data={data.research_status} emptyHint="Add a research opportunity and its status shows up here." />
                </CardContent>
              </Card>

              <Card className="lg:col-span-2">
                <CardHeader>
                  <CardTitle>
                    <CalendarRange aria-hidden="true" />
                    Monthly activity
                  </CardTitle>
                  <CardDescription>Applications and opportunities by application date, last 12 months. Records with no application date are not counted.</CardDescription>
                </CardHeader>
                <CardContent>
                  <MonthlyActivity data={data.monthly} />
                </CardContent>
              </Card>
            </div>
          );
        }}
      </DataState>
    </>
  );
}
