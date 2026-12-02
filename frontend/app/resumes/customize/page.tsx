"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Download, Sparkles } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/input";
import { api, downloadWithAuth } from "@/services/api";
import type { Job, Resume, ResumeVersion } from "@/types/api";

function CustomizeInner() {
  const params = useSearchParams();
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedResumeId, setSelectedResumeId] = useState("");
  const [selectedJobId, setSelectedJobId] = useState(params.get("jobId") || "");
  const [versions, setVersions] = useState<ResumeVersion[]>([]);
  const [activeVersion, setActiveVersion] = useState<ResumeVersion | null>(null);
  const [addedKeywords, setAddedKeywords] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.listResumes(), api.searchJobs({ page: 1, page_size: 50 })]).then(
      ([rList, jList]) => {
        setResumes(rList);
        setJobs(jList.items);
        if (rList.length > 0) setSelectedResumeId(rList[0].id);
        if (!selectedJobId && jList.items.length > 0) {
          setSelectedJobId(jList.items[0].id);
        }
      }
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!selectedResumeId) return;
    api.listResumeVersions(selectedResumeId).then((vList) => {
      setVersions(vList);
      if (vList.length > 0) setActiveVersion(vList[0]);
    });
  }, [selectedResumeId]);

  const handleCustomize = async () => {
    if (!selectedResumeId || !selectedJobId) return;
    setBusy(true);
    setMsg(null);
    try {
      const created = await api.customizeResume(selectedResumeId, {
        job_id: selectedJobId,
      });
      const vList = await api.listResumeVersions(selectedResumeId);
      setVersions(vList);
      setActiveVersion(created);
      const cmp = await api.compareResumeVersion(created.id);
      setAddedKeywords(cmp.added_keywords);
      setMsg("Generated fact-preserving ATS resume version.");
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Customization failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardShell
      title="AI Resume Customization"
      description="Optimize existing truthful experience for target job ATS keywords while keeping your original resume unchanged."
    >
      {msg && <div className="mb-4 rounded-lg border border-border bg-card p-3 text-sm">{msg}</div>}

      <Card className="mb-6">
        <CardContent className="flex flex-wrap items-end gap-4 p-5">
          <div className="min-w-[220px] flex-1">
            <label className="mb-1 block text-xs font-medium">Base Resume</label>
            <select
              className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={selectedResumeId}
              onChange={(e) => setSelectedResumeId(e.target.value)}
            >
              {resumes.map((r) => (
                <option key={r.id} value={r.id}>{r.title}</option>
              ))}
            </select>
          </div>
          <div className="min-w-[240px] flex-1">
            <label className="mb-1 block text-xs font-medium">Target Job</label>
            <select
              className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
            >
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title} — {j.company_name}
                </option>
              ))}
            </select>
          </div>
          <Button onClick={handleCustomize} disabled={busy || !selectedResumeId || !selectedJobId}>
            <Sparkles className="mr-1.5 h-4 w-4" />
            {busy ? "Customizing..." : "Generate Tailored Version"}
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>Version History</CardTitle>
            <CardDescription>Original v1 stays immutable</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2">
            {versions.map((v) => (
              <div
                key={v.id}
                onClick={async () => {
                  setActiveVersion(v);
                  const cmp = await api.compareResumeVersion(v.id);
                  setAddedKeywords(cmp.added_keywords);
                }}
                className={`cursor-pointer rounded-lg border p-3 text-xs ${
                  activeVersion?.id === v.id ? "border-primary bg-primary/5" : "border-border"
                }`}
              >
                <div className="font-semibold">{v.title}</div>
                <div className="mt-1 text-muted-foreground">
                  v{v.version_number} · {v.is_customized ? "Tailored" : "Original"}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>{activeVersion?.title || "Version Preview"}</CardTitle>
              {activeVersion?.customization_notes && (
                <CardDescription>{activeVersion.customization_notes}</CardDescription>
              )}
            </div>
            {activeVersion && (
              <div className="flex gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void downloadWithAuth(
                      api.exportResumeUrl(activeVersion.id, "pdf"),
                      `resume_v${activeVersion.version_number}.pdf`
                    )
                  }
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" /> PDF
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void downloadWithAuth(
                      api.exportResumeUrl(activeVersion.id, "docx"),
                      `resume_v${activeVersion.version_number}.docx`
                    )
                  }
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" /> DOCX
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {addedKeywords.length > 0 && (
              <div>
                <div className="mb-1 text-xs font-medium">ATS Keywords Emphasized</div>
                <div className="flex flex-wrap gap-1.5">
                  {addedKeywords.map((kw) => (
                    <Badge key={kw} variant="success">{kw}</Badge>
                  ))}
                </div>
              </div>
            )}
            <pre className="max-h-[480px] overflow-auto whitespace-pre-wrap rounded-lg border border-border bg-muted/40 p-4 text-xs leading-relaxed">
              {activeVersion?.rendered_markdown || "Select or generate a resume version."}
            </pre>
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}

export default function ResumeCustomizePage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm">Loading customizer...</div>}>
      <CustomizeInner />
    </Suspense>
  );
}
