"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Download, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { api, downloadWithAuth } from "@/services/api";
import type { CoverLetter, Job } from "@/types/api";

function CoverLettersInner() {
  const params = useSearchParams();
  const [letters, setLetters] = useState<CoverLetter[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState(params.get("jobId") || "");
  const [tone, setTone] = useState("professional");
  const [active, setActive] = useState<CoverLetter | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const [clList, jobRes] = await Promise.all([
      api.listCoverLetters(),
      api.searchJobs({ page: 1, page_size: 50 }),
    ]);
    setLetters(clList);
    setJobs(jobRes.items);
    if (!selectedJobId && jobRes.items.length > 0) setSelectedJobId(jobRes.items[0].id);
    if (clList.length > 0 && !active) {
      setActive(clList[0]);
      setEditTitle(clList[0].title);
      setEditContent(clList[0].content);
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleGenerate = async () => {
    if (!selectedJobId) return;
    setBusy(true);
    setMsg(null);
    try {
      const created = await api.generateCoverLetter({ job_id: selectedJobId, tone });
      setActive(created);
      setEditTitle(created.title);
      setEditContent(created.content);
      setMsg("Cover letter generated.");
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Generation failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <DashboardShell
      title="Cover Letter Generator"
      description="Generate, edit, regenerate, and export tailored cover letters grounded in your verified experience."
    >
      {msg && <div className="mb-4 rounded-lg border border-border bg-card p-3 text-sm">{msg}</div>}

      <Card className="mb-6">
        <CardContent className="flex flex-wrap items-end gap-4 p-5">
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
          <div className="w-44">
            <label className="mb-1 block text-xs font-medium">Tone</label>
            <select
              className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              value={tone}
              onChange={(e) => setTone(e.target.value)}
            >
              <option value="professional">Professional</option>
              <option value="enthusiastic">Enthusiastic</option>
              <option value="concise">Concise</option>
              <option value="executive">Executive</option>
            </select>
          </div>
          <Button onClick={handleGenerate} disabled={busy || !selectedJobId}>
            <Sparkles className="mr-1.5 h-4 w-4" />
            {busy ? "Generating..." : "Generate Cover Letter"}
          </Button>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Saved Cover Letters</CardTitle></CardHeader>
          <CardContent className="space-y-2">
            {letters.map((l) => (
              <div
                key={l.id}
                onClick={() => {
                  setActive(l);
                  setEditTitle(l.title);
                  setEditContent(l.content);
                }}
                className={`cursor-pointer rounded-lg border p-3 text-xs ${
                  active?.id === l.id ? "border-primary bg-primary/5" : "border-border"
                }`}
              >
                <div className="font-semibold">{l.title}</div>
                <div className="mt-1 text-muted-foreground">{l.company_name} · {l.tone}</div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <CardTitle>Editor &amp; Export</CardTitle>
            {active && (
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    const updated = await api.regenerateCoverLetter(active.id, tone);
                    setActive(updated);
                    setEditContent(updated.content);
                    setMsg("Cover letter regenerated.");
                  }}
                >
                  <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Regenerate
                </Button>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() =>
                    void downloadWithAuth(
                      api.exportCoverLetterUrl(active.id, "pdf"),
                      "cover_letter.pdf"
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
                      api.exportCoverLetterUrl(active.id, "docx"),
                      "cover_letter.docx"
                    )
                  }
                >
                  <Download className="mr-1.5 h-3.5 w-3.5" /> DOCX
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={async () => {
                    await api.deleteCoverLetter(active.id);
                    setActive(null);
                    setEditContent("");
                    await load();
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            {active ? (
              <>
                <Input value={editTitle} onChange={(e) => setEditTitle(e.target.value)} />
                <Textarea
                  className="min-h-[360px] text-sm leading-relaxed"
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                />
                <Button
                  onClick={async () => {
                    const updated = await api.updateCoverLetter(active.id, {
                      title: editTitle,
                      content: editContent,
                    });
                    setActive(updated);
                    setMsg("Changes saved.");
                    await load();
                  }}
                >
                  Save Edits
                </Button>
              </>
            ) : (
              <div className="py-12 text-center text-sm text-muted-foreground">
                Generate or select a cover letter to edit and export.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}

export default function CoverLettersPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm">Loading cover letters...</div>}>
      <CoverLettersInner />
    </Suspense>
  );
}
