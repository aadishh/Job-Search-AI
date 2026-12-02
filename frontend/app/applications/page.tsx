"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, ExternalLink, Play, ShieldAlert, XCircle } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Textarea } from "@/components/ui/input";
import { api } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Application, ApplicationStatus, Job } from "@/types/api";

const KANBAN_COLUMNS: Array<{ key: ApplicationStatus; label: string }> = [
  { key: "saved", label: "Saved" },
  { key: "shortlisted", label: "Shortlisted" },
  { key: "prepared", label: "Prepared" },
  { key: "awaiting_approval", label: "Awaiting Approval" },
  { key: "manual_required", label: "Manual Package" },
  { key: "submitted", label: "Submitted" },
  { key: "interview", label: "Interview" },
  { key: "offer", label: "Offer" },
  { key: "rejected", label: "Rejected" },
];

export default function ApplicationsPage() {
  const [apps, setApps] = useState<Application[]>([]);
  const [jobsMap, setJobsMap] = useState<Record<string, Job>>({});
  const [selected, setSelected] = useState<Application | null>(null);
  const [notesDraft, setNotesDraft] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const [appList, jobRes] = await Promise.all([
      api.listApplications(),
      api.searchJobs({ page: 1, page_size: 100 }),
    ]);
    setApps(appList);
    const map: Record<string, Job> = {};
    jobRes.items.forEach((j) => {
      map[j.id] = j;
    });
    setJobsMap(map);
    if (selected) {
      const updated = appList.find((a) => a.id === selected.id) || null;
      setSelected(updated);
      if (updated) setNotesDraft(updated.notes || "");
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handlePrepare = async (app: Application) => {
    const updated = await api.prepareApplication(app.id, {});
    setSelected(updated);
    setMsg(
      updated.automation_permitted
        ? "Application prepared. Review the preview and click Approve & Submit to proceed."
        : "Site does not allow automated submission. Prepared answers and application link are ready below."
    );
    await load();
  };

  const handleApproveAndSubmit = async (app: Application, approved: boolean) => {
    const updated = await api.approveApplication(app.id, {
      approved,
      confirm_submission: approved,
    });
    setSelected(updated);
    setMsg(
      approved
        ? `Application state updated to "${updated.status}".`
        : "Submission declined; application remains unsubmitted."
    );
    await load();
  };

  return (
    <DashboardShell
      title="Application Tracker & Approval Gate"
      description="Kanban lifecycle board with Playwright form preparation and mandatory human approval before submission."
    >
      {msg && <div className="mb-4 rounded-lg border border-border bg-card p-3 text-sm">{msg}</div>}

      {/* Kanban Board */}
      <div className="flex gap-4 overflow-x-auto pb-4">
        {KANBAN_COLUMNS.map((col) => {
          const items = apps.filter((a) => a.status === col.key);
          return (
            <div
              key={col.key}
              className="w-72 shrink-0 rounded-xl border border-border bg-muted/40 p-3"
            >
              <div className="mb-3 flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide">
                  {col.label}
                </span>
                <Badge variant="secondary">{items.length}</Badge>
              </div>
              <div className="space-y-2.5">
                {items.map((a) => {
                  const job = jobsMap[a.job_id];
                  return (
                    <div
                      key={a.id}
                      onClick={() => {
                        setSelected(a);
                        setNotesDraft(a.notes || "");
                      }}
                      className={`cursor-pointer rounded-lg border bg-card p-3 text-xs shadow-sm transition-colors ${
                        selected?.id === a.id ? "border-primary ring-1 ring-primary" : "border-border"
                      }`}
                    >
                      <div className="font-semibold">
                        {job?.title || "Tracked Position"}
                      </div>
                      <div className="mt-0.5 text-muted-foreground">
                        {job?.company_name || a.application_url}
                      </div>
                      <div className="mt-2 flex items-center justify-between text-[11px] text-muted-foreground">
                        <span>Updated {formatDate(a.updated_at)}</span>
                        {a.user_approved && <Badge variant="success">Approved</Badge>}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          );
        })}
      </div>

      {/* Selected Application Inspector & Human-in-the-Loop Preview */}
      {selected && (
        <Card className="mt-6">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle>
                {jobsMap[selected.job_id]?.title || "Application Details"}
              </CardTitle>
              <CardDescription>
                Status: <span className="font-semibold">{selected.status}</span> ·{" "}
                <a
                  href={selected.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center text-primary hover:underline"
                >
                  Open Original URL <ExternalLink className="ml-1 h-3 w-3" />
                </a>
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                className="h-8 rounded-md border border-input bg-background px-2 text-xs"
                value={selected.status}
                onChange={async (e) => {
                  await api.updateApplication(selected.id, { status: e.target.value });
                  await load();
                }}
              >
                {KANBAN_COLUMNS.map((c) => (
                  <option key={c.key} value={c.key}>{c.label}</option>
                ))}
                <option value="withdrawn">Withdrawn</option>
              </select>
              <Button size="sm" variant="outline" onClick={() => void handlePrepare(selected)}>
                <Play className="mr-1.5 h-3.5 w-3.5" /> Prepare with Playwright
              </Button>
            </div>
          </CardHeader>
          <CardContent className="grid gap-6 lg:grid-cols-2">
            {/* Pre-Submission Preview */}
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <ShieldAlert className="h-4 w-4 text-primary" />
                Pre-Submission Preview &amp; Human Approval Gate
              </div>
              <pre className="max-h-64 overflow-auto rounded-lg border border-border bg-muted/40 p-3 text-xs">
                {JSON.stringify(
                  {
                    automation_permitted: selected.automation_permitted,
                    form_inspection: selected.form_fields_snapshot,
                    prepared_answers: selected.prepared_answers,
                  },
                  null,
                  2
                )}
              </pre>
              {selected.status === "awaiting_approval" && (
                <div className="flex flex-wrap gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
                  <div className="w-full text-xs font-medium text-amber-900">
                    Review all prepared responses above. Confirm only if you want CareerPilot AI to submit on your behalf.
                  </div>
                  <Button
                    size="sm"
                    onClick={() => void handleApproveAndSubmit(selected, true)}
                  >
                    <CheckCircle2 className="mr-1.5 h-3.5 w-3.5" /> Approve &amp; Submit
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => void handleApproveAndSubmit(selected, false)}
                  >
                    <XCircle className="mr-1.5 h-3.5 w-3.5" /> Decline Submission
                  </Button>
                </div>
              )}
            </div>

            {/* Notes & Audit Events */}
            <div className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium">Notes</label>
                <Textarea
                  value={notesDraft}
                  onChange={(e) => setNotesDraft(e.target.value)}
                  placeholder="Interview notes, recruiter contact, follow-up plan..."
                />
                <Button
                  size="sm"
                  className="mt-2"
                  variant="outline"
                  onClick={async () => {
                    await api.updateApplication(selected.id, { notes: notesDraft });
                    setMsg("Notes updated.");
                    await load();
                  }}
                >
                  Save Notes
                </Button>
              </div>

              <div>
                <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                  Audit Event Log
                </div>
                <div className="max-h-48 space-y-1.5 overflow-auto">
                  {selected.events.map((ev) => (
                    <div key={ev.id} className="rounded border border-border px-2.5 py-1.5 text-xs">
                      <span className="font-medium">{ev.event_type}</span>
                      {ev.to_status && <span> → {ev.to_status}</span>}
                      <span className="ml-2 text-muted-foreground">
                        {formatDate(ev.created_at)}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      )}
    </DashboardShell>
  );
}
