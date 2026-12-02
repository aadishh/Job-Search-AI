"use client";

import React, { useEffect, useState } from "react";
import { RefreshCw, Trash2, Upload } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Input, Textarea } from "@/components/ui/input";
import { api } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Resume } from "@/types/api";

export default function ResumesPage() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selected, setSelected] = useState<Resume | null>(null);
  const [editedJson, setEditedJson] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    const list = await api.listResumes();
    setResumes(list);
    if (list.length > 0 && !selected) {
      setSelected(list[0]);
      setEditedJson(JSON.stringify(list[0].parsed_data, null, 2));
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setMsg(null);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (title.trim()) fd.append("title", title.trim());
      fd.append("is_primary", "true");
      const created = await api.uploadResume(fd);
      setFile(null);
      setTitle("");
      setSelected(created);
      setEditedJson(JSON.stringify(created.parsed_data, null, 2));
      setMsg("Resume uploaded and processed.");
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const handleSaveParsed = async () => {
    if (!selected) return;
    try {
      const parsed = JSON.parse(editedJson);
      const updated = await api.updateResume(selected.id, { parsed_data: parsed });
      setSelected(updated);
      setMsg("Parsed resume data saved.");
      await load();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Invalid JSON");
    }
  };

  return (
    <DashboardShell
      title="Resume Management"
      description="Upload PDF or DOCX resumes, parse with Gemini, edit structured JSON, and manage versions."
    >
      {msg && (
        <div className="mb-4 rounded-lg border border-border bg-card p-3 text-sm">{msg}</div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Upload Resume</CardTitle>
              <CardDescription>Supports PDF and DOCX up to 10 MB</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleUpload} className="space-y-3">
                <Input
                  placeholder="Resume version title (optional)"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                />
                <Input
                  type="file"
                  accept=".pdf,.docx"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                />
                <Button type="submit" disabled={!file || uploading} className="w-full">
                  <Upload className="mr-2 h-4 w-4" />
                  {uploading ? "Uploading & Parsing..." : "Upload & Parse"}
                </Button>
              </form>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Your Resumes</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2">
              {resumes.length === 0 && (
                <p className="text-xs text-muted-foreground">No resumes uploaded yet.</p>
              )}
              {resumes.map((r) => (
                <div
                  key={r.id}
                  onClick={() => {
                    setSelected(r);
                    setEditedJson(JSON.stringify(r.parsed_data, null, 2));
                  }}
                  className={`cursor-pointer rounded-lg border p-3 text-sm transition-colors ${
                    selected?.id === r.id ? "border-primary bg-primary/5" : "border-border"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-medium">{r.title}</span>
                    {r.is_primary && <Badge variant="success">Primary</Badge>}
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground">
                    {r.file_type.toUpperCase()} · {r.parse_status} · {formatDate(r.created_at)}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>

        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>{selected ? selected.title : "Resume Inspector"}</CardTitle>
              <CardDescription>
                Review and edit extracted structured JSON without altering your original file
              </CardDescription>
            </div>
            {selected && (
              <div className="flex flex-wrap gap-2">
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    const updated = await api.reparseResume(selected.id);
                    setSelected(updated);
                    setEditedJson(JSON.stringify(updated.parsed_data, null, 2));
                    setMsg("Re-parsed via Gemini.");
                  }}
                >
                  <RefreshCw className="mr-1.5 h-3.5 w-3.5" /> Re-parse
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={async () => {
                    const res = await api.syncResumeToProfile(selected.id);
                    setMsg(`Synced to Career Profile (+${res.added_skills} skills).`);
                  }}
                >
                  Sync to Profile
                </Button>
                <Button
                  size="sm"
                  variant="destructive"
                  onClick={async () => {
                    await api.deleteResume(selected.id);
                    setSelected(null);
                    setEditedJson("");
                    await load();
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-4">
            {selected ? (
              <>
                <div>
                  <label className="mb-1 block text-xs font-medium">
                    Structured Parsed Data (Editable JSON)
                  </label>
                  <Textarea
                    className="min-h-[360px] font-mono text-xs"
                    value={editedJson}
                    onChange={(e) => setEditedJson(e.target.value)}
                  />
                </div>
                <Button onClick={handleSaveParsed}>Save Parsed Changes</Button>
              </>
            ) : (
              <div className="py-12 text-center text-sm text-muted-foreground">
                Select or upload a resume to inspect its parsed content.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}
