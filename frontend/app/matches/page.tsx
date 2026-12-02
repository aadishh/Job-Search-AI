"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { RefreshCw } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Input } from "@/components/ui/input";
import { api } from "@/services/api";
import { scoreColorClass } from "@/lib/utils";
import type { JobMatch } from "@/types/api";

export default function MatchesPage() {
  const [matches, setMatches] = useState<JobMatch[]>([]);
  const [minScore, setMinScore] = useState("0");
  const [running, setRunning] = useState(false);

  const load = async (threshold?: number) => {
    const res = await api.listMatches(threshold);
    setMatches(res);
  };

  useEffect(() => {
    void load(0);
  }, []);

  return (
    <DashboardShell
      title="AI Job Match Analysis"
      description="Transparent deterministic + Gemini semantic scoring against your career profile and resume."
      actions={
        <Button
          size="sm"
          disabled={running}
          onClick={async () => {
            setRunning(true);
            try {
              await api.matchBatch(15);
              await load(Number(minScore) || 0);
            } finally {
              setRunning(false);
            }
          }}
        >
          <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${running ? "animate-spin" : ""}`} />
          {running ? "Matching..." : "Match Recent Jobs"}
        </Button>
      }
    >
      <div className="mb-6 flex items-center gap-3">
        <label className="text-xs font-medium">Minimum Score Filter (%):</label>
        <Input
          type="number"
          min={0}
          max={100}
          className="w-28"
          value={minScore}
          onChange={(e) => setMinScore(e.target.value)}
        />
        <Button size="sm" variant="outline" onClick={() => void load(Number(minScore) || 0)}>
          Apply
        </Button>
      </div>

      {matches.length === 0 ? (
        <Card>
          <CardContent className="p-8 text-center text-sm text-muted-foreground">
            No matches above {minScore}%. Discover jobs and click &ldquo;Match Recent Jobs&rdquo;.
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-4">
          {matches.map((m) => (
            <Card key={m.id}>
              <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <Link
                    href={`/jobs/${m.job_id}`}
                    className="text-base font-semibold hover:text-primary"
                  >
                    {m.job?.title || m.job_id}
                  </Link>
                  <div className="text-xs text-muted-foreground">
                    {m.job?.company_name} · {m.job?.location || "Unspecified"}
                  </div>
                </div>
                <div className={`rounded-lg border px-3 py-1.5 text-sm font-bold ${scoreColorClass(m.overall_score)}`}>
                  {Math.round(m.overall_score)}% Overall
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-3 text-xs sm:grid-cols-3 lg:grid-cols-6">
                  {[
                    ["Skills", m.technical_skill_score],
                    ["Experience", m.experience_score],
                    ["Education", m.education_score],
                    ["Location", m.location_score],
                    ["Remote", m.remote_score],
                    ["Semantic", m.semantic_score],
                  ].map(([label, val]) => (
                    <div key={String(label)} className="rounded-md border border-border p-2.5">
                      <div className="text-muted-foreground">{label}</div>
                      <div className="mt-1 text-sm font-semibold">{Math.round(Number(val))}%</div>
                    </div>
                  ))}
                </div>
                <div className="grid gap-4 md:grid-cols-2">
                  <div>
                    <div className="mb-1.5 text-xs font-medium">Matching Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {m.matching_skills.map((s) => (
                        <Badge key={s} variant="success">{s}</Badge>
                      ))}
                    </div>
                  </div>
                  <div>
                    <div className="mb-1.5 text-xs font-medium">Missing Required Skills</div>
                    <div className="flex flex-wrap gap-1.5">
                      {m.missing_skills.length === 0 ? (
                        <span className="text-xs text-muted-foreground">None identified</span>
                      ) : (
                        m.missing_skills.map((s) => (
                          <Badge key={s} variant="warning">{s}</Badge>
                        ))
                      )}
                    </div>
                  </div>
                </div>
                {m.reasons.length > 0 && (
                  <div className="text-xs text-muted-foreground">
                    <span className="font-medium text-foreground">Score Rationale: </span>
                    {m.reasons.join(" ")}
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </DashboardShell>
  );
}
