"use client";

import React, { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge, Input, Textarea } from "@/components/ui/input";
import { api } from "@/services/api";
import type { FullCareerProfile } from "@/types/api";

export default function ProfilePage() {
  const [data, setData] = useState<FullCareerProfile | null>(null);
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  // Editable core fields
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [location, setLocation] = useState("");
  const [currentTitle, setCurrentTitle] = useState("");
  const [yearsExp, setYearsExp] = useState("0");
  const [workMode, setWorkMode] = useState<"remote" | "hybrid" | "onsite" | "flexible">("flexible");
  const [prefCountries, setPrefCountries] = useState("");
  const [prefLocations, setPrefLocations] = useState("");
  const [prefRoles, setPrefRoles] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [salaryMax, setSalaryMax] = useState("");
  const [noticeDays, setNoticeDays] = useState("");
  const [workAuth, setWorkAuth] = useState("");
  const [visaSponsorship, setVisaSponsorship] = useState(false);
  const [summary, setSummary] = useState("");

  // Quick-add subforms
  const [skillName, setSkillName] = useState("");
  const [skillCat, setSkillCat] = useState<"technical" | "soft">("technical");
  const [expCompany, setExpCompany] = useState("");
  const [expTitle, setExpTitle] = useState("");
  const [eduSchool, setEduSchool] = useState("");
  const [eduDegree, setEduDegree] = useState("");
  const [certName, setCertName] = useState("");
  const [projName, setProjName] = useState("");
  const [projDesc, setProjDesc] = useState("");

  const load = async () => {
    const res = await api.getFullProfile();
    setData(res);
    const p = res.profile;
    setFullName(p.full_name || "");
    setPhone(p.phone || "");
    setLocation(p.location || "");
    setCurrentTitle(p.current_job_title || "");
    setYearsExp(String(p.years_of_experience ?? 0));
    setWorkMode(p.work_mode_preference || "flexible");
    setPrefCountries((p.preferred_countries || []).join(", "));
    setPrefLocations((p.preferred_locations || []).join(", "));
    setPrefRoles((p.preferred_job_roles || []).join(", "));
    setSalaryMin(p.expected_salary_min ? String(p.expected_salary_min) : "");
    setSalaryMax(p.expected_salary_max ? String(p.expected_salary_max) : "");
    setNoticeDays(p.notice_period_days != null ? String(p.notice_period_days) : "");
    setWorkAuth(p.work_authorization || "");
    setVisaSponsorship(Boolean(p.requires_visa_sponsorship));
    setSummary(p.summary || "");
  };

  useEffect(() => {
    void load();
  }, []);

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatusMsg(null);
    try {
      await api.updateProfile({
        full_name: fullName,
        phone: phone || null,
        location: location || null,
        current_job_title: currentTitle || null,
        years_of_experience: Number(yearsExp) || 0,
        work_mode_preference: workMode,
        preferred_countries: prefCountries.split(",").map((s) => s.trim()).filter(Boolean),
        preferred_locations: prefLocations.split(",").map((s) => s.trim()).filter(Boolean),
        preferred_job_roles: prefRoles.split(",").map((s) => s.trim()).filter(Boolean),
        expected_salary_min: salaryMin ? Number(salaryMin) : null,
        expected_salary_max: salaryMax ? Number(salaryMax) : null,
        notice_period_days: noticeDays ? Number(noticeDays) : null,
        work_authorization: workAuth || null,
        requires_visa_sponsorship: visaSponsorship,
        summary: summary || null,
      });
      setStatusMsg("Career profile saved.");
      await load();
    } finally {
      setSaving(false);
    }
  };

  const handleAddSkill = async () => {
    if (!skillName.trim()) return;
    await api.addSkill({ name: skillName.trim(), category: skillCat });
    setSkillName("");
    await load();
  };

  const handleAddProject = async () => {
    if (!projName.trim() || !data) return;
    const next = [...(data.profile.projects || []), { name: projName.trim(), description: projDesc.trim(), technologies: [], highlights: [] }];
    await api.updateProfile({ projects: next });
    setProjName("");
    setProjDesc("");
    await load();
  };

  return (
    <DashboardShell
      title="Career Profile"
      description="Maintain your verified skills, work history, authorization, and target job preferences."
    >
      {statusMsg && (
        <div className="mb-4 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {statusMsg}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Personal &amp; Career Preferences</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={saveProfile} className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-medium">Full Name</label>
                <Input value={fullName} onChange={(e) => setFullName(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Phone</label>
                <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Current Job Title</label>
                <Input value={currentTitle} onChange={(e) => setCurrentTitle(e.target.value)} placeholder="Senior Python Engineer" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Years of Experience</label>
                <Input type="number" step="0.5" value={yearsExp} onChange={(e) => setYearsExp(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Current Location</label>
                <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Berlin, Germany" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Work Mode Preference</label>
                <select
                  className="flex h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
                  value={workMode}
                  onChange={(e) => setWorkMode(e.target.value as typeof workMode)}
                >
                  <option value="flexible">Flexible</option>
                  <option value="remote">Remote</option>
                  <option value="hybrid">Hybrid</option>
                  <option value="onsite">Onsite</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Preferred Countries (comma-separated)</label>
                <Input value={prefCountries} onChange={(e) => setPrefCountries(e.target.value)} placeholder="Germany, United Kingdom, Canada" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Preferred Locations</label>
                <Input value={prefLocations} onChange={(e) => setPrefLocations(e.target.value)} placeholder="Berlin, Remote" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Preferred Roles</label>
                <Input value={prefRoles} onChange={(e) => setPrefRoles(e.target.value)} placeholder="Backend Engineer, AI Engineer" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Notice Period (Days)</label>
                <Input type="number" value={noticeDays} onChange={(e) => setNoticeDays(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Expected Salary Min</label>
                <Input type="number" value={salaryMin} onChange={(e) => setSalaryMin(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Expected Salary Max</label>
                <Input type="number" value={salaryMax} onChange={(e) => setSalaryMax(e.target.value)} />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium">Work Authorization</label>
                <Input value={workAuth} onChange={(e) => setWorkAuth(e.target.value)} placeholder="EU Blue Card / US Citizen" />
              </div>
              <div className="flex items-center gap-2 pt-5">
                <input
                  id="visa"
                  type="checkbox"
                  checked={visaSponsorship}
                  onChange={(e) => setVisaSponsorship(e.target.checked)}
                />
                <label htmlFor="visa" className="text-sm">Requires Visa Sponsorship</label>
              </div>
              <div className="sm:col-span-2">
                <label className="mb-1 block text-xs font-medium">Professional Summary</label>
                <Textarea value={summary} onChange={(e) => setSummary(e.target.value)} />
              </div>
              <div className="sm:col-span-2">
                <Button type="submit" disabled={saving}>
                  {saving ? "Saving..." : "Save Career Profile"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>

        {/* Skills & Projects */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Skills</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex gap-2">
                <Input
                  placeholder="Add skill (e.g. Python)"
                  value={skillName}
                  onChange={(e) => setSkillName(e.target.value)}
                />
                <select
                  className="rounded-md border border-input bg-background px-2 text-xs"
                  value={skillCat}
                  onChange={(e) => setSkillCat(e.target.value as "technical" | "soft")}
                >
                  <option value="technical">Tech</option>
                  <option value="soft">Soft</option>
                </select>
                <Button size="sm" type="button" onClick={handleAddSkill}>
                  <Plus className="h-4 w-4" />
                </Button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(data?.skills || []).map((s) => (
                  <Badge key={s.id} variant={s.category === "soft" ? "secondary" : "default"} className="gap-1">
                    {s.name}
                    <button
                      type="button"
                      onClick={async () => {
                        await api.deleteSkill(s.id);
                        await load();
                      }}
                    >
                      ×
                    </button>
                  </Badge>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Projects</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input placeholder="Project Name" value={projName} onChange={(e) => setProjName(e.target.value)} />
              <Textarea placeholder="Short description" value={projDesc} onChange={(e) => setProjDesc(e.target.value)} />
              <Button size="sm" type="button" onClick={handleAddProject}>
                Add Project
              </Button>
              <div className="space-y-2">
                {(data?.profile.projects || []).map((proj, idx) => (
                  <div key={idx} className="rounded-md border border-border p-2.5 text-xs">
                    <div className="font-semibold">{proj.name}</div>
                    {proj.description && <p className="mt-1 text-muted-foreground">{proj.description}</p>}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Work Experience, Education, Certifications */}
      <div className="mt-6 grid gap-6 lg:grid-cols-3">
        <Card>
          <CardHeader><CardTitle>Work Experience</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="flex gap-2">
              <Input placeholder="Company" value={expCompany} onChange={(e) => setExpCompany(e.target.value)} />
              <Input placeholder="Title" value={expTitle} onChange={(e) => setExpTitle(e.target.value)} />
              <Button
                size="sm"
                type="button"
                onClick={async () => {
                  if (!expCompany || !expTitle) return;
                  await api.addExperience({
                    company_name: expCompany,
                    job_title: expTitle,
                    is_current: false,
                    achievements: [],
                    technologies: [],
                  });
                  setExpCompany("");
                  setExpTitle("");
                  await load();
                }}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </div>
            {(data?.work_experiences || []).map((exp) => (
              <div key={exp.id} className="flex items-start justify-between rounded-md border border-border p-2.5 text-xs">
                <div>
                  <div className="font-semibold">{exp.job_title}</div>
                  <div className="text-muted-foreground">{exp.company_name}</div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.deleteExperience(exp.id);
                    await load();
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
                </button>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Education</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="flex gap-2">
              <Input placeholder="Institution" value={eduSchool} onChange={(e) => setEduSchool(e.target.value)} />
              <Input placeholder="Degree" value={eduDegree} onChange={(e) => setEduDegree(e.target.value)} />
              <Button
                size="sm"
                type="button"
                onClick={async () => {
                  if (!eduSchool || !eduDegree) return;
                  await api.addEducation({ institution: eduSchool, degree: eduDegree });
                  setEduSchool("");
                  setEduDegree("");
                  await load();
                }}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </div>
            {(data?.education || []).map((ed) => (
              <div key={ed.id} className="flex items-start justify-between rounded-md border border-border p-2.5 text-xs">
                <div>
                  <div className="font-semibold">{ed.degree}</div>
                  <div className="text-muted-foreground">{ed.institution}</div>
                </div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.deleteEducation(ed.id);
                    await load();
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
                </button>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Certifications</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="flex gap-2">
              <Input placeholder="Certification Name" value={certName} onChange={(e) => setCertName(e.target.value)} />
              <Button
                size="sm"
                type="button"
                onClick={async () => {
                  if (!certName) return;
                  await api.addCertification({ name: certName });
                  setCertName("");
                  await load();
                }}
              >
                <Plus className="h-4 w-4" />
              </Button>
            </div>
            {(data?.certifications || []).map((c) => (
              <div key={c.id} className="flex items-start justify-between rounded-md border border-border p-2.5 text-xs">
                <div className="font-semibold">{c.name}</div>
                <button
                  type="button"
                  onClick={async () => {
                    await api.deleteCertification(c.id);
                    await load();
                  }}
                >
                  <Trash2 className="h-3.5 w-3.5 text-muted-foreground hover:text-destructive" />
                </button>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </DashboardShell>
  );
}
