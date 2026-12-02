"use client";

import React, { useEffect, useState } from "react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/services/api";

export default function SettingsPage() {
  const [minThreshold, setMinThreshold] = useState("60");
  const [reminderDays, setReminderDays] = useState("5");
  const [keywords, setKeywords] = useState("");
  const [greenhouseBoards, setGreenhouseBoards] = useState("");
  const [leverSites, setLeverSites] = useState("");
  const [rssFeeds, setRssFeeds] = useState("");
  const [autoAnalyze, setAutoAnalyze] = useState(true);
  const [autoMatch, setAutoMatch] = useState(true);
  const [emailNotifs, setEmailNotifs] = useState(true);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    api.getPreferences().then((p) => {
      setMinThreshold(String(p.min_match_threshold));
      setReminderDays(String(p.reminder_days_before_followup));
      setKeywords((p.target_keywords || []).join(", "));
      setGreenhouseBoards((p.greenhouse_boards || []).join(", "));
      setLeverSites((p.lever_sites || []).join(", "));
      setRssFeeds((p.rss_feeds || []).join(", "));
      setAutoAnalyze(p.auto_analyze_jobs);
      setAutoMatch(p.auto_match_jobs);
      setEmailNotifs(p.email_notifications);
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    await api.updatePreferences({
      min_match_threshold: Number(minThreshold) || 60,
      reminder_days_before_followup: Number(reminderDays) || 5,
      target_keywords: keywords.split(",").map((s) => s.trim()).filter(Boolean),
      greenhouse_boards: greenhouseBoards.split(",").map((s) => s.trim()).filter(Boolean),
      lever_sites: leverSites.split(",").map((s) => s.trim()).filter(Boolean),
      rss_feeds: rssFeeds.split(",").map((s) => s.trim()).filter(Boolean),
      auto_analyze_jobs: autoAnalyze,
      auto_match_jobs: autoMatch,
      email_notifications: emailNotifs,
    });
    setMsg("Preferences saved.");
  };

  return (
    <DashboardShell
      title="Settings"
      description="Configure AI matching thresholds, permitted discovery boards, and automation preferences."
    >
      {msg && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {msg}
        </div>
      )}

      <Card className="max-w-3xl">
        <CardHeader>
          <CardTitle>Matching &amp; Discovery Configuration</CardTitle>
          <CardDescription>
            Customize how background discovery and AI job matching operate for your account.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium">
                  Minimum Match Threshold (%)
                </label>
                <Input
                  type="number"
                  min={0}
                  max={100}
                  value={minThreshold}
                  onChange={(e) => setMinThreshold(e.target.value)}
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">
                  Follow-up Reminder Days
                </label>
                <Input
                  type="number"
                  min={1}
                  max={90}
                  value={reminderDays}
                  onChange={(e) => setReminderDays(e.target.value)}
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">
                Target Search Keywords (comma-separated)
              </label>
              <Input
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
                placeholder="python, fastapi, ai engineer"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">
                Greenhouse Board Tokens (comma-separated)
              </label>
              <Input
                value={greenhouseBoards}
                onChange={(e) => setGreenhouseBoards(e.target.value)}
                placeholder="example-company, another-board"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">
                Lever Company Sites (comma-separated)
              </label>
              <Input
                value={leverSites}
                onChange={(e) => setLeverSites(e.target.value)}
                placeholder="example-site"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium">
                Permitted Career RSS Feed URLs (comma-separated)
              </label>
              <Input
                value={rssFeeds}
                onChange={(e) => setRssFeeds(e.target.value)}
                placeholder="https://company.example/jobs.rss"
              />
            </div>
            <div className="space-y-2 pt-2 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={autoAnalyze}
                  onChange={(e) => setAutoAnalyze(e.target.checked)}
                />
                Automatically analyze newly discovered job descriptions
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={autoMatch}
                  onChange={(e) => setAutoMatch(e.target.checked)}
                />
                Automatically score new jobs against primary resume
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={emailNotifs}
                  onChange={(e) => setEmailNotifs(e.target.checked)}
                />
                Enable follow-up reminder events
              </label>
            </div>
            <Button type="submit">Save Settings</Button>
          </form>
        </CardContent>
      </Card>
    </DashboardShell>
  );
}
