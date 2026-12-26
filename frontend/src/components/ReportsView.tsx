import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRightLeft,
  BarChart3,
  CheckCircle2,
  Clock,
  Inbox,
  Lock,
  RefreshCw,
  Timer,
} from "lucide-react";
import { fetchReportsSummary } from "../api";
import { useAuth } from "../AuthContext";
import {
  LANGUAGE_META,
  QUEUE_META,
  STATUS_META,
  URGENCY_META,
  formatDurationMinutes,
  formatShortDateTime,
} from "../lib/format";

interface ReportsViewProps {
  onOpenLogin: () => void;
}

export function ReportsView({ onOpenLogin }: ReportsViewProps) {
  const { isAgentOrAdmin } = useAuth();

  const reportsQuery = useQuery({
    queryKey: ["reports", "summary"],
    queryFn: fetchReportsSummary,
    enabled: isAgentOrAdmin,
  });

  if (!isAgentOrAdmin) {
    return (
      <div className="mx-auto max-w-lg rounded-2xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
          <Lock className="h-5 w-5" />
        </div>
        <h2 className="mt-3 text-base font-semibold text-slate-900">
          Agent or Admin Sign-In Required
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Sign in with an agent or admin account to view SLA compliance, response
          times, multilingual breakdowns, and reroute analytics.
        </p>
        <button
          type="button"
          onClick={onOpenLogin}
          className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
        >
          Sign In to View Reports
        </button>
      </div>
    );
  }

  if (reportsQuery.isLoading) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500 shadow-sm">
        Loading helpdesk analytics...
      </div>
    );
  }

  if (reportsQuery.isError) {
    return (
      <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        {(reportsQuery.error as Error).message}
      </div>
    );
  }

  const data = reportsQuery.data!;
  const maxLangCount = Math.max(
    1,
    ...Object.values(data.counts_by_language || {})
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-bold text-slate-900">
            <BarChart3 className="h-5 w-5 text-blue-700" />
            Helpdesk SLA &amp; Multilingual Reports
          </h1>
          <p className="text-xs text-slate-500">
            Live queue SLA compliance, response metrics, language distribution, and
            reroute corrections.
          </p>
        </div>
        <button
          type="button"
          onClick={() => reportsQuery.refetch()}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${
              reportsQuery.isFetching ? "animate-spin" : ""
            }`}
          />
          Refresh
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Total Tickets</span>
            <Inbox className="h-4 w-4 text-blue-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {data.total_tickets}
          </div>
        </div>

        <div className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-emerald-700">
            <span>SLA Compliance</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-emerald-800">
            {data.sla_compliance_rate.toFixed(1)}%
          </div>
        </div>

        <div className="rounded-xl border border-red-200 bg-red-50/40 p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-red-700">
            <span>SLA Breached</span>
            <AlertTriangle className="h-4 w-4 text-red-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-red-700">
            {data.total_breached}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Avg 1st Response</span>
            <Timer className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {formatDurationMinutes(data.avg_first_response_minutes)}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Avg Resolution</span>
            <Clock className="h-4 w-4 text-sky-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {formatDurationMinutes(data.avg_resolution_minutes)}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Total Reroutes</span>
            <ArrowRightLeft className="h-4 w-4 text-amber-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {data.total_corrections}
          </div>
        </div>
      </div>

      {/* Queue SLA Table & Language Breakdown */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">
            SLA Compliance by Queue
          </h2>
          <div className="mt-4 space-y-3">
            {data.sla_by_queue.map((row) => {
              const meta = QUEUE_META[row.queue];
              return (
                <div key={row.queue} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="flex items-center gap-2 font-medium text-slate-800">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          meta?.dotClass || "bg-slate-400"
                        }`}
                      />
                      {meta?.label || row.queue}
                    </span>
                    <span className="font-mono text-slate-600">
                      {row.total === 0 ? (
                        "0 tickets · —"
                      ) : (
                        <>
                          {row.within_sla}/{row.total} within SLA ·{" "}
                          <span className="text-red-600">{row.breached} breached</span>{" "}
                          ({row.compliance_rate.toFixed(1)}%)
                        </>
                      )}
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full rounded-full ${
                        row.total === 0
                          ? "bg-slate-200"
                          : row.compliance_rate >= 90
                            ? "bg-emerald-500"
                            : row.compliance_rate >= 70
                              ? "bg-amber-500"
                              : "bg-red-500"
                      }`}
                      style={{
                        width: `${row.total === 0 ? 0 : row.compliance_rate}%`,
                      }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="space-y-5">
          {/* Language Distribution */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">
              Tickets by Language
            </h2>
            <div className="mt-4 space-y-2.5">
              {Object.entries(data.counts_by_language).map(([lang, count]) => {
                const meta = LANGUAGE_META[lang];
                const pct = Math.round((count / maxLangCount) * 100);
                return (
                  <div key={lang} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="indic-text font-medium text-slate-800">
                        {meta?.label || lang} ({meta?.native || lang})
                      </span>
                      <span className="font-mono font-semibold text-slate-700">
                        {count}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-blue-600"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          {/* Urgency & Status */}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                By Urgency
              </h3>
              <div className="mt-3 space-y-2">
                {Object.entries(data.counts_by_urgency).map(([urg, count]) => (
                  <div
                    key={urg}
                    className="flex items-center justify-between text-xs"
                  >
                    <span
                      className={`rounded border px-2 py-0.5 font-medium ${
                        URGENCY_META[urg]?.badgeClass || ""
                      }`}
                    >
                      {URGENCY_META[urg]?.label || urg}
                    </span>
                    <span className="font-mono font-semibold text-slate-800">
                      {count}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                By Status
              </h3>
              <div className="mt-3 space-y-2">
                {Object.entries(data.counts_by_status).map(([st, count]) => (
                  <div
                    key={st}
                    className="flex items-center justify-between text-xs"
                  >
                    <span
                      className={`rounded border px-2 py-0.5 font-medium ${
                        STATUS_META[st]?.badgeClass || ""
                      }`}
                    >
                      {STATUS_META[st]?.label || st}
                    </span>
                    <span className="font-mono font-semibold text-slate-800">
                      {count}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Reroute Corrections & Top Misclassified Pairs */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">
            Top Misclassified Language / Category Pairs
          </h2>
          {data.top_misclassified_pairs.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">
              No agent reroute corrections recorded yet.
            </p>
          ) : (
            <div className="mt-3 divide-y divide-slate-100">
              {data.top_misclassified_pairs.map((pair, idx) => (
                <div
                  key={`${pair.language}-${pair.old_category}-${pair.new_category}-${idx}`}
                  className="flex items-center justify-between py-2.5 text-xs"
                >
                  <div className="space-y-0.5">
                    <div className="font-medium text-slate-800">
                      <span className="capitalize">{pair.language}</span> ·{" "}
                      <span className="font-mono text-slate-600">
                        {pair.old_category || "?"} → {pair.new_category || "?"}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Queue: {pair.old_queue || "?"} → {pair.new_queue || "?"}
                    </div>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 font-mono font-semibold text-indigo-700">
                    {pair.count}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">
            Recent Agent Reroutes ({data.recent_corrections.length})
          </h2>
          {data.recent_corrections.length === 0 ? (
            <p className="mt-3 text-xs text-slate-500">
              No reroute corrections recorded yet.
            </p>
          ) : (
            <div className="mt-3 space-y-2.5">
              {data.recent_corrections.map((corr) => (
                <div
                  key={corr.id}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-800">
                      {corr.agent_name}
                    </span>
                    <span className="text-[11px] text-slate-400">
                      {formatShortDateTime(corr.created_at)}
                    </span>
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-indigo-700">
                    {corr.old_queue_name} → {corr.new_queue_name} ·{" "}
                    {corr.old_category} → {corr.new_category}
                  </div>
                  <p className="mt-1 text-slate-600">{corr.reason}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
