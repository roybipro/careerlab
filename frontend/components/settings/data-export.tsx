"use client";

import { useMutation } from "@tanstack/react-query";
import { Download, FileSpreadsheet } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ApiError, downloadExport } from "@/lib/api";

const CSV_EXPORTS = [
  { key: "jobs", label: "Jobs CSV", path: "/account/export/jobs.csv", filename: "careerlab-jobs.csv" },
  { key: "research", label: "Research CSV", path: "/account/export/research.csv", filename: "careerlab-research.csv" },
  { key: "interviews", label: "Interviews CSV", path: "/account/export/interviews.csv", filename: "careerlab-interviews.csv" },
  { key: "projects", label: "Projects CSV", path: "/account/export/projects.csv", filename: "careerlab-projects.csv" },
  { key: "contacts", label: "Contacts CSV", path: "/account/export/contacts.csv", filename: "careerlab-contacts.csv" },
] as const;

type ExportTarget = { key: string; path: string; filename: string };

export function DataExport() {
  const [exportError, setExportError] = useState<string | null>(null);
  const [activeKey, setActiveKey] = useState<string | null>(null);

  const exportFile = useMutation({
    mutationFn: ({ path, filename }: ExportTarget) => downloadExport(path, filename),
    onMutate: ({ key }) => {
      setExportError(null);
      setActiveKey(key);
    },
    onError: (e) => {
      const message = e instanceof ApiError ? e.message : "Could not download your export. Try again.";
      setExportError(message);
      toast.error(message);
    },
    onSettled: () => setActiveKey(null),
  });

  return (
    <Card id="data-export" className="scroll-mt-20">
      <CardHeader>
        <CardTitle>
          <Download aria-hidden="true" />
          Export your data
        </CardTitle>
        <CardDescription>
          Download a complete JSON archive of your workspace, or export individual sections as spreadsheet-ready CSV files.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {exportError ? (
          <Alert variant="destructive">
            <AlertDescription>{exportError}</AlertDescription>
          </Alert>
        ) : null}
        <div>
          <Button
            type="button"
            disabled={exportFile.isPending}
            onClick={() => exportFile.mutate({ key: "json", path: "/account/export", filename: "careerlab-export.json" })}
          >
            <Download data-icon="inline-start" aria-hidden="true" />
            {activeKey === "json" ? "Downloading..." : "Download JSON archive"}
          </Button>
        </div>
        <div className="space-y-2">
          <p className="text-xs font-medium text-muted-foreground">Spreadsheet exports (CSV)</p>
          <div className="flex flex-wrap gap-2">
            {CSV_EXPORTS.map((item) => (
              <Button
                key={item.key}
                type="button"
                variant="outline"
                size="sm"
                disabled={exportFile.isPending}
                onClick={() => exportFile.mutate(item)}
              >
                <FileSpreadsheet data-icon="inline-start" aria-hidden="true" />
                {activeKey === item.key ? "Downloading..." : item.label}
              </Button>
            ))}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
