"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { Bookmark, ExternalLink, FileCheck2, Mail, Sparkles, Target } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/input";
import { api } from "@/services/api";
import { formatDate, scoreColorClass } from "@/lib/utils";
import type { Job, JobMatch } from "@/types/api";

export default function JobDetailsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [job, setJob] = useState<Job | null>(null);
  const [match, setMatch] = useState<JobMatch | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!params.id) return;
    api.getJob(params.id).then(setJob).catch((e) => setMsg(e.message));
  }, [params.id]);

  if (!job) {
    return (
      <DashboardShell title="Job Details">
        <div className="text-sm text-muted-foreground">{msg || "Loading job..."}</div>
      </DashboardShell>
    );
  }

  return (
    <DashboardShell
      title={job.title}
      description={`${job.company_name} · ${job.location || "Location unspecified"}`}
      actions={
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="outline"
            onClick={async () => {
              await api.saveJob(job.id, "shortlisted");
              setMsg("Job shortlisted.");
            }}
          >
            <Bookmark className="mr-1.5 h-3.5 w-3.5" /> Shortlist
          </Button>
          <a href={job.application_url} target="_blank" rel="noreferrer">
            <Button size="sm" variant="outline">
              Original Posting <ExternalLink className="ml-1.5 h-3.5 w-3.5" />
            </Button>
          </a>
        </div>
      }
    >
      {msg && <div className="mb-4 rounded-lg border border-border bg-card p-3 text-sm">{msg}</div>}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="secondary">{job.source}</Badge>
              <Badge variant={job.remote_eligible ? "success" : "outline"}>
                {job.remote_type}
              </Badge>
              {job.international_applicants_explicit && (
                <Badge variant="success">International Applicants Explicitly Supported</Badge>
              )}
              {job.visa_sponsorship_stated === true && (
                <Badge variant="success">Visa Sponsorship Stated</Badge>
              )}
            </div>
            <CardTitle className="pt-2">Job Description</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <p className="whitespace-pre-line text-sm leading-relaxed text-foreground/90">
              {job.description}
            </p>
            <div>
              <h4 className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                Extracted Skills &amp; Keywords
              </h4>
              <div className="flex flex-wrap gap-1.5">
                {job.skills.map((s) => (
                  <Badge key={`${s.name}-${s.requirement_type}`} variant="outline">
                    {s.name} ({s.requirement_type})
                  </Badge>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>AI Workflow Actions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <Button
                className="w-full justify-start"
                variant="outline"
                disabled={busy !== null}
                onClick={async () => {
                  setBusy("analyze");
                  try {
                    await api.analyzeJob(job.id);
                    const updated = await api.getJob(job.id);
                    setJob(updated);
                    setMsg("Job description analyzed with Gemini.");
                  } finally {
                    setBusy(null);
                  }
                }}
              >
                <Sparkles className="mr-2 h-4 w-4 text-primary" />
                {busy === "analyze" ? "Analyzing..." : "Analyze JD with Gemini"}
              </Button>
              <Button
                className="w-full justify-start"
                variant="outline"
                disabled={busy !== null}
                onClick={async () => {
                  setBusy("match");
                  try {
                    const res = await api.matchJob(job.id);
                    setMatch(res);
                  } finally {
                    setBusy(null);
                  }
                }}
              >
                <Target className="mr-2 h-4 w-4 text-primary" />
                {busy === "match" ? "Scoring..." : "Compute Hybrid Match Score"}
              </Button>
              <Link href={`/resumes/customize?jobId=${job.id}`} className="block">
                <Button className="w-full justify-start" variant="outline">
                  <FileCheck2 className="mr-2 h-4 w-4 text-primary" />
                  Customize Resume for This Job
                </Button>
              </Link>
              <Link href={`/cover-letters?jobId=${job.id}`} className="block">
                <Button className="w-full justify-start" variant="outline">
                  <Mail className="mr-2 h-4 w-4 text-primary" />
                  Generate Cover Letter
                </Button>
              </Link>
              <Button
                className="w-full"
                onClick={async () => {
                  await api.createApplication({ job_id: job.id, status: "saved" });
                  router.push("/applications");
                }}
              >
                Track &amp; Prepare Application
              </Button>
            </CardContent>
          </Card>

          {match && (
            <Card>
              <CardHeader>
                <CardTitle>Match Summary</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div className={`inline-block rounded-lg border px-3 py-1.5 font-bold ${scoreColorClass(match.overall_score)}`}>
                  Overall: {Math.round(match.overall_score)}%
                </div>
                <div className="text-xs text-muted-foreground">
                  Skills: {Math.round(match.technical_skill_score)}% · Experience: {Math.round(match.experience_score)}% · Location: {Math.round(match.location_score)}%
                </div>
                {match.missing_skills.length > 0 && (
                  <div>
                    <div className="text-xs font-medium">Missing Skills</div>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {match.missing_skills.map((s) => (
                        <Badge key={s} variant="warning">{s}</Badge>
                      ))}
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader><CardTitle>Metadata</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs text-muted-foreground">
              <div>Posted: {formatDate(job.posted_at)}</div>
              <div>Discovered: {formatDate(job.discovered_at)}</div>
              <div>Salary: {job.salary_text || (job.salary_min ? `${job.salary_min} - ${job.salary_max}` : "Not stated")}</div>
              <div>Analysis Status: {job.analysis_status}</div>
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardShell>
  );
}
