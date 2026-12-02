import Link from "next/link";
import {
  ArrowRight,
  Bot,
  Briefcase,
  CheckCircle2,
  FileCheck2,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";

const FEATURES = [
  {
    icon: Briefcase,
    title: "Permitted Job Discovery",
    desc: "Aggregates normalized roles from Remotive, Arbeitnow, Greenhouse, Lever, and public RSS feeds with automatic deduplication.",
  },
  {
    icon: Target,
    title: "Hybrid AI Job Matching",
    desc: "Combines deterministic skill, experience, location, and remote scoring with pgvector + Gemini semantic analysis.",
  },
  {
    icon: FileCheck2,
    title: "Fact-Preserving Resume Tailoring",
    desc: "Optimizes ATS keywords and phrasing from your verified history—never fabricating skills or employment dates.",
  },
  {
    icon: ShieldCheck,
    title: "Human-Approved Applications",
    desc: "Playwright prepares permitted forms and previews every field. Nothing is ever submitted without your explicit approval.",
  },
  {
    icon: Bot,
    title: "Grounded AI Career Assistant",
    desc: "Ask questions about missing skills, matching roles, and application progress using your real profile and job data.",
  },
  {
    icon: Sparkles,
    title: "End-to-End Kanban Tracker",
    desc: "Track saved, prepared, submitted, interview, and offer stages with complete audit logs and follow-up reminders.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-card">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-2 font-semibold">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-primary-foreground">
              <Sparkles className="h-4 w-4" />
            </div>
            <span>CareerPilot AI</span>
          </div>
          <div className="flex items-center gap-3">
            <Link
              href="/auth"
              className="rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground"
            >
              Sign In
            </Link>
            <Link
              href="/auth?mode=register"
              className="inline-flex items-center rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
            >
              Get Started <ArrowRight className="ml-1.5 h-4 w-4" />
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-16 sm:px-6">
        <section className="mx-auto max-w-3xl text-center">
          <span className="inline-flex items-center rounded-full border border-primary/20 bg-primary/10 px-3 py-1 text-xs font-medium text-primary">
            Powered by Google Gemini, pgvector &amp; Playwright
          </span>
          <h1 className="mt-5 text-4xl font-bold tracking-tight sm:text-5xl">
            Your AI-Powered Job Search &amp; Application Agent
          </h1>
          <p className="mt-4 text-lg text-muted-foreground">
            Discover relevant jobs across permitted boards, score them with transparent hybrid matching, customize ATS-ready resumes and cover letters truthfully, and apply with explicit human-in-the-loop approval.
          </p>
          <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
            <Link
              href="/auth?mode=register"
              className="inline-flex items-center rounded-lg bg-primary px-6 py-3 text-sm font-semibold text-primary-foreground shadow-sm hover:bg-primary/90"
            >
              Create Free Account <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
            <Link
              href="/dashboard"
              className="inline-flex items-center rounded-lg border border-border bg-card px-6 py-3 text-sm font-semibold hover:bg-accent"
            >
              Open Dashboard
            </Link>
          </div>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-6 text-xs text-muted-foreground">
            <span className="inline-flex items-center gap-1">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Zero fabricated credentials
            </span>
            <span className="inline-flex items-center gap-1">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Prompt-injection hardened
            </span>
            <span className="inline-flex items-center gap-1">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" /> Explicit submit approval
            </span>
          </div>
        </section>

        <section className="mt-20 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="rounded-xl border border-border bg-card p-6 shadow-sm"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <Icon className="h-5 w-5" />
                </div>
                <h2 className="mt-4 font-semibold">{f.title}</h2>
                <p className="mt-2 text-sm text-muted-foreground">{f.desc}</p>
              </div>
            );
          })}
        </section>
      </main>
    </div>
  );
}
