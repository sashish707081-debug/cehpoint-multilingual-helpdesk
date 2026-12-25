import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRightLeft,
  Bot,
  Clock,
  History,
  Lock,
  Mail,
  MessageSquare,
  Send,
  ShieldAlert,
  Sparkles,
  User,
  UserCheck,
  X,
} from "lucide-react";
import {
  TicketItem,
  assignTicket,
  draftTicketReply,
  fetchAgents,
  fetchTicketDetail,
  replyToTicket,
  rerouteTicket,
  updateTicketStatus,
} from "../api";
import { useAuth } from "../AuthContext";
import {
  LANGUAGE_META,
  QUEUE_META,
  STATUS_META,
  URGENCY_META,
  formatShortDateTime,
  formatSlaMinutes,
  getSlaBadge,
} from "../lib/format";

interface TicketDrawerProps {
  ticketNumber: string | null;
  onClose: () => void;
  onOpenLogin: () => void;
}

const QUEUES = ["security", "triage", "technical", "billing", "account", "other"];
const CATEGORIES = ["billing", "technical", "security incident", "account", "other"];
const URGENCIES = ["low", "medium", "high", "urgent"];
const STATUSES: TicketItem["status"][] = [
  "open",
  "in_progress",
  "pending",
  "resolved",
  "closed",
];

export function TicketDrawer({
  ticketNumber,
  onClose,
  onOpenLogin,
}: TicketDrawerProps) {
  const { user, isAgentOrAdmin } = useAuth();
  const queryClient = useQueryClient();

  const [nowMs, setNowMs] = useState(() => Date.now());
  const [newQueue, setNewQueue] = useState("");
  const [newCategory, setNewCategory] = useState("");
  const [newUrgency, setNewUrgency] = useState("");
  const [reason, setReason] = useState("");
  const [rerouteError, setRerouteError] = useState<string | null>(null);
  const [rerouteSuccess, setRerouteSuccess] = useState<string | null>(null);

  const [replyBody, setReplyBody] = useState("");
  const [isInternalNote, setIsInternalNote] = useState(false);
  const [draftedByAi, setDraftedByAi] = useState(false);
  const [draftSource, setDraftSource] = useState<string | null>(null);
  const [workspaceError, setWorkspaceError] = useState<string | null>(null);
  const [workspaceSuccess, setWorkspaceSuccess] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 15000);
    return () => window.clearInterval(timer);
  }, []);

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["ticket", ticketNumber],
    queryFn: () => fetchTicketDetail(ticketNumber!),
    enabled: Boolean(ticketNumber),
  });

  const agentsQuery = useQuery({
    queryKey: ["agents"],
    queryFn: fetchAgents,
    enabled: Boolean(ticketNumber) && isAgentOrAdmin,
  });

  useEffect(() => {
    if (data) {
      setNewQueue(data.queue.name);
      setNewCategory(data.category);
      setNewUrgency(data.urgency);
      setReason("");
      setRerouteError(null);
      setRerouteSuccess(null);
      setWorkspaceError(null);
      setWorkspaceSuccess(null);
    }
  }, [data?.ticket_number, data?.queue.name, data?.category, data?.urgency]);

  useEffect(() => {
    setReplyBody("");
    setIsInternalNote(false);
    setDraftedByAi(false);
    setDraftSource(null);
  }, [ticketNumber]);

  const syncUpdatedTicket = (updated: typeof data) => {
    if (!updated) return;
    queryClient.setQueryData(["ticket", ticketNumber], updated);
    queryClient.invalidateQueries({ queryKey: ["tickets"] });
    queryClient.invalidateQueries({ queryKey: ["queues"] });
    queryClient.invalidateQueries({ queryKey: ["reports"] });
  };

  const assignMutation = useMutation({
    mutationFn: (agentId?: number) => assignTicket(ticketNumber!, agentId),
    onSuccess: (updated) => {
      syncUpdatedTicket(updated);
      setWorkspaceError(null);
      setWorkspaceSuccess(
        `Assigned to ${updated.assigned_agent?.full_name || "agent"}.`
      );
    },
    onError: (err) => {
      setWorkspaceSuccess(null);
      setWorkspaceError((err as Error).message);
    },
  });

  const statusMutation = useMutation({
    mutationFn: (status: TicketItem["status"]) =>
      updateTicketStatus(ticketNumber!, status),
    onSuccess: (updated) => {
      syncUpdatedTicket(updated);
      setWorkspaceError(null);
      setWorkspaceSuccess(`Status updated to ${STATUS_META[updated.status]?.label || updated.status}.`);
    },
    onError: (err) => {
      setWorkspaceSuccess(null);
      setWorkspaceError((err as Error).message);
    },
  });

  const draftMutation = useMutation({
    mutationFn: () => draftTicketReply(ticketNumber!),
    onSuccess: (res) => {
      setReplyBody(res.draft);
      setDraftedByAi(true);
      setDraftSource(res.source);
      setIsInternalNote(false);
      setWorkspaceError(null);
    },
    onError: (err) => {
      setWorkspaceError((err as Error).message);
    },
  });

  const replyMutation = useMutation({
    mutationFn: () =>
      replyToTicket(ticketNumber!, {
        body: replyBody.trim(),
        is_internal_note: isInternalNote,
        drafted_by_ai: draftedByAi,
      }),
    onSuccess: (updated) => {
      syncUpdatedTicket(updated);
      setReplyBody("");
      setDraftedByAi(false);
      setDraftSource(null);
      setWorkspaceError(null);
      setWorkspaceSuccess(
        isInternalNote ? "Internal note saved." : "Public reply sent."
      );
    },
    onError: (err) => {
      setWorkspaceSuccess(null);
      setWorkspaceError((err as Error).message);
    },
  });

  const rerouteMutation = useMutation({
    mutationFn: () =>
      rerouteTicket(ticketNumber!, {
        new_queue: newQueue !== data?.queue.name ? newQueue : undefined,
        new_category: newCategory !== data?.category ? newCategory : undefined,
        new_urgency: newUrgency !== data?.urgency ? newUrgency : undefined,
        reason: reason.trim(),
      }),
    onSuccess: (updated) => {
      syncUpdatedTicket(updated);
      setReason("");
      setRerouteError(null);
      setRerouteSuccess("Ticket rerouted and audit trail recorded.");
    },
    onError: (err) => {
      setRerouteSuccess(null);
      setRerouteError((err as Error).message);
    },
  });

  if (!ticketNumber) return null;

  const hasChanges =
    Boolean(data) &&
    (newQueue !== data!.queue.name ||
      newCategory !== data!.category ||
      newUrgency !== data!.urgency);

  const slaBadge = data
    ? getSlaBadge(
        data.sla_due_at,
        data.status,
        data.queue.sla_minutes,
        nowMs,
        data.resolved_at
      )
    : null;

  const handleReroute = (e: React.FormEvent) => {
    e.preventDefault();
    setRerouteError(null);
    setRerouteSuccess(null);
    rerouteMutation.mutate();
  };

  const handleSendReply = (e: React.FormEvent) => {
    e.preventDefault();
    if (!replyBody.trim()) return;
    setWorkspaceError(null);
    setWorkspaceSuccess(null);
    replyMutation.mutate();
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div
        className="absolute inset-0 bg-slate-900/25 backdrop-blur-[1px]"
        onClick={onClose}
      />
      <aside className="relative z-10 flex h-full w-full max-w-2xl flex-col border-l border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
          <div className="min-w-0 pr-4">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded border border-blue-200 bg-blue-50 px-2 py-0.5 font-mono text-xs font-semibold text-blue-700">
                {ticketNumber}
              </span>
              {data && (
                <span
                  className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${
                    URGENCY_META[data.urgency]?.badgeClass || ""
                  }`}
                >
                  {data.urgency === "urgent" &&
                    data.category === "security incident" && (
                      <ShieldAlert className="mr-1 h-3 w-3" />
                    )}
                  {URGENCY_META[data.urgency]?.label || data.urgency}
                </span>
              )}
              {data && (
                <span
                  className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${
                    STATUS_META[data.status]?.badgeClass || ""
                  }`}
                >
                  {STATUS_META[data.status]?.label || data.status}
                </span>
              )}
              {slaBadge && (
                <span
                  className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[11px] font-semibold ${slaBadge.badgeClass}`}
                >
                  <Clock className="h-3 w-3" />
                  {slaBadge.label}
                </span>
              )}
            </div>
            <h2 className="indic-text mt-2 text-base font-semibold text-slate-900">
              {data?.subject || "Loading ticket..."}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close ticket details"
            className="rounded-md p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-5">
          {isLoading && (
            <div className="py-12 text-center text-sm text-slate-500">
              Loading ticket conversation...
            </div>
          )}

          {isError && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {(error as Error).message}
            </div>
          )}

          {data && (
            <div className="space-y-5">
              {/* Metadata Grid */}
              <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
                <div>
                  <span className="text-slate-500">Customer</span>
                  <div className="indic-text mt-0.5 flex items-center gap-1.5 font-medium text-slate-900">
                    <User className="h-3.5 w-3.5 text-slate-400" />
                    <span className="truncate">{data.customer_name}</span>
                  </div>
                  <div className="mt-0.5 flex items-center gap-1.5 text-slate-500">
                    <Mail className="h-3 w-3 text-slate-400" />
                    <span className="truncate">{data.customer_email}</span>
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Queue &amp; SLA</span>
                  <div className="mt-0.5 flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 font-medium ${
                        QUEUE_META[data.queue.name]?.badgeClass || ""
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          QUEUE_META[data.queue.name]?.dotClass || "bg-slate-400"
                        }`}
                      />
                      {QUEUE_META[data.queue.name]?.label || data.queue.name}
                    </span>
                    <span className="text-slate-600">
                      {formatSlaMinutes(data.queue.sla_minutes)}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center gap-1 text-slate-500">
                    <Clock className="h-3 w-3" />
                    Due {formatShortDateTime(data.sla_due_at)}
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Language &amp; Script</span>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      className={`rounded border px-2 py-0.5 font-medium ${
                        LANGUAGE_META[data.language]?.badgeClass || ""
                      }`}
                    >
                      {LANGUAGE_META[data.language]?.label || data.language} (
                      {LANGUAGE_META[data.language]?.native || data.language})
                    </span>
                    <span className="capitalize text-slate-600">{data.script}</span>
                  </div>
                </div>

                <div>
                  <span className="text-slate-500">Category &amp; Confidence</span>
                  <div className="mt-1 flex items-center justify-between gap-2">
                    <span className="font-medium capitalize text-slate-900">
                      {data.category}
                    </span>
                    <span className="font-mono font-semibold text-slate-700">
                      {Math.round(data.confidence * 100)}%
                    </span>
                  </div>
                  <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                    <div
                      className="h-full rounded-full bg-blue-600"
                      style={{ width: `${Math.round(data.confidence * 100)}%` }}
                    />
                  </div>
                </div>

                <div className="col-span-2 flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-slate-200 pt-2.5 text-[11px] text-slate-600">
                  <span>
                    <strong className="text-slate-700">Assigned:</strong>{" "}
                    {data.assigned_agent
                      ? `${data.assigned_agent.full_name} (${data.assigned_agent.role})`
                      : "Unassigned"}
                  </span>
                  <span>
                    <strong className="text-slate-700">First Response:</strong>{" "}
                    {data.first_responded_at
                      ? formatShortDateTime(data.first_responded_at)
                      : "Pending"}
                  </span>
                  {data.resolved_at && (
                    <span>
                      <strong className="text-slate-700">Resolved:</strong>{" "}
                      {formatShortDateTime(data.resolved_at)}
                    </span>
                  )}
                </div>
              </div>

              {/* Agent Workspace Controls */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <UserCheck className="h-3.5 w-3.5 text-blue-700" />
                    Agent Workspace
                  </h3>
                  {!isAgentOrAdmin && (
                    <button
                      type="button"
                      onClick={onOpenLogin}
                      className="text-xs font-medium text-blue-700 hover:underline"
                    >
                      Sign in as agent/admin
                    </button>
                  )}
                </div>

                {isAgentOrAdmin ? (
                  <>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Assignee
                        </label>
                        <div className="flex items-center gap-1.5">
                          <select
                            value={data.assigned_agent_id ?? ""}
                            onChange={(e) => {
                              const val = e.target.value;
                              if (val) assignMutation.mutate(Number(val));
                            }}
                            disabled={assignMutation.isPending}
                            className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                          >
                            <option value="" disabled>
                              Select agent...
                            </option>
                            {(agentsQuery.data || []).map((ag) => (
                              <option key={ag.id} value={ag.id}>
                                {ag.full_name} ({ag.role})
                              </option>
                            ))}
                          </select>
                          <button
                            type="button"
                            onClick={() => assignMutation.mutate(undefined)}
                            disabled={
                              assignMutation.isPending ||
                              data.assigned_agent_id === user?.id
                            }
                            className="shrink-0 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                          >
                            Assign to me
                          </button>
                        </div>
                      </div>

                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Ticket Status
                        </label>
                        <select
                          value={data.status}
                          onChange={(e) =>
                            statusMutation.mutate(
                              e.target.value as TicketItem["status"]
                            )
                          }
                          disabled={statusMutation.isPending}
                          className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium focus:border-blue-500 focus:outline-none"
                        >
                          {STATUSES.map((st) => (
                            <option key={st} value={st}>
                              {STATUS_META[st]?.label || st}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    {/* Reply Composer */}
                    <form onSubmit={handleSendReply} className="space-y-2.5 border-t border-slate-100 pt-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
                          <button
                            type="button"
                            onClick={() => setIsInternalNote(false)}
                            className={`rounded-md px-2.5 py-1 font-medium transition ${
                              !isInternalNote
                                ? "bg-white text-blue-700 shadow-sm"
                                : "text-slate-600 hover:text-slate-900"
                            }`}
                          >
                            Public Reply
                          </button>
                          <button
                            type="button"
                            onClick={() => setIsInternalNote(true)}
                            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition ${
                              isInternalNote
                                ? "bg-amber-50 text-amber-800 shadow-sm"
                                : "text-slate-600 hover:text-slate-900"
                            }`}
                          >
                            <Lock className="h-3 w-3" />
                            Internal Note
                          </button>
                        </div>

                        {!isInternalNote && (
                          <button
                            type="button"
                            onClick={() => draftMutation.mutate()}
                            disabled={draftMutation.isPending}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            {draftMutation.isPending
                              ? "Drafting..."
                              : `Draft AI Reply (${
                                  LANGUAGE_META[data.language]?.native ||
                                  data.language
                                })`}
                          </button>
                        )}
                      </div>

                      <textarea
                        rows={5}
                        value={replyBody}
                        onChange={(e) => {
                          setReplyBody(e.target.value);
                          if (!e.target.value) {
                            setDraftedByAi(false);
                            setDraftSource(null);
                          }
                        }}
                        placeholder={
                          isInternalNote
                            ? "Write an internal note for agents (not visible to customer)..."
                            : `Write a public reply in ${
                                LANGUAGE_META[data.language]?.label || data.language
                              }...`
                        }
                        className={`indic-text w-full rounded-xl border px-3 py-2.5 text-xs leading-relaxed focus:outline-none focus:ring-2 ${
                          isInternalNote
                            ? "border-amber-300 bg-amber-50/40 focus:border-amber-500 focus:ring-amber-500/20"
                            : "border-slate-300 bg-white focus:border-blue-500 focus:ring-blue-500/20"
                        }`}
                      />

                      {workspaceError && (
                        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                          {workspaceError}
                        </div>
                      )}
                      {workspaceSuccess && (
                        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                          {workspaceSuccess}
                        </div>
                      )}

                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[11px] text-slate-400">
                          {draftedByAi && draftSource
                            ? `AI draft loaded (${draftSource.replace("_", " ")})`
                            : isInternalNote
                              ? "Internal notes do not trigger First Response SLA"
                              : "First public reply records First Response SLA"}
                        </span>
                        <button
                          type="submit"
                          disabled={replyMutation.isPending || !replyBody.trim()}
                          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-50 ${
                            isInternalNote
                              ? "bg-amber-600 hover:bg-amber-700"
                              : "bg-blue-700 hover:bg-blue-800"
                          }`}
                        >
                          <Send className="h-3.5 w-3.5" />
                          {replyMutation.isPending
                            ? "Saving..."
                            : isInternalNote
                              ? "Save Internal Note"
                              : "Send Public Reply"}
                        </button>
                      </div>
                    </form>
                  </>
                ) : (
                  <p className="text-xs text-slate-500">
                    Sign in with an agent or admin account to assign tickets, update
                    status, draft multilingual AI replies, or send responses.
                  </p>
                )}
              </div>

              {/* Agent / Admin Reroute Control */}
              <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                <div className="flex items-center justify-between">
                  <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                    <ArrowRightLeft className="h-3.5 w-3.5 text-blue-700" />
                    Reroute Ticket
                  </h3>
                </div>

                {isAgentOrAdmin ? (
                  <form onSubmit={handleReroute} className="mt-3 space-y-3">
                    <div className="grid grid-cols-3 gap-2">
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Queue
                        </label>
                        <select
                          value={newQueue}
                          onChange={(e) => setNewQueue(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {QUEUES.map((q) => (
                            <option key={q} value={q}>
                              {q}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Category
                        </label>
                        <select
                          value={newCategory}
                          onChange={(e) => setNewCategory(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {CATEGORIES.map((c) => (
                            <option key={c} value={c}>
                              {c}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-[11px] font-medium text-slate-500">
                          Urgency
                        </label>
                        <select
                          value={newUrgency}
                          onChange={(e) => setNewUrgency(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-2 py-1.5 text-xs capitalize focus:border-blue-500 focus:outline-none"
                        >
                          {URGENCIES.map((u) => (
                            <option key={u} value={u}>
                              {u}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className="mb-1 block text-[11px] font-medium text-slate-500">
                        Reason for reroute (recorded in audit log)
                      </label>
                      <input
                        type="text"
                        required
                        minLength={3}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder="e.g. Misclassified Banglish billing inquiry..."
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
                      />
                    </div>

                    {rerouteError && (
                      <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                        {rerouteError}
                      </div>
                    )}
                    {rerouteSuccess && (
                      <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                        {rerouteSuccess}
                      </div>
                    )}

                    <div className="flex justify-end">
                      <button
                        type="submit"
                        disabled={
                          rerouteMutation.isPending ||
                          !hasChanges ||
                          reason.trim().length < 3
                        }
                        className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                      >
                        <ArrowRightLeft className="h-3.5 w-3.5" />
                        {rerouteMutation.isPending ? "Rerouting..." : "Apply Reroute"}
                      </button>
                    </div>
                  </form>
                ) : (
                  <p className="mt-2 text-xs text-slate-500">
                    Sign in with an agent or admin account to reroute this ticket and
                    log an audit correction.
                  </p>
                )}
              </div>

              {/* Reroute Audit History */}
              {data.corrections && data.corrections.length > 0 && (
                <div>
                  <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <History className="h-3.5 w-3.5" />
                    Reroute Audit History ({data.corrections.length})
                  </h3>
                  <div className="space-y-2">
                    {data.corrections.map((corr) => (
                      <div
                        key={corr.id}
                        className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-indigo-900">
                            {corr.agent_name}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            {formatShortDateTime(corr.created_at)}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-slate-700">
                          {corr.old_queue_name !== corr.new_queue_name && (
                            <span className="rounded border border-indigo-200 bg-white px-1.5 py-0.5 font-mono">
                              queue: {corr.old_queue_name} → {corr.new_queue_name}
                            </span>
                          )}
                          {corr.old_category !== corr.new_category && (
                            <span className="rounded border border-indigo-200 bg-white px-1.5 py-0.5 font-mono">
                              category: {corr.old_category} → {corr.new_category}
                            </span>
                          )}
                        </div>
                        <p className="mt-1.5 text-slate-700">{corr.reason}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Conversation Thread */}
              <div>
                <h3 className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <MessageSquare className="h-3.5 w-3.5" />
                  Conversation Thread ({data.messages.length})
                </h3>
                <div className="space-y-3">
                  {data.messages.map((msg) => {
                    const isSystem = msg.sender_type === "system";
                    const isInternal = msg.is_internal_note;
                    const isPublicAgent =
                      msg.sender_type === "agent" && !msg.is_internal_note;
                    return (
                      <div
                        key={msg.id}
                        className={`rounded-xl border p-4 text-sm ${
                          isSystem || isInternal
                            ? "border-amber-200 bg-amber-50/60"
                            : isPublicAgent
                              ? "border-blue-200 bg-blue-50/40"
                              : "border-slate-200 bg-white"
                        }`}
                      >
                        <div className="mb-1.5 flex items-center justify-between text-xs">
                          <span className="flex items-center gap-1.5 font-medium text-slate-700">
                            {isSystem || isInternal ? (
                              <Lock className="h-3.5 w-3.5 text-amber-600" />
                            ) : msg.sender_type === "agent" ? (
                              <Bot className="h-3.5 w-3.5 text-blue-600" />
                            ) : (
                              <User className="h-3.5 w-3.5 text-slate-500" />
                            )}
                            <span>
                              {isSystem
                                ? "System Audit Note"
                                : isInternal
                                  ? "Agent Internal Note"
                                  : msg.sender_type === "customer"
                                    ? data.customer_name
                                    : "Support Agent"}
                            </span>
                            {msg.drafted_by_ai && (
                              <span className="inline-flex items-center gap-1 rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                                <Sparkles className="h-2.5 w-2.5" />
                                AI Drafted
                              </span>
                            )}
                          </span>
                          <span className="text-slate-400">
                            {formatShortDateTime(msg.created_at)}
                          </span>
                        </div>
                        <p className="indic-text whitespace-pre-wrap text-slate-800">
                          {msg.body}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>
      </aside>
    </div>
  );
}
