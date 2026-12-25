import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Inbox,
  RefreshCw,
  Search,
  ShieldAlert,
  Layers,
  Clock,
  Globe2,
  UserCheck,
} from "lucide-react";
import { fetchQueues, fetchTickets, TicketItem } from "../api";
import {
  LANGUAGE_META,
  QUEUE_META,
  STATUS_META,
  URGENCY_META,
  formatShortDateTime,
  formatSlaMinutes,
  getSlaBadge,
} from "../lib/format";

interface QueueInboxViewProps {
  onSelectTicket: (ticketNumber: string) => void;
}

type GroupMode = "flat" | "queue" | "language";

const LANGUAGES = ["all", "english", "hindi", "hinglish", "bangla", "banglish"];

export function QueueInboxView({ onSelectTicket }: QueueInboxViewProps) {
  const [selectedQueue, setSelectedQueue] = useState("all");
  const [selectedLanguage, setSelectedLanguage] = useState("all");
  const [selectedStatus, setSelectedStatus] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [groupMode, setGroupMode] = useState<GroupMode>("flat");
  const [nowMs, setNowMs] = useState(() => Date.now());

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 15000);
    return () => window.clearInterval(timer);
  }, []);

  const queuesQuery = useQuery({
    queryKey: ["queues"],
    queryFn: fetchQueues,
  });

  const ticketsQuery = useQuery({
    queryKey: [
      "tickets",
      selectedQueue,
      selectedLanguage,
      selectedStatus,
      searchQuery,
    ],
    queryFn: () =>
      fetchTickets({
        queue: selectedQueue,
        language: selectedLanguage,
        status: selectedStatus,
        q: searchQuery,
        limit: 650,
      }),
  });

  const queues = queuesQuery.data || [];
  const tickets = ticketsQuery.data?.items || [];
  const totalInDb = useMemo(
    () => queues.reduce((sum, q) => sum + q.ticket_count, 0),
    [queues]
  );
  const urgentSecurityCount = useMemo(() => {
    const sec = queues.find((q) => q.name === "security");
    return sec?.urgent_count ?? 0;
  }, [queues]);

  const groupedTickets = useMemo(() => {
    if (groupMode === "flat") {
      return [{ key: "all", label: "", count: tickets.length, items: tickets }];
    }
    const map = new Map<string, TicketItem[]>();
    for (const ticket of tickets) {
      const k = groupMode === "queue" ? ticket.queue.name : ticket.language;
      if (!map.has(k)) map.set(k, []);
      map.get(k)!.push(ticket);
    }
    return Array.from(map.entries()).map(([key, items]) => ({
      key,
      label:
        groupMode === "queue"
          ? QUEUE_META[key]?.label || key
          : `${LANGUAGE_META[key]?.label || key} (${
              LANGUAGE_META[key]?.native || key
            })`,
      count: items.length,
      items,
    }));
  }, [tickets, groupMode]);

  const isRefreshing = queuesQuery.isFetching || ticketsQuery.isFetching;

  const handleRefresh = () => {
    queuesQuery.refetch();
    ticketsQuery.refetch();
  };

  return (
    <div className="space-y-5">
      {/* Compact KPI Row */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Total Tickets</span>
            <Inbox className="h-4 w-4 text-blue-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {totalInDb}
          </div>
        </div>

        <div className="rounded-xl border border-red-200 bg-red-50/40 px-4 py-3.5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-red-700">
            <span>Urgent Security</span>
            <ShieldAlert className="h-4 w-4 text-red-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-red-700">
            {urgentSecurityCount}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Active Queues</span>
            <Layers className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {queues.length}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white px-4 py-3.5 shadow-sm">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Languages Covered</span>
            <Globe2 className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="mt-1 font-mono text-2xl font-bold text-slate-900">
            {Object.keys(ticketsQuery.data?.counts_by_language || {}).length || 5}
          </div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[240px_minmax(0,1fr)]">
        {/* Queue Sidebar */}
        <aside className="h-fit rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
          <div className="mb-2 flex items-center justify-between px-2 pt-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              Queues
            </span>
            <button
              type="button"
              onClick={handleRefresh}
              title="Refresh queues and tickets"
              className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`}
              />
            </button>
          </div>

          <nav className="space-y-1">
            <button
              type="button"
              onClick={() => setSelectedQueue("all")}
              className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-medium transition ${
                selectedQueue === "all"
                  ? "bg-blue-50 text-blue-800"
                  : "text-slate-700 hover:bg-slate-50"
              }`}
            >
              <span>All Queues</span>
              <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-slate-600 border border-slate-200">
                {totalInDb}
              </span>
            </button>

            {queues.map((q) => {
              const meta = QUEUE_META[q.name];
              const isSelected = selectedQueue === q.name;
              return (
                <button
                  key={q.id}
                  type="button"
                  onClick={() => setSelectedQueue(q.name)}
                  className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-medium transition ${
                    isSelected
                      ? "bg-blue-50 text-blue-800"
                      : "text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span
                      className={`h-2 w-2 shrink-0 rounded-full ${
                        meta?.dotClass || "bg-slate-400"
                      }`}
                    />
                    <span className="flex flex-col">
                      <span>{meta?.label || q.name}</span>
                      <span className="text-[10px] font-normal text-slate-400">
                        {formatSlaMinutes(q.sla_minutes)}
                      </span>
                    </span>
                  </span>
                  <span className="flex items-center gap-1">
                    {q.urgent_count > 0 && q.name === "security" && (
                      <span className="rounded bg-red-600 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-white">
                        {q.urgent_count}!
                      </span>
                    )}
                    <span className="rounded border border-slate-200 bg-white px-1.5 py-0.5 font-mono text-[11px] text-slate-600">
                      {q.ticket_count}
                    </span>
                  </span>
                </button>
              );
            })}
          </nav>
        </aside>

        {/* Main Ticket Panel */}
        <section className="min-w-0 space-y-3">
          {/* Toolbar */}
          <div className="rounded-2xl border border-slate-200 bg-white p-3.5 shadow-sm space-y-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="relative min-w-[220px] flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search ticket #, subject, customer, or email..."
                  className="w-full rounded-lg border border-slate-300 bg-slate-50 py-1.5 pl-9 pr-3 text-xs text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                />
              </div>

              <select
                value={selectedStatus}
                onChange={(e) => setSelectedStatus(e.target.value)}
                aria-label="Filter by status"
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-blue-500 focus:outline-none"
              >
                <option value="all">All Statuses</option>
                <option value="open">Open</option>
                <option value="in_progress">In Progress</option>
                <option value="pending">Pending</option>
                <option value="resolved">Resolved</option>
                <option value="closed">Closed</option>
              </select>

              <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
                {(["flat", "queue", "language"] as GroupMode[]).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setGroupMode(mode)}
                    className={`rounded-md px-2.5 py-1 font-medium capitalize transition ${
                      groupMode === mode
                        ? "bg-white text-slate-900 shadow-sm"
                        : "text-slate-500 hover:text-slate-800"
                    }`}
                  >
                    {mode === "flat" ? "List" : `By ${mode}`}
                  </button>
                ))}
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {LANGUAGES.map((lang) => {
                  const active = selectedLanguage === lang;
                  const meta = LANGUAGE_META[lang];
                  const count =
                    lang === "all"
                      ? totalInDb
                      : ticketsQuery.data?.counts_by_language?.[lang] ?? 0;
                  return (
                    <button
                      key={lang}
                      type="button"
                      onClick={() => setSelectedLanguage(lang)}
                      className={`indic-text inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                        active
                          ? "border-blue-600 bg-blue-700 text-white"
                          : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50"
                      }`}
                    >
                      <span>{lang === "all" ? "All Languages" : meta.label}</span>
                      <span
                        className={`font-mono text-[10px] ${
                          active ? "text-blue-100" : "text-slate-400"
                        }`}
                      >
                        {count}
                      </span>
                    </button>
                  );
                })}
              </div>

              <span className="font-mono text-[11px] text-slate-500">
                Showing {tickets.length} of {ticketsQuery.data?.total ?? 0}
              </span>
            </div>
          </div>

          {/* Ticket Results */}
          {ticketsQuery.isLoading ? (
            <div className="rounded-2xl border border-slate-200 bg-white py-16 text-center text-sm text-slate-500 shadow-sm">
              Loading multilingual ticket inbox...
            </div>
          ) : ticketsQuery.isError ? (
            <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
              {(ticketsQuery.error as Error).message}
            </div>
          ) : tickets.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white py-16 text-center">
              <p className="text-sm font-medium text-slate-700">
                No tickets match the current filters.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSelectedQueue("all");
                  setSelectedLanguage("all");
                  setSelectedStatus("all");
                  setSearchQuery("");
                }}
                className="mt-3 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Reset Filters
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              {groupedTickets.map((group) => (
                <div
                  key={group.key}
                  className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
                >
                  {groupMode !== "flat" && (
                    <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-2.5">
                      <span className="indic-text flex items-center gap-2 text-xs font-semibold text-slate-800">
                        {groupMode === "queue" && (
                          <span
                            className={`h-2 w-2 rounded-full ${
                              QUEUE_META[group.key]?.dotClass || "bg-slate-400"
                            }`}
                          />
                        )}
                        {group.label}
                      </span>
                      <span className="font-mono text-[11px] font-semibold text-slate-500">
                        {group.count} ticket(s)
                      </span>
                    </div>
                  )}

                  <div className="divide-y divide-slate-100">
                    {group.items.map((ticket) => {
                      const isCriticalSecurity =
                        ticket.urgency === "urgent" &&
                        ticket.queue.name === "security";
                      const slaBadge = getSlaBadge(
                        ticket.sla_due_at,
                        ticket.status,
                        ticket.queue.sla_minutes,
                        nowMs,
                        ticket.resolved_at
                      );
                      return (
                        <button
                          key={ticket.ticket_number}
                          type="button"
                          onClick={() => onSelectTicket(ticket.ticket_number)}
                          className={`group flex w-full flex-col gap-2 px-4 py-3 text-left transition hover:bg-blue-50/40 sm:flex-row sm:items-center sm:justify-between ${
                            isCriticalSecurity ? "bg-red-50/25" : ""
                          }`}
                        >
                          <div className="min-w-0 flex-1 space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-xs font-semibold text-blue-700">
                                {ticket.ticket_number}
                              </span>
                              <span
                                className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                                  QUEUE_META[ticket.queue.name]?.badgeClass || ""
                                }`}
                              >
                                <span
                                  className={`h-1.5 w-1.5 rounded-full ${
                                    QUEUE_META[ticket.queue.name]?.dotClass ||
                                    "bg-slate-400"
                                  }`}
                                />
                                {QUEUE_META[ticket.queue.name]?.label ||
                                  ticket.queue.name}
                              </span>
                              <span
                                className={`indic-text rounded border px-1.5 py-0.5 text-[10px] font-medium ${
                                  LANGUAGE_META[ticket.language]?.badgeClass || ""
                                }`}
                              >
                                {LANGUAGE_META[ticket.language]?.native ||
                                  ticket.language}
                              </span>
                              <span
                                className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold ${
                                  URGENCY_META[ticket.urgency]?.badgeClass || ""
                                }`}
                              >
                                {URGENCY_META[ticket.urgency]?.label ||
                                  ticket.urgency}
                              </span>
                              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium capitalize text-slate-600">
                                {ticket.category}
                              </span>
                            </div>

                            <div className="indic-text truncate text-sm font-medium text-slate-900 group-hover:text-blue-800">
                              {ticket.subject}
                            </div>

                            <div className="indic-text flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[11px] text-slate-500">
                              <span className="font-medium text-slate-700">
                                {ticket.customer_name}
                              </span>
                              <span>{ticket.customer_email}</span>
                              <span className="capitalize">
                                {ticket.script} script
                              </span>
                              {ticket.assigned_agent && (
                                <span className="inline-flex items-center gap-1 text-indigo-700 font-medium">
                                  <UserCheck className="h-3 w-3" />
                                  {ticket.assigned_agent.full_name}
                                </span>
                              )}
                            </div>
                          </div>

                          <div className="flex shrink-0 items-center gap-3 sm:flex-col sm:items-end sm:gap-1.5">
                            <div className="flex items-center gap-2">
                              <span
                                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[10px] font-semibold ${slaBadge.badgeClass}`}
                              >
                                <Clock className="h-2.5 w-2.5" />
                                {slaBadge.label}
                              </span>
                              <span className="font-mono text-[11px] text-slate-500">
                                {Math.round(ticket.confidence * 100)}%
                              </span>
                              <span
                                className={`rounded border px-2 py-0.5 text-[10px] font-medium ${
                                  STATUS_META[ticket.status]?.badgeClass || ""
                                }`}
                              >
                                {STATUS_META[ticket.status]?.label || ticket.status}
                              </span>
                            </div>
                            <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                              <Clock className="h-3 w-3" />
                              {formatShortDateTime(ticket.created_at)}
                            </span>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
