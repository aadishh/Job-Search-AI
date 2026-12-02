"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bookmark, RefreshCw, Search } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Input } from "@/components/ui/input";
import { api } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Job } from "@/types/api";

export default function JobSearchPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [pages, setPages] = useState(1);
  const [query, setQuery] = useState("");
  const [country, setCountry] = useState("");
  const [location, setLocation] = useState("");
  const [remoteOnly, setRemoteOnly] = useState(false);
  const [techStack, setTechStack] = useState("");
  const [source, setSource] = useState("");
  const [discovering, setDiscovering] = useState(false);
  const [discoverBanner, setDiscoverBanner] = useState<string | null>(null);

  const loadJobs = async (targetPage = page) => {
    const res = await api.searchJobs({
      query,
      country,
      location,
      remote_only: remoteOnly,
      tech_stack: techStack,
      source,
      page: targetPage,
      page_size: 12,
    });
    setJobs(res.items);
    setTotal(res.total);
    setPages(res.pages);
    setPage(res.page);
  };

  useEffect(() => {
    void loadJobs(1);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleDiscover = async () => {
    setDiscovering(true);
    setDiscoverBanner(null);
    try {
      const res = await api.discoverJobs({
        query,
        country: country || undefined,
        location: location || undefined,
        remote_only: remoteOnly,
        sources: ["remotive", "arbeitnow", "greenhouse", "lever", "rss"],
        limit_per_source: 25,
      });
      setDiscoverBanner(
        `Discovered ${res.fetched_count} jobs (${res.created_count} new, ${res.duplicate_count} duplicates skipped).`
      );
      await loadJobs(1);
    } catch (err) {
      setDiscoverBanner(err instanceof Error ? err.message : "Discovery failed");
    } finally {
      setDiscovering(false);
    }
  };

  return (
    <DashboardShell
      title="Job Search & Discovery"
      description="Discover normalized jobs from permitted APIs and filter by role, location, remote eligibility, and stack."
      actions={
        <Button onClick={handleDiscover} disabled={discovering} size="sm">
          <RefreshCw className={`mr-1.5 h-3.5 w-3.5 ${discovering ? "animate-spin" : ""}`} />
          {discovering ? "Discovering..." : "Run Discovery"}
        </Button>
      }
    >
      {discoverBanner && (
        <div className="mb-4 rounded-lg border border-primary/20 bg-primary/5 p-3 text-sm">
          {discoverBanner}
        </div>
      )}

      <Card className="mb-6">
        <CardHeader>
          <CardTitle>Search Filters</CardTitle>
        </CardHeader>
        <CardContent>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void loadJobs(1);
            }}
            className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6"
          >
            <Input
              placeholder="Title or keyword (e.g. Python)"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Input
              placeholder="Country (e.g. Germany)"
              value={country}
              onChange={(e) => setCountry(e.target.value)}
            />
            <Input
              placeholder="City / Location"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
            />
            <Input
              placeholder="Tech stack (e.g. fastapi,react)"
              value={techStack}
              onChange={(e) => setTechStack(e.target.value)}
            />
            <select
              className="flex h-9 rounded-md border border-input bg-background px-3 text-sm"
              value={source}
              onChange={(e) => setSource(e.target.value)}
            >
              <option value="">All Sources</option>
              <option value="remotive">Remotive</option>
              <option value="arbeitnow">Arbeitnow</option>
              <option value="greenhouse">Greenhouse</option>
              <option value="lever">Lever</option>
              <option value="rss">RSS Feeds</option>
            </select>
            <div className="flex items-center gap-3">
              <label className="flex items-center gap-1.5 text-xs font-medium">
                <input
                  type="checkbox"
                  checked={remoteOnly}
                  onChange={(e) => setRemoteOnly(e.target.checked)}
                />
                Remote
              </label>
              <Button type="submit" size="sm" className="ml-auto">
                <Search className="mr-1.5 h-3.5 w-3.5" /> Filter
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="mb-3 text-xs text-muted-foreground">
        Showing {jobs.length} of {total} jobs (Page {page} of {pages})
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {jobs.map((job) => (
          <Card key={job.id} className="flex flex-col justify-between">
            <CardContent className="p-5">
              <div className="flex items-start justify-between gap-2">
                <Badge variant="secondary">{job.source}</Badge>
                {job.remote_eligible && <Badge variant="success">Remote</Badge>}
              </div>
              <Link
                href={`/jobs/${job.id}`}
                className="mt-3 block text-base font-semibold hover:text-primary"
              >
                {job.title}
              </Link>
              <div className="mt-1 text-xs text-muted-foreground">
                {job.company_name} · {job.location || "Location unspecified"}
              </div>
              <p className="mt-3 line-clamp-3 text-xs text-muted-foreground">
                {job.description}
              </p>
              <div className="mt-3 flex flex-wrap gap-1">
                {job.skills.slice(0, 5).map((s) => (
                  <Badge key={`${s.name}-${s.requirement_type}`} variant="outline">
                    {s.name}
                  </Badge>
                ))}
              </div>
            </CardContent>
            <div className="flex items-center justify-between border-t border-border px-5 py-3 text-xs">
              <span className="text-muted-foreground">
                Posted {formatDate(job.posted_at || job.discovered_at)}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={async () => {
                    await api.saveJob(job.id, "saved");
                    setDiscoverBanner(`Saved "${job.title}".`);
                  }}
                >
                  <Bookmark className="h-3.5 w-3.5" />
                </Button>
                <Link href={`/jobs/${job.id}`}>
                  <Button size="sm" variant="outline">
                    Details
                  </Button>
                </Link>
              </div>
            </div>
          </Card>
        ))}
      </div>

      {pages > 1 && (
        <div className="mt-6 flex items-center justify-center gap-2">
          <Button
            size="sm"
            variant="outline"
            disabled={page <= 1}
            onClick={() => void loadJobs(page - 1)}
          >
            Previous
          </Button>
          <span className="text-xs text-muted-foreground">
            Page {page} / {pages}
          </span>
          <Button
            size="sm"
            variant="outline"
            disabled={page >= pages}
            onClick={() => void loadJobs(page + 1)}
          >
            Next
          </Button>
        </div>
      )}
    </DashboardShell>
  );
}
