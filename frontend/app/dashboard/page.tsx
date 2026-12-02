"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bookmark,
  Briefcase,
  CheckCircle2,
  Send,
  Sparkles,
  Target,
  TrendingUp,
} from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api } from "@/services/api";
import { scoreColorClass } from "@/lib/utils";
import type { DashboardSummary } from "@/types/api";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getDashboardSummary()
      .then(setSummary)
      .catch((e) => setError(e.message));
  }, []);

  const stats = [
    {
      label: "Total Jobs Discovered",
      value: summary?.total_jobs_discovered ?? 0,
      icon: Briefcase,
    },
    {
      label: "High-Match Jobs",
      value: summary?.high_match_jobs ?? 0,
      icon: Target,
    },
    {
      label: "Saved Jobs",
      value: summary?.saved_jobs ?? 0,
      icon: Bookmark,
    },
    {
      label: "Applications Submitted",
      value: summary?.applications_submitted ?? 0,
      icon: Send,
    },
    {
      label: "Interviews",
      value: summary?.interviews ?? 0,
      icon: Sparkles,
    },
    {
      label: "Response Rate",
      value: `${summary?.response_rate_percent ?? 0}%`,
      icon: TrendingUp,
    },
  ];

  return (
    <DashboardShell
      title="Main Dashboard"
      description="Overview of your job pipeline, AI match scores, and next actions."
      actions={
        <Link href="/jobs">
          <Button size="sm">
            Discover Jobs <ArrowRight className="ml-1.5 h-3.5 w-3.5" />
          </Button>
        </Link>
      }
    >
      {error && (
        <div className="mb-4 rounded-lg border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-6">
        {stats.map((s) => {
          const Icon = s.icon;
          return (
            <Card key={s.label}>
              <CardContent className="p-4">
                <div className="flex items-center justify-between text-muted-foreground">
                  <span className="text-xs font-medium">{s.label}</span>
                  <Icon className="h-4 w-4 text-primary" />
                </div>
                <div className="mt-2 text-2xl font-bold">{s.value}</div>
              </CardContent>
            </Card>
          );
        })}
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        {/* Recent Job Matches */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Recent High-Matching Jobs</CardTitle>
              <CardDescription>
                Hybrid deterministic + Gemini semantic match results
              </CardDescription>
            </div>
            <Link href="/matches">
              <Button variant="outline" size="sm">
                View All Matches
              </Button>
            </Link>
          </CardHeader>
          <CardContent>
            {!summary || summary.recent_matches.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border p-8 text-center text-sm text-muted-foreground">
                No job matches computed yet. Upload your resume, discover jobs, and run AI Matching.
              </div>
            ) : (
              <div className="space-y-3">
                {summary.recent_matches.map((m) => (
                  <Link
                    key={m.job_id}
                    href={`/jobs/${m.job_id}`}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-3.5 transition-colors hover:bg-accent/50"
                  >
                    <div>
                      <div className="font-medium">{m.title}</div>
                      <div className="text-xs text-muted-foreground">
                        {m.company_name} · {m.location || "Location unspecified"}{" "}
                        {m.remote_eligible && "· Remote"}
                      </div>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {m.matching_skills.slice(0, 4).map((sk) => (
                          <Badge key={sk} variant="success">
                            {sk}
                          </Badge>
                        ))}
                      </div>
                    </div>
                    <div
                      className={`rounded-lg border px-3 py-1.5 text-sm font-bold ${scoreColorClass(
                        m.overall_score
                      )}`}
                    >
                      {Math.round(m.overall_score)}% Match
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* Recommended Actions & Application Statistics */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Recommended Next Actions</CardTitle>
              <CardDescription>Personalized guidance from your workspace state</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {(summary?.recommended_actions || []).map((act, idx) => (
                <div key={idx} className="flex items-start gap-2.5 text-sm">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
                  <span>{act}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Application Success Statistics</CardTitle>
              <CardDescription>Pipeline outcomes across all tracked jobs</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex justify-between">
                <span className="text-muted-foreground">Submitted</span>
                <span className="font-semibold">{summary?.applications_submitted ?? 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Interviews</span>
                <span className="font-semibold text-blue-600">{summary?.interviews ?? 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Offers</span>
                <span className="font-semibold text-emerald-600">{summary?.offers ?? 0}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">Rejections</span>
                <span className="font-semibold text-rose-600">{summary?.rejections ?? 0}</span>
              </div>
            </CardContent>
          </Card>
        </div>
      </div>
    </DashboardShell>
  );
}
