export const LANGUAGE_META: Record<
  string,
  { label: string; native: string; badgeClass: string }
> = {
  english: {
    label: "English",
    native: "EN",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200",
  },
  hindi: {
    label: "Hindi",
    native: "हिन्दी",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
  },
  hinglish: {
    label: "Hinglish",
    native: "HI-EN",
    badgeClass: "bg-orange-50 text-orange-800 border-orange-200",
  },
  bangla: {
    label: "Bangla",
    native: "বাংলা",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
  banglish: {
    label: "Banglish",
    native: "BN-EN",
    badgeClass: "bg-teal-50 text-teal-800 border-teal-200",
  },
};

export const QUEUE_META: Record<
  string,
  { label: string; dotClass: string; badgeClass: string }
> = {
  security: {
    label: "Security",
    dotClass: "bg-red-600",
    badgeClass: "bg-red-50 text-red-700 border-red-200",
  },
  triage: {
    label: "Triage",
    dotClass: "bg-purple-600",
    badgeClass: "bg-purple-50 text-purple-700 border-purple-200",
  },
  technical: {
    label: "Technical",
    dotClass: "bg-blue-600",
    badgeClass: "bg-blue-50 text-blue-700 border-blue-200",
  },
  billing: {
    label: "Billing",
    dotClass: "bg-amber-500",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
  },
  account: {
    label: "Account",
    dotClass: "bg-indigo-600",
    badgeClass: "bg-indigo-50 text-indigo-700 border-indigo-200",
  },
  other: {
    label: "Other",
    dotClass: "bg-slate-400",
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
  },
};

export const URGENCY_META: Record<string, { label: string; badgeClass: string }> = {
  urgent: {
    label: "Urgent",
    badgeClass: "bg-red-600 text-white border-red-700",
  },
  high: {
    label: "High",
    badgeClass: "bg-orange-50 text-orange-700 border-orange-200",
  },
  medium: {
    label: "Medium",
    badgeClass: "bg-sky-50 text-sky-700 border-sky-200",
  },
  low: {
    label: "Low",
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
  },
};

export const STATUS_META: Record<string, { label: string; badgeClass: string }> = {
  open: {
    label: "Open",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
  },
  in_progress: {
    label: "In Progress",
    badgeClass: "bg-blue-50 text-blue-700 border-blue-200",
  },
  pending: {
    label: "Pending",
    badgeClass: "bg-amber-50 text-amber-700 border-amber-200",
  },
  resolved: {
    label: "Resolved",
    badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
  },
  closed: {
    label: "Closed",
    badgeClass: "bg-slate-100 text-slate-500 border-slate-200",
  },
};

export function formatShortDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatSlaMinutes(minutes: number): string {
  if (minutes < 60) return `${minutes}m SLA`;
  const hrs = minutes / 60;
  return `${Number.isInteger(hrs) ? hrs : hrs.toFixed(1)}h SLA`;
}

export function formatDurationMinutes(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined) return "—";
  if (minutes < 1) return `${Math.round(minutes * 60)}s`;
  if (minutes < 60) return `${Math.round(minutes)}m`;
  const hrs = minutes / 60;
  return `${hrs.toFixed(1)}h`;
}

export interface SlaBadgeInfo {
  label: string;
  tone: "on-track" | "due-soon" | "breached" | "resolved";
  badgeClass: string;
}

function formatCompactCountdown(absSeconds: number): string {
  const mins = Math.floor(absSeconds / 60);
  if (mins < 60) return `${Math.max(1, mins)}m`;
  const hrs = Math.floor(mins / 60);
  const remMins = mins % 60;
  if (hrs < 24) return remMins > 0 ? `${hrs}h ${remMins}m` : `${hrs}h`;
  const days = Math.floor(hrs / 24);
  return `${days}d ${hrs % 24}h`;
}

export function getSlaBadge(
  slaDueAt: string,
  status: string,
  slaMinutes: number,
  nowMs: number = Date.now(),
  resolvedAt?: string | null
): SlaBadgeInfo {
  const dueMs = new Date(slaDueAt).getTime();
  if (Number.isNaN(dueMs)) {
    return {
      label: "SLA N/A",
      tone: "on-track",
      badgeClass: "bg-slate-100 text-slate-600 border-slate-200",
    };
  }

  if (status === "resolved" || status === "closed") {
    const refMs = resolvedAt ? new Date(resolvedAt).getTime() : dueMs;
    const met = refMs <= dueMs;
    return met
      ? {
          label: "SLA Met",
          tone: "resolved",
          badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
        }
      : {
          label: "SLA Breached",
          tone: "breached",
          badgeClass: "bg-red-50 text-red-700 border-red-200",
        };
  }

  const diffSeconds = Math.floor((dueMs - nowMs) / 1000);
  if (diffSeconds < 0) {
    return {
      label: `Breached ${formatCompactCountdown(Math.abs(diffSeconds))} ago`,
      tone: "breached",
      badgeClass: "bg-red-50 text-red-700 border-red-200",
    };
  }

  const dueSoonThreshold = Math.min(30 * 60, Math.max(10 * 60, slaMinutes * 60 * 0.25));
  if (diffSeconds <= dueSoonThreshold) {
    return {
      label: `Due in ${formatCompactCountdown(diffSeconds)}`,
      tone: "due-soon",
      badgeClass: "bg-amber-50 text-amber-800 border-amber-200",
    };
  }

  return {
    label: `${formatCompactCountdown(diffSeconds)} left`,
    tone: "on-track",
    badgeClass: "bg-emerald-50 text-emerald-700 border-emerald-200",
  };
}
