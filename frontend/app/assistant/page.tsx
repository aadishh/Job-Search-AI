"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Bot, Send } from "lucide-react";
import { DashboardShell } from "@/components/layout/DashboardShell";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/services/api";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  actions?: string[];
  jobIds?: string[];
}

const SUGGESTIONS = [
  "Show my highest-matching jobs",
  "Summarize my application progress",
  "Which skills am I missing for my top matched roles?",
  "Find remote Python developer jobs in Germany",
];

export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Ask me about your matched jobs, missing skills, resume alignment, or application pipeline.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const send = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setInput("");
    setLoading(true);
    try {
      const res = await api.chatAssistant({ message: trimmed });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          actions: res.suggested_actions,
          jobIds: res.referenced_job_ids,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: err instanceof Error ? err.message : "Assistant request failed.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <DashboardShell
      title="AI Career Assistant"
      description="Conversational guidance grounded strictly in your authenticated career profile, matches, and tracked jobs."
    >
      <div className="mb-4 flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <Button
            key={s}
            size="sm"
            variant="outline"
            onClick={() => void send(s)}
            disabled={loading}
          >
            {s}
          </Button>
        ))}
      </div>

      <Card className="flex h-[560px] flex-col">
        <CardContent className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-2xl rounded-xl px-4 py-3 text-sm ${
                  m.role === "user"
                    ? "bg-primary text-primary-foreground"
                    : "border border-border bg-muted/50"
                }`}
              >
                {m.role === "assistant" && (
                  <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-primary">
                    <Bot className="h-3.5 w-3.5" /> CareerPilot AI
                  </div>
                )}
                <p className="whitespace-pre-line">{m.text}</p>
                {m.actions && m.actions.length > 0 && (
                  <ul className="mt-2 list-disc pl-4 text-xs text-muted-foreground">
                    {m.actions.map((a, idx) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                )}
                {m.jobIds && m.jobIds.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-2">
                    {m.jobIds.map((jid) => (
                      <Link
                        key={jid}
                        href={`/jobs/${jid}`}
                        className="text-xs font-medium text-primary underline"
                      >
                        View Job {jid.slice(0, 8)}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}
        </CardContent>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(input);
          }}
          className="flex gap-2 border-t border-border p-4"
        >
          <Input
            placeholder="Ask about your matches, missing skills, or application progress..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            disabled={loading}
          />
          <Button type="submit" disabled={loading || !input.trim()}>
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </Card>
    </DashboardShell>
  );
}
