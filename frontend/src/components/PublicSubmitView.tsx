import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Copy,
  Globe2,
  Send,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { PublicTicketResponse, submitPublicTicket } from "../api";
import {
  LANGUAGE_META,
  QUEUE_META,
  URGENCY_META,
  formatSlaMinutes,
} from "../lib/format";

interface PublicSubmitViewProps {
  onOpenTicketInInbox: (ticketNumber: string) => void;
}

const PRESETS = [
  {
    id: "en-sec",
    label: "English · Ransomware",
    name: "Daniel Brooks",
    email: "daniel.brooks@northstar.in",
    subject: "URGENT: Ransomware encrypted our finance server",
    body: "Active ransomware attack detected on srv-fin-01. All PDF and XLSX files are encrypted and a ransom note demands Bitcoin. Please contain immediately.",
  },
  {
    id: "hi-bill",
    label: "हिन्दी · Billing",
    name: "पूजा वर्मा",
    email: "pooja.verma@induscloud.in",
    subject: "इनवॉइस INV-2026-4402 के लिए दो बार पैसे कट गए",
    body: "मेरे कार्ड से एक ही बिल के लिए ₹4,999 दो बार कट गए हैं। कृपया अतिरिक्त भुगतान का रिफंड तुरंत शुरू करें।",
  },
  {
    id: "hinglish-acc",
    label: "Hinglish · Account",
    name: "Rohit Sharma",
    email: "rohit.sharma@pixelcraft.in",
    subject: "Mera account hacked ho gaya hai — password reset nahi ho raha",
    body: "Kisi ne mera admin account hack kar liya hai aur OTP nahi aa raha. Bahut zaruri hai, turant lock kijiye!",
  },
  {
    id: "bn-sec",
    label: "বাংলা · Security",
    name: "অনির্বাণ ব্যানার্জি",
    email: "anirban.b@bengaltech.co.in",
    subject: "জরুরি: র‍্যানসমওয়্যার সার্ভার ফাইল এনক্রিপ্ট করেছে",
    body: "আমাদের অফিস সার্ভারে র‍্যানসমওয়্যার আক্রমণ হয়েছে এবং মুক্তিপণ দাবি করা হচ্ছে। অবিলম্বে নিরাপত্তা দলের সাহায্য চাই।",
  },
  {
    id: "banglish-tech",
    label: "Banglish · Technical",
    name: "Sraboni Chatterjee",
    email: "sraboni.c@bengaltech.co.in",
    subject: "Server down: /api/v2/webhooks e 502 error dicche",
    body: "Amar dashboard load hocche na ar API baar baar 502 error dicche. Khub shomossha hocche, doya kore taratari dekhun.",
  },
];

export function PublicSubmitView({ onOpenTicketInInbox }: PublicSubmitViewProps) {
  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [result, setResult] = useState<PublicTicketResponse | null>(null);
  const [copied, setCopied] = useState(false);

  const queryClient = useQueryClient();

  const mutation = useMutation({
    mutationFn: submitPublicTicket,
    onSuccess: (data) => {
      setResult(data);
      queryClient.invalidateQueries({ queryKey: ["tickets"] });
      queryClient.invalidateQueries({ queryKey: ["queues"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    mutation.mutate({
      customer_name: customerName,
      customer_email: customerEmail,
      subject,
      body,
    });
  };

  const applyPreset = (preset: (typeof PRESETS)[number]) => {
    setCustomerName(preset.name);
    setCustomerEmail(preset.email);
    setSubject(preset.subject);
    setBody(preset.body);
    setResult(null);
    mutation.reset();
  };

  const copyTicketNumber = async () => {
    if (!result) return;
    await navigator.clipboard.writeText(result.ticket_number);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-5">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-blue-700">
              <Globe2 className="h-3.5 w-3.5" />
              English · हिन्दी · Hinglish · বাংলা · Banglish
            </div>
            <h1 className="mt-2 text-xl font-semibold tracking-tight text-slate-900">
              Submit a Support Request
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Write in any supported language or romanised script. We auto-detect
              language, classify urgency, assign a queue, and issue your ticket number
              immediately.
            </p>
          </div>
        </div>

        <div className="mt-5">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-500">
            <Sparkles className="h-3.5 w-3.5 text-amber-500" />
            Quick-fill multilingual test examples:
          </div>
          <div className="flex flex-wrap gap-2">
            {PRESETS.map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => applyPreset(preset)}
                className="indic-text rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
              >
                {preset.label}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="customer-name"
                className="mb-1.5 block text-xs font-semibold text-slate-700"
              >
                Full Name
              </label>
              <input
                id="customer-name"
                type="text"
                required
                minLength={2}
                value={customerName}
                onChange={(e) => setCustomerName(e.target.value)}
                placeholder="e.g. Anirban Banerjee / पूजा वर्मा"
                className="indic-text w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>

            <div>
              <label
                htmlFor="customer-email"
                className="mb-1.5 block text-xs font-semibold text-slate-700"
              >
                Email Address
              </label>
              <input
                id="customer-email"
                type="email"
                required
                value={customerEmail}
                onChange={(e) => setCustomerEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
              />
            </div>
          </div>

          <div>
            <label
              htmlFor="ticket-subject"
              className="mb-1.5 block text-xs font-semibold text-slate-700"
            >
              Subject
            </label>
            <input
              id="ticket-subject"
              type="text"
              required
              minLength={3}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Briefly describe your issue in any supported language..."
              className="indic-text w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          <div>
            <label
              htmlFor="ticket-body"
              className="mb-1.5 block text-xs font-semibold text-slate-700"
            >
              Details
            </label>
            <textarea
              id="ticket-body"
              required
              minLength={5}
              rows={5}
              value={body}
              onChange={(e) => setBody(e.target.value)}
              placeholder="Include invoice numbers, error codes, affected accounts, or any security alert details..."
              className="indic-text w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>

          {mutation.isError && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {(mutation.error as Error).message}
            </div>
          )}

          <div className="flex items-center justify-between pt-1">
            <span className="text-xs text-slate-400">
              Protected by rate limiting · instant queue routing
            </span>
            <button
              type="submit"
              disabled={mutation.isPending}
              className="inline-flex items-center gap-2 rounded-lg bg-blue-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-800 disabled:opacity-60"
            >
              <Send className="h-4 w-4" />
              {mutation.isPending ? "Submitting..." : "Submit Ticket"}
            </button>
          </div>
        </form>
      </div>

      {result && (
        <div
          className={`rounded-2xl border p-6 shadow-sm ${
            result.ticket.queue.name === "security" &&
            result.ticket.urgency === "urgent"
              ? "border-red-300 bg-red-50/70"
              : "border-emerald-200 bg-emerald-50/70"
          }`}
        >
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                {result.ticket.queue.name === "security" &&
                result.ticket.urgency === "urgent" ? (
                  <ShieldAlert className="h-5 w-5 text-red-600" />
                ) : (
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                )}
                Ticket Created & Routed
              </div>
              <div className="flex flex-wrap items-center gap-2.5 pt-1">
                <span className="rounded-lg border border-slate-300 bg-white px-3 py-1 font-mono text-xl font-bold tracking-tight text-slate-900 shadow-sm">
                  {result.ticket_number}
                </span>
                <button
                  type="button"
                  onClick={copyTicketNumber}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                >
                  {copied ? (
                    <>
                      <Check className="h-3.5 w-3.5 text-emerald-600" />
                      Copied
                    </>
                  ) : (
                    <>
                      <Copy className="h-3.5 w-3.5" />
                      Copy ID
                    </>
                  )}
                </button>
              </div>
            </div>

            <button
              type="button"
              onClick={() => onOpenTicketInInbox(result.ticket_number)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              View in Queue Inbox
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-5 grid gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-white bg-white/90 p-3">
              <div className="text-[11px] font-medium uppercase text-slate-400">
                Assigned Queue
              </div>
              <div className="mt-1 flex items-center gap-1.5">
                <span
                  className={`rounded border px-2 py-0.5 text-xs font-semibold ${
                    QUEUE_META[result.ticket.queue.name]?.badgeClass || ""
                  }`}
                >
                  {QUEUE_META[result.ticket.queue.name]?.label ||
                    result.ticket.queue.name}
                </span>
              </div>
              <div className="mt-1 text-[11px] text-slate-500">
                {formatSlaMinutes(result.ticket.queue.sla_minutes)}
              </div>
            </div>

            <div className="rounded-xl border border-white bg-white/90 p-3">
              <div className="text-[11px] font-medium uppercase text-slate-400">
                Language / Script
              </div>
              <div className="mt-1 flex items-center gap-1.5">
                <span
                  className={`rounded border px-2 py-0.5 text-xs font-medium ${
                    LANGUAGE_META[result.ticket.language]?.badgeClass || ""
                  }`}
                >
                  {LANGUAGE_META[result.ticket.language]?.label ||
                    result.ticket.language}
                </span>
              </div>
              <div className="mt-1 text-[11px] capitalize text-slate-500">
                {result.ticket.script} script
              </div>
            </div>

            <div className="rounded-xl border border-white bg-white/90 p-3">
              <div className="text-[11px] font-medium uppercase text-slate-400">
                Category & Urgency
              </div>
              <div className="mt-1 flex flex-wrap items-center gap-1.5">
                <span className="text-xs font-semibold capitalize text-slate-800">
                  {result.ticket.category}
                </span>
                <span
                  className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                    URGENCY_META[result.ticket.urgency]?.badgeClass || ""
                  }`}
                >
                  {URGENCY_META[result.ticket.urgency]?.label ||
                    result.ticket.urgency}
                </span>
              </div>
            </div>

            <div className="rounded-xl border border-white bg-white/90 p-3">
              <div className="text-[11px] font-medium uppercase text-slate-400">
                Confidence
              </div>
              <div className="mt-1 font-mono text-base font-bold text-slate-900">
                {Math.round(result.ticket.confidence * 100)}%
              </div>
              <div className="truncate text-[11px] text-slate-500">
                {result.routing_reason}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
